from django.db import models


class Patient(models.Model):
    id = models.AutoField(
        primary_key=True,
        db_column="id_пациента",
    )
    last_name = models.CharField(
        max_length=100,
        db_column="Фамилия",
    )
    first_name = models.CharField(
        max_length=100,
        db_column="Имя",
    )
    patronymic = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        db_column="Отчество",
    )
    birth_date = models.DateField(
        db_column="Дата_рождения",
    )
    policy_number = models.CharField(
        max_length=30,
        unique=True,
        null=True,
        blank=True,
        db_column="Номер_полиса",
    )
    phone = models.CharField(
        max_length=30,
        null=True,
        blank=True,
        db_column="Телефон",
    )
    email = models.CharField(
        max_length=254,
        null=True,
        blank=True,
        db_column="Почта",
    )

    class Meta:
        managed = False
        db_table = "пациенты"
        verbose_name = "Пациент"
        verbose_name_plural = "Пациенты"
        ordering = ["last_name", "first_name", "id"]

    def __str__(self):
        return " ".join(
            part
            for part in [
                self.last_name,
                self.first_name,
                self.patronymic,
            ]
            if part
        )

class Specialty(models.Model):
    id = models.AutoField(
        primary_key=True,
        db_column="id_специальности",
    )
    name = models.CharField(
        max_length=100,
        unique=True,
        db_column="название",
    )

    class Meta:
        managed = False
        db_table = "специальность"
        verbose_name = "Специальность"
        verbose_name_plural = "Специальности"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Doctor(models.Model):
    id = models.AutoField(
        primary_key=True,
        db_column="id_врача",
    )
    last_name = models.CharField(
        max_length=100,
        db_column="Фамилия",
    )
    first_name = models.CharField(
        max_length=100,
        db_column="Имя",
    )
    patronymic = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        db_column="Отчество",
    )
    specialty = models.ForeignKey(
        Specialty,
        on_delete=models.PROTECT,
        db_column="id_специальности",
        related_name="doctors",
    )
    phone = models.CharField(
        max_length=30,
        null=True,
        blank=True,
        db_column="Телефон",
    )

    class Meta:
        managed = False
        db_table = "врачи"
        verbose_name = "Врач"
        verbose_name_plural = "Врачи"
        ordering = ["last_name", "first_name", "id"]

    def __str__(self):
        return " ".join(
            part
            for part in [
                self.last_name,
                self.first_name,
                self.patronymic,
            ]
            if part
        )

class ServiceCategory(models.Model):
    id = models.AutoField(
        primary_key=True,
        db_column="id_категории",
    )
    name = models.CharField(
        max_length=100,
        unique=True,
        db_column="Название",
    )

    class Meta:
        managed = False
        db_table = "категории_услуг"
        verbose_name = "Категория услуг"
        verbose_name_plural = "Категории услуг"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Service(models.Model):
    id = models.AutoField(
        primary_key=True,
        db_column="id_услуги",
    )
    name = models.CharField(
        max_length=200,
        db_column="Название",
    )
    category = models.ForeignKey(
        ServiceCategory,
        on_delete=models.PROTECT,
        db_column="id_категории",
        related_name="services",
    )
    current_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        db_column="Текущая_цена",
    )

    class Meta:
        managed = False
        db_table = "услуги"
        verbose_name = "Услуга"
        verbose_name_plural = "Услуги"
        ordering = ["name", "id"]

    def __str__(self):
        return self.name

class Diagnosis(models.Model):
    id = models.AutoField(
        primary_key=True,
        db_column="id_диагноза",
    )
    code = models.CharField(
        max_length=20,
        unique=True,
        db_column="Код",
    )
    name = models.CharField(
        max_length=255,
        db_column="Название",
    )

    class Meta:
        managed = False
        db_table = "диагнозы"
        verbose_name = "Диагноз"
        verbose_name_plural = "Диагнозы"
        ordering = ["name"]

    def __str__(self):
        return f"{self.code} – {self.name}"


class Schedule(models.Model):
    id = models.AutoField(
        primary_key=True,
        db_column="id_расписания",
    )
    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.PROTECT,
        db_column="id_врача",
        related_name="schedule_slots",
    )
    start = models.DateTimeField(
        db_column="Начало",
    )
    end = models.DateTimeField(
        db_column="Окончание",
    )

    class Meta:
        managed = False
        db_table = "расписание"
        verbose_name = "Слот расписания"
        verbose_name_plural = "Расписание"
        ordering = ["start", "id"]

    def __str__(self):
        return f"{self.doctor} – {self.start}"


