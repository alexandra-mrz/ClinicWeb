from django.middleware.csrf import rotate_token
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from .forms import ClinicLoginForm
from .audit import write_audit_log
from django.core.exceptions import PermissionDenied
from .auth_utils import get_clinic_session_hash

def redirect_to_workplace(user):
    if user.role.name == "Оператор БД":
        return redirect("patient_list")

    if user.role.name == "Администратор безопасности":
        return redirect("audit_log_list")

    if user.role.name == "Администратор БД":
        return redirect("db_admin_dashboard")

    raise PermissionDenied(
        "Для вашей роли доступ к рабочим разделам не предоставлен"
    )
@never_cache
@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.clinic_user is not None:
        return redirect_to_workplace(request.clinic_user)

    form = ClinicLoginForm(
        request.POST if request.method == "POST" else None,
        label_suffix="",
    )

    if request.method == "POST" and form.is_valid():
        # Удаляем прежнюю сессию перед созданием новой
        request.session.flush()
        request.session["clinic_user_id"] = form.user.pk
        request.session["clinic_auth_hash"] = (
            get_clinic_session_hash(form.user)
        )
        request.session.set_expiry(30 * 60)

        # Обновляем CSRF-токен после входа
        rotate_token(request)

        write_audit_log(
            user=form.user,
            action="Вход в систему",
            table_name="пользователи",
            record_id=form.user.pk,
        )

        return redirect_to_workplace(form.user)

    return render(
        request,
        "clinic/login.html",
        {"form": form},
    )


@never_cache
@require_POST
def logout_view(request):
    user = request.clinic_user

    request.session.flush()
    rotate_token(request)

    if user is not None:
        write_audit_log(
            user=user,
            action="Выход из системы",
            table_name="пользователи",
            record_id=user.pk,
        )

    return redirect("login")