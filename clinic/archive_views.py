import calendar
import json

from django import forms
from django.core import serializers
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import DatabaseError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .audit import write_audit_log
from .decorators import clinic_roles_required
from .models import (
    Appointment,
    Archive,
    Diagnosis,
    Doctor,
    Patient,
    Payment,
    Schedule,
    Service,
    ServiceCategory,
    Specialty,
)


class ArchiveConflict(Exception):
    pass


class ArchiveCreateForm(forms.Form):
    appointment_id = forms.IntegerField(
        label="Номер приема",
        min_value=1,
    )
    reason = forms.CharField(
        label="Причина архивации",
        max_length=255,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )


def archive_cutoff():
    today = timezone.localdate()
    year = today.year - 3
    day = min(
        today.day,
        calendar.monthrange(year, today.month)[1],
    )
    return today.replace(year=year, day=day)


def serialize_records(records):
    return json.loads(
        serializers.serialize("json", records)
    )


def lock_record(model, record_id, message):
    record = (
        model.objects.select_for_update()
        .filter(pk=record_id)
        .first()
    )

    if record is None:
        raise ArchiveConflict(message)

    return record


def archive_appointment(*, appointment_id, user, reason):
    with transaction.atomic():
        appointment = lock_record(
            Appointment,
            appointment_id,
            "Прием не найден или уже перенесен в архив",
        )

        slot = lock_record(
            Schedule,
            appointment.schedule_id,
            "Слот расписания не найден",
        )

        if timezone.localtime(slot.start).date() >= archive_cutoff():
            raise ArchiveConflict(
                "Архивировать можно только приемы старше трех лет"
            )

        existing_archive = (
            Archive.objects.select_for_update()
            .filter(original_appointment_id=appointment.pk)
            .first()
        )

        if (
            existing_archive is not None
            and existing_archive.restored_at is None
        ):
            raise ArchiveConflict(
                "Для этого приема уже существует активная архивная запись"
            )

        patient = lock_record(
            Patient,
            appointment.patient_id,
            "Пациент не найден",
        )
        doctor = lock_record(
            Doctor,
            slot.doctor_id,
            "Врач не найден",
        )
        specialty = lock_record(
            Specialty,
            doctor.specialty_id,
            "Специальность не найдена",
        )
        service = lock_record(
            Service,
            appointment.service_id,
            "Услуга не найдена",
        )
        category = lock_record(
            ServiceCategory,
            service.category_id,
            "Категория услуги не найдена",
        )

        related_records = [
            patient,
            specialty,
            doctor,
            category,
            service,
            slot,
        ]

        if appointment.diagnosis_id is not None:
            diagnosis = lock_record(
                Diagnosis,
                appointment.diagnosis_id,
                "Диагноз не найден",
            )
            related_records.append(diagnosis)

        payments = list(
            Payment.objects.select_for_update()
            .filter(appointment_id=appointment.pk)
            .order_by("pk")
        )

        snapshot = {
            "version": 1,
            "patient_id": patient.pk,
            "related": serialize_records(related_records),
            "appointment": serialize_records([appointment])[0],
            "payments": serialize_records(payments),
        }

        now = timezone.now()

        if existing_archive is None:
            archive = Archive.objects.create(
                original_appointment_id=appointment.pk,
                archived_by_id=user.pk,
                archived_at=now,
                reason=reason or None,
                snapshot=snapshot,
                restored_at=None,
            )
        else:
            archive = existing_archive
            archive.archived_by_id = user.pk
            archive.archived_at = now
            archive.reason = reason or None
            archive.snapshot = snapshot
            archive.restored_at = None
            archive.save(
                update_fields=[
                    "archived_by_id",
                    "archived_at",
                    "reason",
                    "snapshot",
                    "restored_at",
                ]
            )

        for payment in payments:
            payment_id = payment.pk
            payment.delete()

            write_audit_log(
                user=user,
                action="Архивация оплаты",
                table_name="оплаты",
                record_id=payment_id,
            )

        original_id = appointment.pk
        appointment.delete()

        write_audit_log(
            user=user,
            action="Архивация приема",
            table_name="приемы",
            record_id=original_id,
        )
        write_audit_log(
            user=user,
            action="Сохранение архива",
            table_name="архивы",
            record_id=archive.pk,
        )

        return archive.pk


RELATED_MODELS = {
    Patient._meta.label_lower: Patient,
    Specialty._meta.label_lower: Specialty,
    Doctor._meta.label_lower: Doctor,
    ServiceCategory._meta.label_lower: ServiceCategory,
    Service._meta.label_lower: Service,
    Schedule._meta.label_lower: Schedule,
    Diagnosis._meta.label_lower: Diagnosis,
}


