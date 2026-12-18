from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .audit import write_audit_log
from .decorators import clinic_roles_required
from .models import Appointment, Payment
from .payment_forms import PaymentCreateForm, PaymentForm


@clinic_roles_required("Оператор БД")
@require_http_methods(["GET"])
def payment_list(request):
    payments = (
        Payment.objects.select_related(
            "appointment__patient",
        )
        .order_by("-paid_at", "-id")
    )

    paginator = Paginator(payments, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "clinic/payments.html",
        {"page_obj": page_obj},
    )


@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def payment_create(request):
    form = PaymentCreateForm(
        request.POST if request.method == "POST" else None,
        label_suffix="",
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                appointment = (
                    Appointment.objects.select_for_update()
                    .filter(pk=form.cleaned_data["appointment"].pk)
                    .first()
                )

                if appointment is None:
                    form.add_error(
                        "appointment",
                        "Прием удален – выберите другой",
                    )
                else:
                    payment = form.save(commit=False)
                    payment.appointment = appointment
                    payment.save()

                    write_audit_log(
                        user=request.clinic_user,
                        action="Добавление оплаты",
                        table_name="оплаты",
                        record_id=payment.pk,
                    )

                    return redirect("payment_list")

        except IntegrityError:
            form.add_error(
                None,
                "Не удалось сохранить оплату – "
                "обновите страницу и проверьте данные",
            )

    return render(
        request,
        "clinic/payment_form.html",
        {"form": form},
    )


@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def payment_update(request, payment_id):
    payment = get_object_or_404(
        Payment.objects.select_related("appointment__patient"),
        pk=payment_id,
    )
    original_appointment_id = payment.appointment_id

    if request.method == "POST":
        try:
            with transaction.atomic():
                get_object_or_404(
                    Appointment.objects.select_for_update(),
                    pk=original_appointment_id,
                )

                payment = get_object_or_404(
                    Payment.objects.select_for_update(),
                    pk=payment_id,
                )

                form = PaymentForm(
                    request.POST,
                    instance=payment,
                    label_suffix="",
                )

                if form.is_valid():
                    if payment.appointment_id != original_appointment_id:
                        form.add_error(
                            None,
                            "Связь оплаты изменена – обновите страницу",
                        )
                    else:
                        payment = form.save()

                        write_audit_log(
                            user=request.clinic_user,
                            action="Изменение оплаты",
                            table_name="оплаты",
                            record_id=payment.pk,
                        )

                        return redirect("payment_list")

        except IntegrityError:
            form.add_error(
                None,
                "Не удалось сохранить изменения – "
                "обновите страницу и проверьте данные",
            )
    else:
        form = PaymentForm(
            instance=payment,
            label_suffix="",
        )

    return render(
        request,
        "clinic/payment_form.html",
        {
            "form": form,
            "editing": True,
            "payment": payment,
        },
    )


@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def payment_delete(request, payment_id):
    payment = get_object_or_404(
        Payment.objects.select_related("appointment__patient"),
        pk=payment_id,
    )
    original_appointment_id = payment.appointment_id
    error = None

    if request.method == "POST":
        try:
            with transaction.atomic():
                get_object_or_404(
                    Appointment.objects.select_for_update(),
                    pk=original_appointment_id,
                )

                locked_payment = get_object_or_404(
                    Payment.objects.select_for_update(),
                    pk=payment_id,
                )

                if locked_payment.appointment_id != original_appointment_id:
                    error = "Связь оплаты изменена – обновите страницу"
                else:
                    deleted_id = locked_payment.pk
                    locked_payment.delete()

                    write_audit_log(
                        user=request.clinic_user,
                        action="Удаление оплаты",
                        table_name="оплаты",
                        record_id=deleted_id,
                    )

        except ProtectedError:
            error = "Нельзя удалить оплату со связанными записями"
        except IntegrityError:
            error = (
                "Не удалось удалить оплату – "
                "запись используется другими данными"
            )
        else:
            if error is None:
                return redirect("payment_list")

    return render(
        request,
        "clinic/payment_confirm_delete.html",
        {
            "payment": payment,
            "error": error,
        },
    )