from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .audit import write_audit_log
from .decorators import clinic_roles_required
from .service_forms import ServiceForm
from django.shortcuts import get_object_or_404

from .models import Service
from django.db.models.deletion import ProtectedError


@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def service_create(request):
    form = ServiceForm(
        request.POST if request.method == "POST" else None,
        label_suffix="",
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                service = form.save()

                write_audit_log(
                    user=request.clinic_user,
                    action="Добавление услуги",
                    table_name="услуги",
                    record_id=service.pk,
                )
        except IntegrityError:
            form.add_error(
                None,
                "Не удалось сохранить услугу – "
                "проверьте данные и выбранную категорию",
            )
        else:
            return redirect("service_list")

    return render(
        request,
        "clinic/service_form.html",
        {"form": form},
    )

@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
@transaction.atomic
def service_update(request, service_id):
    services = Service.objects.all()

    if request.method == "POST":
        services = services.select_for_update()

    service = get_object_or_404(services, pk=service_id)

    form = ServiceForm(
        request.POST if request.method == "POST" else None,
        instance=service,
        label_suffix="",
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                updated_service = form.save()

                write_audit_log(
                    user=request.clinic_user,
                    action="Изменение услуги",
                    table_name="услуги",
                    record_id=updated_service.pk,
                )
        except IntegrityError:
            form.add_error(
                None,
                "Не удалось сохранить изменения – "
                "проверьте данные и выбранную категорию",
            )
        else:
            return redirect("service_list")

    return render(
        request,
        "clinic/service_form.html",
        {
            "form": form,
            "editing": True,
        },
    )

@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def service_delete(request, service_id):
    service = get_object_or_404(Service, pk=service_id)
    error = None

    if request.method == "POST":
        try:
            with transaction.atomic():
                service = get_object_or_404(
                    Service.objects.select_for_update(),
                    pk=service_id,
                )
                deleted_id = service.pk

                service.delete()

                write_audit_log(
                    user=request.clinic_user,
                    action="Удаление услуги",
                    table_name="услуги",
                    record_id=deleted_id,
                )
        except ProtectedError:
            error = "Нельзя удалить услугу, которая используется в приемах"
        except IntegrityError:
            error = (
                "Не удалось удалить услугу – "
                "запись используется другими данными"
            )
        else:
            return redirect("service_list")

    return render(
        request,
        "clinic/service_confirm_delete.html",
        {
            "service": service,
            "error": error,
        },
    )