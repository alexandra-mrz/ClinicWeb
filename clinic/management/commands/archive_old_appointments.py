from datetime import datetime, time

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, transaction
from django.utils import timezone

from clinic.archive_views import (
    ArchiveConflict,
    archive_appointment,
    archive_cutoff,
)
from clinic.audit import write_audit_log
from clinic.models import Appointment, Archive, ClinicUser, Role


class Command(BaseCommand):
    help = "Архивация приемов старше трех лет"

    def add_arguments(self, parser):
        parser.add_argument(
            "--execute",
            action="store_true",
            help="Выполнить перенос данных в архив",
        )

    def handle(self, *args, **options):
        cutoff = archive_cutoff()
        boundary = timezone.make_aware(
            datetime.combine(cutoff, time.min),
            timezone.get_default_timezone(),
        )

        protected_ids = Archive.objects.filter(
            restored_at__isnull=False,
        ).values("original_appointment_id")

        candidates = (
            Appointment.objects.filter(
                schedule__start__lt=boundary,
            )
            .exclude(pk__in=protected_ids)
            .order_by("pk")
        )

        candidate_ids = list(
            candidates.values_list("pk", flat=True)
        )

        self.stdout.write(
            f"Начало проверки – "
            f"{timezone.localtime():%d.%m.%Y %H:%M:%S}"
        )
        self.stdout.write(
            f"Архивируются приемы с датой раньше "
            f"{cutoff:%d.%m.%Y}"
        )
        self.stdout.write(
            f"Найдено кандидатов – {len(candidate_ids)}"
        )

        if not options["execute"]:
            self.stdout.write(
                "Режим просмотра – данные не изменены"
            )

            for appointment_id in candidate_ids:
                self.stdout.write(
                    f"Кандидат – прием № {appointment_id}"
                )

            return

        user = self.get_system_user()

        write_audit_log(
            user=user,
            action="Начало автоархивации",
            table_name="архивы",
        )

        archived = 0
        skipped = 0
        failed = 0

        for appointment_id in candidate_ids:
            try:
                with transaction.atomic():
                    appointment = (
                        Appointment.objects.select_for_update()
                        .filter(pk=appointment_id)
                        .first()
                    )

                    if appointment is None:
                        skipped += 1
                        continue

                    previous_archive = (
                        Archive.objects.select_for_update()
                        .filter(
                            original_appointment_id=appointment_id,
                        )
                        .first()
                    )

                    if previous_archive is not None:
                        skipped += 1
                        self.stdout.write(
                            f"Пропущен прием № {appointment_id} – "
                            f"для него уже существует архивная запись"
                        )
                        continue

                    archive_id = archive_appointment(
                        appointment_id=appointment_id,
                        user=user,
                        reason="Ежемесячная автоматическая архивация",
                    )

                archived += 1
                self.stdout.write(
                    f"Прием № {appointment_id} перенесен "
                    f"в архив № {archive_id}"
                )

            except ArchiveConflict as exc:
                skipped += 1
                self.stdout.write(
                    f"Пропущен прием № {appointment_id} – {exc}"
                )

            except DatabaseError as exc:
                failed += 1
                self.stderr.write(
                    f"Ошибка приема № {appointment_id} – {exc}"
                )

        write_audit_log(
            user=user,
            action="Конец автоархивации",
            table_name="архивы",
        )

        self.stdout.write(
            f"Перенесено – {archived}"
        )
        self.stdout.write(
            f"Пропущено – {skipped}"
        )
        self.stdout.write(
            f"Ошибок – {failed}"
        )
        self.stdout.write(
            f"Окончание – "
            f"{timezone.localtime():%d.%m.%Y %H:%M:%S}"
        )

        if failed:
            raise CommandError(
                "Архивация завершена с ошибками – "
                "проверьте журнал запуска"
            )

    def get_system_user(self):
        with transaction.atomic():
            role = Role.objects.filter(
                name="Оператор БД",
            ).first()

            if role is None:
                raise CommandError(
                    'Не найдена роль "Оператор БД"'
                )

            user, created = ClinicUser.objects.get_or_create(
                username="system_archive",
                defaults={
                    "password_hash": make_password(None),
                    "last_name": "Система",
                    "first_name": "Архивация",
                    "patronymic": None,
                    "role": role,
                    "active": 0,
                },
            )

            if not created:
                if (
                    user.active != 0
                    or user.role_id != role.pk
                    or not user.password_hash.startswith("!")
                ):
                    raise CommandError(
                        "Учетная запись system_archive "
                        "не соответствует служебным настройкам"
                    )

            if created:
                write_audit_log(
                    user=user,
                    action="Создание служебной записи",
                    table_name="пользователи",
                    record_id=user.pk,
                )

            return user