def restore_archive(*, archive_id, user):
    with transaction.atomic():
        archive = lock_record(
            Archive,
            archive_id,
            "Архивная запись не найдена",
        )

        if archive.restored_at is not None:
            raise ArchiveConflict("Этот прием уже восстановлен")

        snapshot = archive.snapshot

        if (
            not isinstance(snapshot, dict)
            or snapshot.get("version") != 1
        ):
            raise ArchiveConflict(
                "Формат архивного снимка не поддерживается"
            )

        appointment_data = snapshot["appointment"]
        payment_data = snapshot["payments"]
        related_data = snapshot["related"]

        if (
            appointment_data["model"]
            != Appointment._meta.label_lower
            or appointment_data["pk"]
            != archive.original_appointment_id
        ):
            raise ArchiveConflict(
                "Снимок не соответствует архивной записи"
            )

        if Appointment.objects.filter(
            pk=archive.original_appointment_id
        ).exists():
            raise ArchiveConflict(
                "В рабочей таблице уже есть прием с таким номером"
            )

        for saved_record in related_data:
            model = RELATED_MODELS.get(saved_record["model"])

            if model is None:
                raise ArchiveConflict(
                    "В снимке обнаружен неподдерживаемый тип записи"
                )

            current_record = lock_record(
                model,
                saved_record["pk"],
                (
                    f"Восстановление невозможно – отсутствует запись "
                    f"в таблице {model._meta.db_table}, "
                    f"номер {saved_record['pk']}"
                ),
            )

            current_data = serialize_records([current_record])[0]

            if current_data != saved_record:
                raise ArchiveConflict(
                    f"Обнаружен конфликт – запись в таблице "
                    f"{model._meta.db_table}, "
                    f"номер {saved_record['pk']} изменилась "
                    f"после архивации"
                )

        schedule_id = appointment_data["fields"]["schedule"]

        if Appointment.objects.filter(
            schedule_id=schedule_id
        ).exists():
            raise ArchiveConflict(
                "Слот расписания уже занят другим приемом"
            )

        for payment in payment_data:
            if (
                payment["model"] != Payment._meta.label_lower
                or payment["fields"]["appointment"]
                != archive.original_appointment_id
            ):
                raise ArchiveConflict(
                    "Оплата в снимке не соответствует приему"
                )

            if Payment.objects.filter(pk=payment["pk"]).exists():
                raise ArchiveConflict(
                    f"Номер оплаты {payment['pk']} уже используется"
                )

        records_to_restore = [
            appointment_data,
            *payment_data,
        ]

        for deserialized in serializers.deserialize(
            "json",
            json.dumps(records_to_restore, ensure_ascii=False),
        ):
            record = deserialized.object
            record.full_clean()
            record.save(force_insert=True)

            write_audit_log(
                user=user,
                action="Восстановление записи",
                table_name=record._meta.db_table,
                record_id=record.pk,
            )

        archive.restored_at = timezone.now()
        archive.save(update_fields=["restored_at"])

        write_audit_log(
            user=user,
            action="Восстановление из архива",
            table_name="архивы",
            record_id=archive.pk,
        )


def snapshot_blocks(snapshot):
    if not isinstance(snapshot, dict):
        return []

    records = list(snapshot.get("related", []))

    if snapshot.get("appointment"):
        records.append(snapshot["appointment"])

    records.extend(snapshot.get("payments", []))

    model_map = {
        **RELATED_MODELS,
        Appointment._meta.label_lower: Appointment,
        Payment._meta.label_lower: Payment,
    }
    blocks = []

    for record in records:
        model = model_map.get(record.get("model"))

        if model is None:
            continue

        rows = []

        for name, value in record.get("fields", {}).items():
            field = model._meta.get_field(name)

            rows.append(
                {
                    "label": field.db_column or field.name,
                    "value": (
                        "Не указано"
                        if value is None or value == ""
                        else str(value)
                    ),
                }
            )

        blocks.append(
            {
                "title": model._meta.verbose_name,
                "record_id": record.get("pk"),
                "rows": rows,
            }
        )

    return blocks


@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def archive_list(request):
    form = ArchiveCreateForm(
        request.POST if request.method == "POST" else None,
        label_suffix="",
    )

    if request.method == "POST" and form.is_valid():
        try:
            archive_id = archive_appointment(
                appointment_id=form.cleaned_data["appointment_id"],
                user=request.clinic_user,
                reason=form.cleaned_data["reason"],
            )
        except ArchiveConflict as exc:
            form.add_error(None, str(exc))
        except DatabaseError:
            form.add_error(
                None,
                "Архивация не выполнена – данные не изменены, "
                "обновите страницу и повторите попытку",
            )
        else:
            return redirect(
                "archive_detail",
                archive_id=archive_id,
            )

    archives = Archive.objects.all()
    state = request.GET.get("state", "active")

    if state == "restored":
        archives = archives.filter(restored_at__isnull=False)
    elif state == "all":
        pass
    else:
        state = "active"
        archives = archives.filter(restored_at__isnull=True)

    page = Paginator(archives, 25).get_page(
        request.GET.get("page")
    )

    return render(
        request,
        "clinic/archive_list.html",
        {
            "form": form,
            "page": page,
            "state": state,
            "cutoff": archive_cutoff(),
        },
    )


@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def archive_detail(request, archive_id):
    archive = get_object_or_404(Archive, pk=archive_id)
    error = None

    if request.method == "POST":
        try:
            restore_archive(
                archive_id=archive_id,
                user=request.clinic_user,
            )
        except ArchiveConflict as exc:
            error = str(exc)
        except ValidationError:
            error = (
                "Данные снимка не прошли проверку – "
                "восстановление отменено"
            )
        except (KeyError, TypeError, ValueError):
            error = (
                "Не удалось прочитать структуру снимка – "
                "восстановление отменено"
            )
        except DatabaseError:
            error = (
                "Восстановление не выполнено – "
                "возможно, данные изменились или возник конфликт связей"
            )
        else:
            return redirect(
                "archive_detail",
                archive_id=archive_id,
            )

        archive.refresh_from_db()

    return render(
        request,
        "clinic/archive_detail.html",
        {
            "archive": archive,
            "blocks": snapshot_blocks(archive.snapshot),
            "error": error,
        },
    )