from django.utils.crypto import constant_time_compare

from .auth_utils import get_clinic_session_hash
from .models import ClinicUser


class ClinicUserMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.clinic_user = None

        user_id = request.session.get("clinic_user_id")

        if user_id is not None:
            valid_id = (
                type(user_id) is int
                and 0 < user_id <= 4294967295
            )

            if valid_id:
                user = (
                    ClinicUser.objects
                    .select_related("role")
                    .filter(
                        pk=user_id,
                        active=1,
                    )
                    .first()
                )
            else:
                user = None

            session_hash = request.session.get(
                "clinic_auth_hash"
            )

            valid_session = False

            if user is not None and isinstance(session_hash, str):
                valid_session = constant_time_compare(
                    session_hash,
                    get_clinic_session_hash(user),
                )

            if valid_session:
                request.clinic_user = user
            else:
                request.session.flush()

        return self.get_response(request)