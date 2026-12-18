from django.core.paginator import Paginator


from .decorators import clinic_roles_required
from .models import AuditLog
from .models import ClinicUser
from django.contrib.auth.hashers import make_password
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .audit import write_audit_log
from .security_forms import ClinicUserCreateForm
from django.shortcuts import get_object_or_404

from .security_forms import ClinicUserUpdateForm
from .security_forms import ClinicUserPasswordForm
from django.shortcuts import get_object_or_404

from .models import Service



@clinic_roles_required("Администратор безопасности")
def audit_log_list(request):
    logs = (
        AuditLog.objects
        .select_related("user")
        .order_by("-occurred_at", "-id")
    )

    paginator = Paginator(logs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "clinic/audit_logs.html",
        {"page_obj": page_obj},
    )

@clinic_roles_required("Администратор безопасности")
def user_list(request):
    users = (
        ClinicUser.objects
        .select_related("role")
        .order_by("username")
    )

    paginator = Paginator(users, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "clinic/users.html",
        {"page_obj": page_obj},
    )

@clinic_roles_required("Администратор безопасности")
@require_http_methods(["GET", "POST"])
def user_create(request):
    form = ClinicUserCreateForm(
        request.POST if request.method == "POST" else None,
        label_suffix="",
    )

    if request.method == "POST" and form.is_valid():
        user = form.save(commit=False)
        user.password_hash = make_password(
            form.cleaned_data["password"]
        )
        user.active = int(form.cleaned_data["active"])

        try:
            with transaction.atomic():
                user.save(force_insert=True)

                write_audit_log(
                    user=request.clinic_user,
                    action="Создание пользователя",
                    table_name="пользователи",
                    record_id=user.pk,
                )
        except IntegrityError:
            form.add_error(
                None,
                "Не удалось сохранить пользователя – "
                "возможно, логин уже занят или выбранная роль удалена",
            )
        else:
            return redirect("user_list")

    return render(
        request,
        "clinic/user_form.html",
        {"form": form},
    )

@clinic_roles_required("Администратор безопасности")
@require_http_methods(["GET", "POST"])
@transaction.atomic
def user_update(request, user_id):
    accounts = ClinicUser.objects.all()

    if request.method == "POST":
        accounts = accounts.select_for_update()

    account = get_object_or_404(accounts, pk=user_id)

    form = ClinicUserUpdateForm(
        request.POST if request.method == "POST" else None,
        instance=account,
        label_suffix="",
    )

    if request.method == "POST" and form.is_valid():
        if account.pk == request.clinic_user.pk:
            if not form.cleaned_data["active"]:
                form.add_error(
                    "active",
                    "Нельзя отключить собственную учетную запись",
                )

            if (
                form.cleaned_data["role"].pk
                != request.clinic_user.role_id
            ):
                form.add_error(
                    "role",
                    "Нельзя изменить собственную роль",
                )

        if not form.errors:
            try:
                with transaction.atomic():
                    updated_account = form.save(commit=False)
                    updated_account.active = int(
                        form.cleaned_data["active"]
                    )
                    updated_account.save(
                        update_fields=[
                            "username",
                            "last_name",
                            "first_name",
                            "patronymic",
                            "role",
                            "active",
                        ]
                    )

                    write_audit_log(
                        user=request.clinic_user,
                        action="Изменение пользователя",
                        table_name="пользователи",
                        record_id=updated_account.pk,
                    )
            except IntegrityError:
                form.add_error(
                    None,
                    "Не удалось сохранить изменения – "
                    "возможно, логин уже занят или выбранная роль удалена",
                )
            else:
                return redirect("user_list")

    return render(
        request,
        "clinic/user_form.html",
        {
            "form": form,
            "editing": True,
            "account": account,
        },
    )

@clinic_roles_required("Администратор безопасности")
@require_http_methods(["GET", "POST"])
@transaction.atomic
def user_password_change(request, user_id):
    accounts = ClinicUser.objects.all()

    if request.method == "POST":
        accounts = accounts.select_for_update()

    account = get_object_or_404(accounts, pk=user_id)

    form = ClinicUserPasswordForm(
        request.POST if request.method == "POST" else None,
        user=account,
        label_suffix="",
    )

    if request.method == "POST" and form.is_valid():
        account.password_hash = make_password(
            form.cleaned_data["password"]
        )

        account.save(update_fields=["password_hash"])

        write_audit_log(
            user=request.clinic_user,
            action="Смена пароля пользователя",
            table_name="пользователи",
            record_id=account.pk,
        )

        if account.pk == request.clinic_user.pk:
            request.session.flush()
            return redirect("login")

        return redirect("user_list")

    return render(
        request,
        "clinic/user_password_form.html",
        {
            "form": form,
            "account": account,
        },
    )

