from functools import wraps

from django.shortcuts import redirect
from django.views.decorators.cache import never_cache
from django.core.exceptions import PermissionDenied

def clinic_login_required(view_func):
    @wraps(view_func)
    def wrapped_view(request, *args, **kwargs):
        if request.clinic_user is None:
            return redirect("login")

        return view_func(request, *args, **kwargs)

    return never_cache(wrapped_view)

def clinic_roles_required(*allowed_roles):
    def decorator(view_func):
        @wraps(view_func)
        def wrapped_view(request, *args, **kwargs):
            user = request.clinic_user

            if user is None:
                return redirect("login")

            if user.role.name not in allowed_roles:
                raise PermissionDenied(
                    "У вашей роли нет доступа к этому разделу"
                )

            return view_func(request, *args, **kwargs)

        return never_cache(wrapped_view)

    return decorator