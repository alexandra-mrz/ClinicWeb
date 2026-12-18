from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .audit import write_audit_log
from .decorators import clinic_roles_required
from .patient_forms import PatientForm
from django.shortcuts import get_object_or_404

from .models import Archive, Patient
from django.db.models.deletion import ProtectedError


@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def patient_create(request):
    form = PatientForm(
        request.POST if request.method == "POST" else None,
        label_suffix="",
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                patient = form.save()

                write_audit_log(
                    user=request.clinic_user,
                    action="Добавление пациента",
                    table_name="пациенты",
                    record_id=patient.pk,
                )
        except IntegrityError:
            form.add_error(
                None,
                "Не удалось сохранить пациента – "
                "возможно, номер полиса уже используется",
            )
        else:
            return redirect("patient_list")

    return render(
        request,
        "clinic/patient_form.html",
        {"form": form},
    )

@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
@transaction.atomic
def patient_update(request, patient_id):
    patients = Patient.objects.all()

    if request.method == "POST":
        patients = patients.select_for_update()

    patient = get_object_or_404(patients, pk=patient_id)

    form = PatientForm(
        request.POST if request.method == "POST" else None,
        instance=patient,
        label_suffix="",
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                updated_patient = form.save()

                write_audit_log(
                    user=request.clinic_user,
                    action="Изменение пациента",
                    table_name="пациенты",
                    record_id=updated_patient.pk,
                )
        except IntegrityError:
            form.add_error(
                None,
                "Не удалось сохранить изменения – "
                "возможно, номер полиса уже используется",
            )
        else:
            return redirect("patient_list")

    return render(
        request,
        "clinic/patient_form.html",
        {
            "form": form,
            "editing": True,
        },
    )

@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
@transaction.atomic
def patient_delete(request, patient_id):
    patients = Patient.objects.all()

    if request.method == "POST":
        patients = patients.select_for_update()

    patient = get_object_or_404(patients, pk=patient_id)
    error = None

    if request.method == "POST":
        try:
            with transaction.atomic():
                has_archive = Archive.objects.filter(
                    snapshot__patient_id=patient.pk,
                ).exists()

                if has_archive:
                    error = (
                        "Нельзя удалить пациента, "
                        "данные которого сохранены в архиве"
                    )
                else:
                    deleted_id = patient.pk
                    patient.delete()

                    write_audit_log(
                        user=request.clinic_user,
                        action="Удаление пациента",
                        table_name="пациенты",
                        record_id=deleted_id,
                    )

        except ProtectedError:
            error = (
                "Нельзя удалить пациента, у которого есть приемы"
            )
        except IntegrityError:
            error = (
                "Удаление не выполнено – "
                "запись используется другими данными"
            )
        else:
            if error is None:
                return redirect("patient_list")

    return render(
        request,
        "clinic/patient_confirm_delete.html",
        {
            "patient": patient,
            "error": error,
        },
    )