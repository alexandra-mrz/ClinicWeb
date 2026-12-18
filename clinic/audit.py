from django.utils import timezone

from .models import AuditLog


def write_audit_log(
    *,
    user,
    action,
    table_name=None,
    record_id=None,
):
    return AuditLog.objects.create(
        user=user,
        occurred_at=timezone.now(),
        action=action,
        table_name=table_name,
        record_id=record_id,
    )