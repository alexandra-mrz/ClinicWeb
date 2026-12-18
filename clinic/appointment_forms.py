from django import forms
from django.utils import timezone

from .models import Appointment, Schedule


class ScheduleChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        start = timezone.localtime(obj.start)
        end = timezone.localtime(obj.end)

        return (
            f"№ {obj.pk} | {obj.doctor} | "
            f"{start:%d.%m.%Y %H:%M} – {end:%H:%M}"
        )


class AppointmentCreateForm(forms.ModelForm):
    schedule = ScheduleChoiceField(
        queryset=Schedule.objects.none(),
        label="Свободный слот",
        empty_label="Выберите свободный слот",
        error_messages={
            "required": "Выберите свободный слот",
            "invalid_choice": (
                "Слот недоступен – обновите страницу "
                "и выберите свободный слот"
            ),
        },
    )

    class Meta:
        model = Appointment
        fields = [
            "patient",
            "schedule",
            "service",
            "status",
            "notes",
            "conclusion",
            "diagnosis",
            "prescriptions",
            "prescription_date",
        ]
        labels = {
            "patient": "Пациент",
            "service": "Услуга",
            "status": "Статус",
            "notes": "Заметки",
            "conclusion": "Заключение",
            "diagnosis": "Диагноз",
            "prescriptions": "Назначения",
            "prescription_date": "Дата и время назначения",
        }
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 3}),
            "conclusion": forms.Textarea(attrs={"rows": 3}),
            "prescriptions": forms.Textarea(attrs={"rows": 3}),
            "prescription_date": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={
                    "type": "datetime-local",
                    "step": "60",
                },
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["patient"].empty_label = "Выберите пациента"
        self.fields["service"].empty_label = "Выберите услугу"
        self.fields["diagnosis"].empty_label = "Не указан"

        self.fields["schedule"].queryset = (
            Schedule.objects
            .filter(appointment__isnull=True)
            .select_related("doctor")
            .order_by("start", "id")
        )

        self.fields["status"].initial = "Запланирован"
        self.fields["prescription_date"].input_formats = [
            "%Y-%m-%dT%H:%M",
            "%Y-%m-%dT%H:%M:%S",
        ]

class AppointmentUpdateForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = [
            "status",
            "notes",
            "conclusion",
            "diagnosis",
            "prescriptions",
            "prescription_date",
        ]
        labels = {
            "status": "Статус",
            "notes": "Заметки",
            "conclusion": "Заключение",
            "diagnosis": "Диагноз",
            "prescriptions": "Назначения",
            "prescription_date": "Дата и время назначения",
        }
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 3}),
            "conclusion": forms.Textarea(attrs={"rows": 3}),
            "prescriptions": forms.Textarea(attrs={"rows": 3}),
            "prescription_date": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={
                    "type": "datetime-local",
                    "step": "60",
                },
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["diagnosis"].empty_label = "Не указан"
        self.fields["prescription_date"].input_formats = [
            "%Y-%m-%dT%H:%M",
            "%Y-%m-%dT%H:%M:%S",
        ]