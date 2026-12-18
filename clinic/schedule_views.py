from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .audit import write_audit_log
from .decorators import clinic_roles_required
from .models import Doctor, Schedule
from .schedule_forms import ScheduleForm
from django.core.paginator import Paginator
from .models import Appointment
from django.db.models.deletion import ProtectedError

@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def schedule_create(request):
    form = ScheduleForm(
        request.POST if request.method == "POST" else None,
        label_suffix="",
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                doctor = get_object_or_404(
                    Doctor.objects.select_for_update(),
                    pk=form.cleaned_data["doctor"].pk,
                )

                start = form.cleaned_data["start"]
                end = form.cleaned_data["end"]

                overlapping_slots = (
                    Schedule.objects.select_for_update()
                    .filter(
                        doctor=doctor,
                        start__lt=end,
                        end__gt=start,
                    )
                )

                if overlapping_slots.exists():
                    form.add_error(
                        None,
                        "У выбранного врача уже есть слот, "
                        "который пересекается с указанным временем",
                    )
                else:
                    slot = form.save(commit=False)
                    slot.doctor = doctor
                    slot.save()

                    write_audit_log(
                        user=request.clinic_user,
                        action="Добавление слота расписания",
                        table_name="расписание",
                        record_id=slot.pk,
                    )

                    return redirect("schedule_list")

        except IntegrityError:
            form.add_error(
                None,
                "Не удалось сохранить слот – "
                "проверьте время и расписание врача",
            )

    return render(
        request,
        "clinic/schedule_form.html",
        {"form": form},
    )

@clinic_roles_required("Оператор БД")
@require_http_methods(["GET"])
def schedule_list(request):
    slots = (
        Schedule.objects
        .select_related("doctor", "doctor__specialty")
        .order_by("start", "id")
    )

    paginator = Paginator(slots, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "clinic/schedule.html",
        {"page_obj": page_obj},
    )

@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def schedule_update(request, schedule_id):
    slot = get_object_or_404(Schedule, pk=schedule_id)
    original_doctor_id = slot.doctor_id

    form = ScheduleForm(
        request.POST if request.method == "POST" else None,
        instance=slot,
        label_suffix="",
    )
    blocked = False

    if request.method == "GET":
        blocked = Appointment.objects.filter(
            schedule_id=slot.pk,
        ).exists()

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                selected_doctor = form.cleaned_data["doctor"]

                doctor_ids = sorted({
                    original_doctor_id,
                    selected_doctor.pk,
                })

                locked_doctors = list(
                    Doctor.objects.select_for_update()
                    .filter(pk__in=doctor_ids)
                    .order_by("pk")
                )

                if len(locked_doctors) != len(doctor_ids):
                    form.add_error(
                        None,
                        "Данные врачей изменились – обновите страницу",
                    )
                else:
                    locked_slot = get_object_or_404(
                        Schedule.objects.select_for_update(),
                        pk=schedule_id,
                    )

                    blocked = (
                        Appointment.objects.select_for_update()
                        .filter(schedule_id=locked_slot.pk)
                        .order_by()
                        .exists()
                    )

                    if blocked:
                        form.add_error(
                            None,
                            "Нельзя изменить слот, "
                            "который связан с приемом",
                        )
                    elif locked_slot.doctor_id != original_doctor_id:
                        form.add_error(
                            None,
                            "Врач слота изменен другим оператором – "
                            "обновите страницу",
                        )
                    else:
                        start = form.cleaned_data["start"]
                        end = form.cleaned_data["end"]

                        overlaps = (
                            Schedule.objects.select_for_update()
                            .filter(
                                doctor_id=selected_doctor.pk,
                                start__lt=end,
                                end__gt=start,
                            )
                            .exclude(pk=locked_slot.pk)
                        )

                        if overlaps.exists():
                            form.add_error(
                                None,
                                "У выбранного врача уже есть слот, "
                                "который пересекается "
                                "с указанным временем",
                            )
                        else:
                            locked_slot.doctor_id = selected_doctor.pk
                            locked_slot.start = start
                            locked_slot.end = end
                            locked_slot.save(
                                update_fields=["doctor", "start", "end"],
                            )

                            write_audit_log(
                                user=request.clinic_user,
                                action="Изменение слота расписания",
                                table_name="расписание",
                                record_id=locked_slot.pk,
                            )

                            return redirect("schedule_list")

        except IntegrityError:
            form.add_error(
                None,
                "Не удалось сохранить изменения – "
                "проверьте время и расписание врача",
            )

    return render(
        request,
        "clinic/schedule_form.html",
        {
            "form": form,
            "editing": True,
            "blocked": blocked,
        },
    )

@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def schedule_delete(request, schedule_id):
    slot = get_object_or_404(
        Schedule.objects.select_related("doctor"),
        pk=schedule_id,
    )
    error = None

    if request.method == "POST":
        original_doctor_id = slot.doctor_id

        try:
            with transaction.atomic():
                get_object_or_404(
                    Doctor.objects.select_for_update(),
                    pk=original_doctor_id,
                )

                locked_slot = get_object_or_404(
                    Schedule.objects.select_for_update(),
                    pk=schedule_id,
                )

                if locked_slot.doctor_id != original_doctor_id:
                    error = (
                        "Врач слота изменен другим оператором – "
                        "обновите страницу"
                    )
                else:
                    has_appointment = (
                        Appointment.objects.select_for_update()
                        .filter(schedule_id=locked_slot.pk)
                        .order_by()
                        .exists()
                    )

                    if has_appointment:
                        error = (
                            "Нельзя удалить слот, "
                            "который связан с приемом"
                        )
                    else:
                        deleted_id = locked_slot.pk

                        locked_slot.delete()

                        write_audit_log(
                            user=request.clinic_user,
                            action="Удаление слота расписания",
                            table_name="расписание",
                            record_id=deleted_id,
                        )

        except ProtectedError:
            error = "Нельзя удалить слот, который связан с приемом"
        except IntegrityError:
            error = (
                "Не удалось удалить слот – "
                "запись используется другими данными"
            )
        else:
            if error is None:
                return redirect("schedule_list")

    return render(
        request,
        "clinic/schedule_confirm_delete.html",
        {
            "slot": slot,
            "error": error,
        },
    )