class Appointment(models.Model):
    id = models.AutoField(
        primary_key=True,
        db_column="id_приема",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        db_column="id_пациента",
        related_name="appointments",
    )
    schedule = models.OneToOneField(
        Schedule,
        on_delete=models.PROTECT,
        db_column="id_расписания",
        related_name="appointment",
    )
    status = models.CharField(
        max_length=30,
        choices=[
            ("Отменен", "Отменен"),
            ("Запланирован", "Запланирован"),
            ("Завершен", "Завершен"),
        ],
        db_column="Статус",
    )
    notes = models.TextField(
        null=True,
        blank=True,
        db_column="Заметки",
    )
    conclusion = models.TextField(
        null=True,
        blank=True,
        db_column="Заключение",
    )
    service = models.ForeignKey(
        Service,
        on_delete=models.PROTECT,
        db_column="id_услуги",
        related_name="appointments",
    )
    price_at_appointment = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        db_column="Цена_на_момент_приема",
    )
    diagnosis = models.ForeignKey(
        Diagnosis,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        db_column="id_диагноза",
        related_name="appointments",
    )
    prescriptions = models.TextField(
        null=True,
        blank=True,
        db_column="Назначения",
    )
    prescription_date = models.DateTimeField(
        null=True,
        blank=True,
        db_column="Дата_назначения",
    )

    class Meta:
        managed = False
        db_table = "приемы"
        verbose_name = "Прием"
        verbose_name_plural = "Приемы"
        ordering = ["-schedule__start", "-id"]

    def __str__(self):
        return f"Прием № {self.pk}"

class Payment(models.Model):
    id = models.AutoField(
        primary_key=True,
        db_column="id_оплаты",
    )
    appointment = models.ForeignKey(
        Appointment,
        on_delete=models.PROTECT,
        db_column="id_приема",
        related_name="payments",
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        db_column="Сумма",
    )
    paid_at = models.DateTimeField(
        db_column="Дата_оплаты",
    )
    method = models.CharField(
        max_length=30,
        db_column="Способ_оплаты",
    )

    class Meta:
        managed = False
        db_table = "оплаты"
        verbose_name = "Оплата"
        verbose_name_plural = "Оплаты"
        ordering = ["-paid_at", "-id"]

    def __str__(self):
        return f"Оплата № {self.pk}"

class Role(models.Model):
    id = models.AutoField(
        primary_key=True,
        db_column="id_роли",
    )
    name = models.CharField(
        max_length=50,
        unique=True,
        db_column="Название",
    )
    description = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        db_column="Описание",
    )

    class Meta:
        managed = False
        db_table = "роли"
        verbose_name = "Роль"
        verbose_name_plural = "Роли"
        ordering = ["id"]

    def __str__(self):
        return self.name


class ClinicUser(models.Model):
    id = models.AutoField(
        primary_key=True,
        db_column="id_пользователя",
    )
    username = models.CharField(
        max_length=50,
        unique=True,
        db_column="Логин",
    )
    password_hash = models.CharField(
        max_length=255,
        db_column="Хеш_пароля",
    )
    last_name = models.CharField(
        max_length=100,
        db_column="Фамилия",
    )
    first_name = models.CharField(
        max_length=100,
        db_column="Имя",
    )
    patronymic = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        db_column="Отчество",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        db_column="id_роли",
        related_name="users",
    )
    active = models.PositiveSmallIntegerField(
        default=1,
        db_column="Активен",
    )

    class Meta:
        managed = False
        db_table = "пользователи"
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"
        ordering = ["username"]

    def __str__(self):
        return self.username

class AuditLog(models.Model):
    id = models.AutoField(
        primary_key=True,
        db_column="id_лога",
    )
    user = models.ForeignKey(
        ClinicUser,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        db_column="id_пользователя",
        related_name="audit_logs",
    )
    occurred_at = models.DateTimeField(
        db_column="Дата_события",
    )
    action = models.CharField(
        max_length=50,
        db_column="Действие",
    )
    table_name = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        db_column="Таблица",
    )
    record_id = models.PositiveIntegerField(
        null=True,
        blank=True,
        db_column="id_записи",
    )

    class Meta:
        managed = False
        db_table = "логи"
        verbose_name = "Событие журнала"
        verbose_name_plural = "Журнал событий"
        ordering = ["-occurred_at", "-id"]

    def __str__(self):
        return f"{self.action} – {self.occurred_at}"

class Archive(models.Model):
    id = models.AutoField(
        primary_key=True,
        db_column="id_архива",
    )
    original_appointment_id = models.IntegerField(
        unique=True,
        db_column="id_приема",
    )
    archived_by_id = models.PositiveIntegerField(
        db_index=True,
        db_column="id_пользователя",
    )
    archived_at = models.DateTimeField(
        db_column="Дата_архивации",
    )
    reason = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        db_column="Причина",
    )
    snapshot = models.JSONField(
        db_column="Снимок",
    )
    restored_at = models.DateTimeField(
        null=True,
        blank=True,
        db_column="Дата_восстановления",
    )

    class Meta:
        managed = False
        db_table = "архивы"
        verbose_name = "Архив приема"
        verbose_name_plural = "Архивы приемов"
        ordering = ["-archived_at", "-id"]

    def __str__(self):
        return f"Архив приема № {self.original_appointment_id}"