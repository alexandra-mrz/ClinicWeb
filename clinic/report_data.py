from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import Appointment, Archive, Payment, Schedule, Specialty


class ReportDataError(Exception):
    pass


def local_date(value):
    if isinstance(value, str):
        value = parse_datetime(value)

    if not isinstance(value, datetime):
        raise ReportDataError(
            "В архивном снимке обнаружена некорректная дата"
        )

    if timezone.is_naive(value):
        raise ReportDataError(
            "В архивном снимке дата сохранена без часового пояса"
        )

    return timezone.localtime(value).date()


def money_value(value):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ReportDataError(
            "В архивном снимке обнаружена некорректная сумма"
        )

    if not amount.is_finite() or amount <= 0:
        raise ReportDataError(
            "В архивном снимке обнаружена недопустимая сумма оплаты"
        )

    return amount


def build_report_data(*, start_date=None, end_date=None):
    total_appointments = 0
    completed_appointments = 0
    total_income = Decimal("0.00")

    specialty_counts = Counter()
    monthly_income = defaultdict(lambda: Decimal("0.00"))

    def in_period(day):
        if start_date is not None and day < start_date:
            return False

        if end_date is not None and day > end_date:
            return False

        return True

    def add_appointment(start, status, specialty_name):
        nonlocal total_appointments
        nonlocal completed_appointments

        day = local_date(start)

        if not in_period(day):
            return

        total_appointments += 1

        if status == "Завершен":
            completed_appointments += 1

        specialty_counts[specialty_name] += 1

    def add_payment(paid_at, amount):
        nonlocal total_income

        day = local_date(paid_at)
        amount = money_value(amount)

        if not in_period(day):
            return

        total_income += amount
        monthly_income[(day.year, day.month)] += amount

    appointments = Appointment.objects.order_by().values(
        "schedule__start",
        "status",
        "schedule__doctor__specialty__name",
    )

    for appointment in appointments.iterator():
        add_appointment(
            appointment["schedule__start"],
            appointment["status"],
            appointment["schedule__doctor__specialty__name"],
        )

    payments = Payment.objects.order_by().values(
        "paid_at",
        "amount",
    )

    for payment in payments.iterator():
        add_payment(
            payment["paid_at"],
            payment["amount"],
        )

    archives = (
        Archive.objects.filter(restored_at__isnull=True)
        .order_by("pk")
        .values("id", "original_appointment_id", "snapshot")
    )

    for archive in archives.iterator():
        try:
            snapshot = archive["snapshot"]

            if (
                not isinstance(snapshot, dict)
                or snapshot.get("version") != 1
            ):
                raise ReportDataError(
                    "Формат архивного снимка не поддерживается"
                )

            appointment = snapshot["appointment"]

            if (
                appointment["model"]
                != Appointment._meta.label_lower
                or appointment["pk"]
                != archive["original_appointment_id"]
            ):
                raise ReportDataError(
                    "Прием в снимке не соответствует архивной записи"
                )

            fields = appointment["fields"]
            related = snapshot["related"]

            slots = [
                record
                for record in related
                if record["model"] == Schedule._meta.label_lower
                and record["pk"] == fields["schedule"]
            ]

            specialties = [
                record
                for record in related
                if record["model"] == Specialty._meta.label_lower
            ]

            if len(slots) != 1 or len(specialties) != 1:
                raise ReportDataError(
                    "В снимке отсутствует однозначная связь "
                    "с расписанием или специальностью"
                )

            specialty_name = specialties[0]["fields"]["name"]

            if not isinstance(specialty_name, str):
                raise ReportDataError(
                    "В снимке некорректно указана специальность"
                )

            add_appointment(
                slots[0]["fields"]["start"],
                fields["status"],
                specialty_name,
            )

            for payment in snapshot["payments"]:
                payment_fields = payment["fields"]

                if (
                    payment["model"] != Payment._meta.label_lower
                    or payment_fields["appointment"]
                    != archive["original_appointment_id"]
                ):
                    raise ReportDataError(
                        "Оплата в снимке не соответствует приему"
                    )

                add_payment(
                    payment_fields["paid_at"],
                    payment_fields["amount"],
                )

        except (
            ReportDataError,
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
        ) as exc:
            raise ReportDataError(
                f"Не удалось сформировать отчет – "
                f"проверьте архивную запись № {archive['id']}"
            ) from exc

    specialty_labels = sorted(
        specialty_counts,
        key=str.casefold,
    )
    months = sorted(monthly_income)

    return {
        "total_appointments": total_appointments,
        "completed_appointments": completed_appointments,
        "total_income": total_income,
        "specialty_labels": specialty_labels,
        "specialty_values": [
            specialty_counts[name]
            for name in specialty_labels
        ],
        "income_labels": [
            f"{month:02d}.{year}"
            for year, month in months
        ],
        "income_values": [
            float(monthly_income[month])
            for month in months
        ],
    }