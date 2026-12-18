from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .audit import write_audit_log
from .decorators import clinic_roles_required
from .doctor_forms import DoctorForm
from django.shortcuts import get_object_or_404

from .models import Doctor
from django.db.models.deletion import ProtectedError


@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def doctor_create(request):
    form = DoctorForm(
        request.POST if request.method == "POST" else None,
        label_suffix="",
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                doctor = form.save()

                write_audit_log(
                    user=request.clinic_user,
                    action="Добавление врача",
                    table_name="врачи",
                    record_id=doctor.pk,
                )
        except IntegrityError:
            form.add_error(
                None,
                "Не удалось сохранить врача – "
                "возможно, выбранная специальность удалена",
            )
        else:
            return redirect("doctor_list")

    return render(
        request,
        "clinic/doctor_form.html",
        {"form": form},
    )

@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
@transaction.atomic
def doctor_update(request, doctor_id):
    doctors = Doctor.objects.all()

    if request.method == "POST":
        doctors = doctors.select_for_update()

    doctor = get_object_or_404(doctors, pk=doctor_id)

    form = DoctorForm(
        request.POST if request.method == "POST" else None,
        instance=doctor,
        label_suffix="",
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                updated_doctor = form.save()

                write_audit_log(
                    user=request.clinic_user,
                    action="Изменение врача",
                    table_name="врачи",
                    record_id=updated_doctor.pk,
                )
        except IntegrityError:
            form.add_error(
                None,
                "Не удалось сохранить изменения – "
                "возможно, выбранная специальность удалена",
            )
        else:
            return redirect("doctor_list")

    return render(
        request,
        "clinic/doctor_form.html",
        {
            "form": form,
            "editing": True,
        },
    )

@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def doctor_delete(request, doctor_id):
    doctor = get_object_or_404(Doctor, pk=doctor_id)
    error = None

    if request.method == "POST":
        try:
            with transaction.atomic():
                doctor = get_object_or_404(
                    Doctor.objects.select_for_update(),
                    pk=doctor_id,
                )
                deleted_id = doctor.pk

                doctor.delete()

                write_audit_log(
                    user=request.clinic_user,
                    action="Удаление врача",
                    table_name="врачи",
                    record_id=deleted_id,
                )
        except ProtectedError:
            error = (
                "Нельзя удалить врача, у которого есть "
                "расписание или другие связанные записи"
            )
        except IntegrityError:
            error = (
                "Не удалось удалить врача – "
                "запись используется другими данными"
            )
        else:
            return redirect("doctor_list")

    return render(
        request,
        "clinic/doctor_confirm_delete.html",
        {
            "doctor": doctor,
            "error": error,
        },
    )