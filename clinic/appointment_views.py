from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .appointment_forms import AppointmentCreateForm
from .audit import write_audit_log
from .decorators import clinic_roles_required
from .models import Appointment, Schedule, Service
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404

from .appointment_forms import AppointmentUpdateForm
from .models import Payment

@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def appointment_create(request):
    form = AppointmentCreateForm(
        request.POST if request.method == "POST" else None,
        label_suffix="",
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                slot = (
                    Schedule.objects.select_for_update()
                    .filter(pk=form.cleaned_data["schedule"].pk)
                    .first()
                )

                if slot is None:
                    form.add_error(
                        "schedule",
                        "Слот удален – выберите другой",
                    )
                else:
                    occupied = (
                        Appointment.objects.select_for_update()
                        .filter(schedule_id=slot.pk)
                        .order_by()
                        .exists()
                    )

                    selected_slot = form.cleaned_data["schedule"]

                    slot_changed = (
                        slot.doctor_id != selected_slot.doctor_id
                        or slot.start != selected_slot.start
                        or slot.end != selected_slot.end
                    )

                    if occupied:
                        form.add_error(
                            "schedule",
                            "Этот слот уже занят – выберите другой",
                        )
                    elif slot_changed:
                        form.add_error(
                            "schedule",
                            "Расписание изменилось – обновите страницу",
                        )
                    else:
                        service = (
                            Service.objects.select_for_update()
                            .filter(pk=form.cleaned_data["service"].pk)
                            .first()
                        )

                        if service is None:
                            form.add_error(
                                "service",
                                "Услуга удалена – выберите другую",
                            )
                        else:
                            appointment = form.save(commit=False)
                            appointment.schedule = slot
                            appointment.service = service
                            appointment.price_at_appointment = (
                                service.current_price
                            )
                            appointment.save()

                            write_audit_log(
                                user=request.clinic_user,
                                action="Добавление приема",
                                table_name="приемы",
                                record_id=appointment.pk,
                            )

                            return redirect("appointment_list")

        except IntegrityError:
            form.add_error(
                None,
                "Не удалось сохранить прием – "
                "обновите страницу и проверьте выбранные данные",
            )

    return render(
        request,
        "clinic/appointment_form.html",
        {"form": form},
    )

@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def appointment_update(request, appointment_id):
    if request.method == "POST":
        try:
            with transaction.atomic():
                appointment = get_object_or_404(
                    Appointment.objects.select_for_update(),
                    pk=appointment_id,
                )

                form = AppointmentUpdateForm(
                    request.POST,
                    instance=appointment,
                    label_suffix="",
                )

                if form.is_valid():
                    appointment = form.save()

                    write_audit_log(
                        user=request.clinic_user,
                        action="Изменение приема",
                        table_name="приемы",
                        record_id=appointment.pk,
                    )

                    return redirect("appointment_list")

        except IntegrityError:
            form.add_error(
                None,
                "Не удалось сохранить изменения – "
                "обновите страницу и проверьте данные",
            )
    else:
        appointment = get_object_or_404(
            Appointment.objects.select_related(
                "patient",
                "schedule__doctor",
                "service",
            ),
            pk=appointment_id,
        )

        form = AppointmentUpdateForm(
            instance=appointment,
            label_suffix="",
        )

    return render(
        request,
        "clinic/appointment_form.html",
        {
            "form": form,
            "editing": True,
            "appointment": appointment,
        },
    )


@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def appointment_delete(request, appointment_id):
    appointment = get_object_or_404(
        Appointment.objects.select_related(
            "patient",
            "schedule__doctor",
            "service",
        ),
        pk=appointment_id,
    )
    error = None

    if request.method == "POST":
        try:
            with transaction.atomic():
                locked_appointment = get_object_or_404(
                    Appointment.objects.select_for_update(),
                    pk=appointment_id,
                )

                has_payments = (
                    Payment.objects.select_for_update()
                    .filter(appointment_id=locked_appointment.pk)
                    .order_by()
                    .exists()
                )

                if has_payments:
                    error = "Нельзя удалить прием, у которого есть оплаты"
                else:
                    deleted_id = locked_appointment.pk

                    locked_appointment.delete()

                    write_audit_log(
                        user=request.clinic_user,
                        action="Удаление приема",
                        table_name="приемы",
                        record_id=deleted_id,
                    )

        except ProtectedError:
            error = (
                "Нельзя удалить прием, "
                "который используется в связанных записях"
            )
        except IntegrityError:
            error = (
                "Не удалось удалить прием – "
                "запись используется другими данными"
            )
        else:
            if error is None:
                return redirect("appointment_list")

    return render(
        request,
        "clinic/appointment_confirm_delete.html",
        {
            "appointment": appointment,
            "error": error,
        },
    )