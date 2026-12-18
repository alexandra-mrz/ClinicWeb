from django.utils.crypto import salted_hmac


def get_clinic_session_hash(user):
    return salted_hmac(
        key_salt="clinic.auth.session",
        value=user.password_hash,
        algorithm="sha256",
    ).hexdigest()