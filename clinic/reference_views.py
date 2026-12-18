from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .audit import write_audit_log
from .decorators import clinic_roles_required
from .models import Diagnosis, ServiceCategory, Specialty
from .reference_forms import (
    DiagnosisForm,
    ServiceCategoryForm,
    SpecialtyForm,
)


REFERENCES = {
    "specialties": {
        "model": Specialty,
        "form": SpecialtyForm,
        "title": "Специальности",
        "fields": ["name"],
        "headers": ["Название"],
        "actions": {
            "create": "Добавление специальности",
            "update": "Изменение специальности",
            "delete": "Удаление специальности",
        },
    },
    "categories": {
        "model": ServiceCategory,
        "form": ServiceCategoryForm,
        "title": "Категории услуг",
        "fields": ["name"],
        "headers": ["Название"],
        "actions": {
            "create": "Добавление категории услуг",
            "update": "Изменение категории услуг",
            "delete": "Удаление категории услуг",
        },
    },
    "diagnoses": {
        "model": Diagnosis,
        "form": DiagnosisForm,
        "title": "Диагнозы",
        "fields": ["code", "name"],
        "headers": ["Код", "Название"],
        "actions": {
            "create": "Добавление диагноза",
            "update": "Изменение диагноза",
            "delete": "Удаление диагноза",
        },
    },
}


def get_reference_config(reference):
    config = REFERENCES.get(reference)

    if config is None:
        raise Http404("Справочник не найден")

    return config


@clinic_roles_required("Оператор БД")
@require_http_methods(["GET"])
def reference_list(request, reference):
    config = get_reference_config(reference)
    objects = config["model"].objects.all().order_by("name", "pk")

    paginator = Paginator(objects, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    rows = [
        {
            "id": obj.pk,
            "values": [
                getattr(obj, field_name)
                for field_name in config["fields"]
            ],
        }
        for obj in page_obj
    ]

    return render(
        request,
        "clinic/reference_list.html",
        {
            "reference": reference,
            "title": config["title"],
            "headers": config["headers"],
            "rows": rows,
            "page_obj": page_obj,
            "column_count": len(config["headers"]) + 2,
        },
    )


@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def reference_save(request, reference, record_id=None):
    config = get_reference_config(reference)
    model = config["model"]
    form_class = config["form"]
    editing = record_id is not None

    if request.method == "POST":
        try:
            with transaction.atomic():
                instance = None

                if editing:
                    instance = get_object_or_404(
                        model.objects.select_for_update(),
                        pk=record_id,
                    )

                form = form_class(
                    request.POST,
                    instance=instance,
                    label_suffix="",
                )

                if form.is_valid():
                    record = form.save()
                    action = "update" if editing else "create"

                    write_audit_log(
                        user=request.clinic_user,
                        action=config["actions"][action],
                        table_name=model._meta.db_table,
                        record_id=record.pk,
                    )

                    return redirect(
                        "reference_list",
                        reference=reference,
                    )

        except IntegrityError:
            form.add_error(
                None,
                "Не удалось сохранить запись – "
                "возможно, такое название или код уже существует",
            )
    else:
        instance = None

        if editing:
            instance = get_object_or_404(model, pk=record_id)

        form = form_class(
            instance=instance,
            label_suffix="",
        )

    return render(
        request,
        "clinic/reference_form.html",
        {
            "reference": reference,
            "title": config["title"],
            "form": form,
            "editing": editing,
        },
    )


@clinic_roles_required("Оператор БД")
@require_http_methods(["GET", "POST"])
def reference_delete(request, reference, record_id):
    config = get_reference_config(reference)
    model = config["model"]
    record = get_object_or_404(model, pk=record_id)
    error = None

    if request.method == "POST":
        try:
            with transaction.atomic():
                locked_record = get_object_or_404(
                    model.objects.select_for_update(),
                    pk=record_id,
                )

                deleted_id = locked_record.pk
                locked_record.delete()

                write_audit_log(
                    user=request.clinic_user,
                    action=config["actions"]["delete"],
                    table_name=model._meta.db_table,
                    record_id=deleted_id,
                )

        except ProtectedError:
            error = (
                "Нельзя удалить запись справочника, "
                "которая используется другими данными"
            )
        except IntegrityError:
            error = (
                "Не удалось удалить запись – "
                "она используется другими данными"
            )
        else:
            return redirect(
                "reference_list",
                reference=reference,
            )

    return render(
        request,
        "clinic/reference_confirm_delete.html",
        {
            "reference": reference,
            "title": config["title"],
            "record": record,
            "error": error,
        },
    )