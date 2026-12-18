from decimal import Decimal

from django.db.models import Prefetch
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import Appointment, Archive, Payment
from .report_data import ReportDataError


def full_name(fields):
    return " ".join(
        str(fields.get(name) or "")
        for name in ("last_name", "first_name", "patronymic")
        if fields.get(name)
    )


def snapshot_datetime(value):
    if value is None:
        return None

    result = parse_datetime(value)

    if result is None or timezone.is_naive(result):
        raise ReportDataError(
            "В архивном снимке некорректно указана дата"
        )

    return result


def build_report_details(*, start_date=None, end_date=None):
    rows = []

    def in_period(value):
        day = timezone.localtime(value).date()

        return (
            (start_date is None or day >= start_date)
            and (end_date is None or day <= end_date)
        )

    appointments = (
        Appointment.objects.select_related(
            "patient",
            "schedule__doctor__specialty",
            "service__category",
            "diagnosis",
        )
        .prefetch_related(
            Prefetch(
                "payments",
                queryset=Payment.objects.order_by("paid_at", "pk"),
            )
        )
        .order_by("pk")
    )

    for appointment in appointments:
        if not in_period(appointment.schedule.start):
            continue

        payments = list(appointment.payments.all())
        paid = sum(
            (payment.amount for payment in payments),
            Decimal("0.00"),
        )

        rows.append(
            {
                "id": appointment.pk,
                "start": appointment.schedule.start,
                "patient": str(appointment.patient),
                "doctor": str(appointment.schedule.doctor),
                "specialty": appointment.schedule.doctor.specialty.name,
                "service": appointment.service.name,
                "category": appointment.service.category.name,
                "status": appointment.status,
                "price": appointment.price_at_appointment,
                "paid": paid,
                "balance": appointment.price_at_appointment - paid,
                "diagnosis": (
                    str(appointment.diagnosis)
                    if appointment.diagnosis_id
                    else None
                ),
                "notes": appointment.notes,
                "conclusion": appointment.conclusion,
                "prescriptions": appointment.prescriptions,
                "prescription_date": appointment.prescription_date,
                "payments": [
                    {
                        "id": payment.pk,
                        "paid_at": payment.paid_at,
                        "amount": payment.amount,
                        "method": payment.method,
                    }
                    for payment in payments
                ],
                "archived": False,
            }
        )

    archives = (
        Archive.objects.filter(restored_at__isnull=True)
        .order_by("pk")
    )

    for archive in archives.iterator():
        try:
            snapshot = archive.snapshot

            if snapshot.get("version") != 1:
                raise ValueError("Unsupported snapshot version")

            appointment = snapshot["appointment"]

            if (
                appointment["model"] != "clinic.appointment"
                or appointment["pk"] != archive.original_appointment_id
            ):
                raise ValueError("Appointment mismatch")

            fields = appointment["fields"]

            related = {
                (record["model"], record["pk"]): record["fields"]
                for record in snapshot["related"]
            }

            def related_fields(model_name, record_id):
                return related[(f"clinic.{model_name}", record_id)]

            slot = related_fields("schedule", fields["schedule"])
            start = snapshot_datetime(slot["start"])

            if start is None:
                raise ValueError("Appointment date is missing")

            if not in_period(start):
                continue

            patient = related_fields("patient", fields["patient"])
            doctor = related_fields("doctor", slot["doctor"])
            specialty = related_fields(
                "specialty",
                doctor["specialty"],
            )
            service = related_fields("service", fields["service"])
            category = related_fields(
                "servicecategory",
                service["category"],
            )

            diagnosis_text = None

            if fields.get("diagnosis") is not None:
                diagnosis = related_fields(
                    "diagnosis",
                    fields["diagnosis"],
                )
                diagnosis_text = (
                    f"{diagnosis['code']} – {diagnosis['name']}"
                )

            payments = []

            for saved_payment in snapshot["payments"]:
                payment = saved_payment["fields"]

                if (
                    saved_payment["model"] != "clinic.payment"
                    or payment["appointment"] != appointment["pk"]
                ):
                    raise ValueError("Payment mismatch")

                payments.append(
                    {
                        "id": saved_payment["pk"],
                        "paid_at": snapshot_datetime(payment["paid_at"]),
                        "amount": Decimal(str(payment["amount"])),
                        "method": payment["method"],
                    }
                )

            payments.sort(
                key=lambda payment: (
                    payment["paid_at"],
                    payment["id"],
                )
            )

            price = Decimal(str(fields["price_at_appointment"]))
            paid = sum(
                (payment["amount"] for payment in payments),
                Decimal("0.00"),
            )

            rows.append(
                {
                    "id": appointment["pk"],
                    "start": start,
                    "patient": full_name(patient),
                    "doctor": full_name(doctor),
                    "specialty": specialty["name"],
                    "service": service["name"],
                    "category": category["name"],
                    "status": fields["status"],
                    "price": price,
                    "paid": paid,
                    "balance": price - paid,
                    "diagnosis": diagnosis_text,
                    "notes": fields.get("notes"),
                    "conclusion": fields.get("conclusion"),
                    "prescriptions": fields.get("prescriptions"),
                    "prescription_date": snapshot_datetime(
                        fields.get("prescription_date")
                    ),
                    "payments": payments,
                    "archived": True,
                }
            )

        except (
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
            ArithmeticError,
            ReportDataError,
        ) as exc:
            raise ReportDataError(
                f"Не удалось прочитать подробные данные "
                f"архивной записи № {archive.pk}"
            ) from exc

    rows.sort(
        key=lambda row: (row["start"], row["id"]),
        reverse=True,
    )

    return rows