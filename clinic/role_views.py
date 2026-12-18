from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .audit import write_audit_log
from .decorators import clinic_roles_required
from .models import ClinicUser, Role
from .role_forms import RoleForm, SYSTEM_ROLE_NAMES


@clinic_roles_required("Администратор безопасности")
@require_http_methods(["GET"])
def role_list(request):
    user_role_field = ClinicUser._meta.get_field("role")
    reverse_query_name = user_role_field.related_query_name()

    roles = (
        Role.objects
        .annotate(
            user_count=Count(reverse_query_name),
        )
        .order_by("id")
    )

    paginator = Paginator(roles, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "clinic/roles.html",
        {
            "page_obj": page_obj,
            "system_role_names": SYSTEM_ROLE_NAMES,
        },
    )


@clinic_roles_required("Администратор безопасности")
@require_http_methods(["GET", "POST"])
def role_create(request):
    form = RoleForm(
        request.POST if request.method == "POST" else None,
        label_suffix="",
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                role = form.save()

                write_audit_log(
                    user=request.clinic_user,
                    action="Добавление роли",
                    table_name="роли",
                    record_id=role.pk,
                )
        except IntegrityError:
            form.add_error(
                None,
                "Не удалось сохранить роль – "
                "возможно, такое название уже существует",
            )
        else:
            return redirect("role_list")

    return render(
        request,
        "clinic/role_form.html",
        {"form": form},
    )


@clinic_roles_required("Администратор безопасности")
@require_http_methods(["GET", "POST"])
def role_update(request, role_id):
    if request.method == "POST":
        try:
            with transaction.atomic():
                role = get_object_or_404(
                    Role.objects.select_for_update(),
                    pk=role_id,
                )

                form = RoleForm(
                    request.POST,
                    instance=role,
                    label_suffix="",
                )

                if form.is_valid():
                    role = form.save()

                    write_audit_log(
                        user=request.clinic_user,
                        action="Изменение роли",
                        table_name="роли",
                        record_id=role.pk,
                    )

                    return redirect("role_list")

        except IntegrityError:
            form.add_error(
                None,
                "Не удалось сохранить изменения – "
                "возможно, такое название уже существует",
            )
    else:
        role = get_object_or_404(Role, pk=role_id)

        form = RoleForm(
            instance=role,
            label_suffix="",
        )

    return render(
        request,
        "clinic/role_form.html",
        {
            "form": form,
            "editing": True,
        },
    )


@clinic_roles_required("Администратор безопасности")
@require_http_methods(["GET", "POST"])
def role_delete(request, role_id):
    role = get_object_or_404(Role, pk=role_id)
    error = None

    if role.name in SYSTEM_ROLE_NAMES:
        error = "Нельзя удалить системную роль"

    if request.method == "POST":
        try:
            with transaction.atomic():
                locked_role = get_object_or_404(
                    Role.objects.select_for_update(),
                    pk=role_id,
                )

                if locked_role.name in SYSTEM_ROLE_NAMES:
                    error = "Нельзя удалить системную роль"
                else:
                    has_users = (
                        ClinicUser.objects.select_for_update()
                        .filter(role_id=locked_role.pk)
                        .order_by()
                        .exists()
                    )

                    if has_users:
                        error = (
                            "Нельзя удалить роль, "
                            "которая назначена пользователям"
                        )
                    else:
                        deleted_id = locked_role.pk
                        locked_role.delete()

                        write_audit_log(
                            user=request.clinic_user,
                            action="Удаление роли",
                            table_name="роли",
                            record_id=deleted_id,
                        )

                        return redirect("role_list")

        except ProtectedError:
            error = "Нельзя удалить роль со связанными записями"
        except IntegrityError:
            error = (
                "Не удалось удалить роль – "
                "она используется другими данными"
            )

    return render(
        request,
        "clinic/role_confirm_delete.html",
        {
            "role": role,
            "error": error,
        },
    )