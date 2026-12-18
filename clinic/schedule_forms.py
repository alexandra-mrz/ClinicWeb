from django import forms

from .models import Schedule


class ScheduleForm(forms.ModelForm):
    class Meta:
        model = Schedule
        fields = [
            "doctor",
            "start",
            "end",
        ]
        labels = {
            "doctor": "Врач",
            "start": "Начало слота",
            "end": "Окончание слота",
        }
        widgets = {
            "start": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={
                    "type": "datetime-local",
                    "step": "60",
                },
            ),
            "end": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={
                    "type": "datetime-local",
                    "step": "60",
                },
            ),
        }
        error_messages = {
            "doctor": {
                "required": "Выберите врача",
                "invalid_choice": "Выберите существующего врача",
            },
            "start": {
                "required": "Укажите начало слота",
                "invalid": "Введите корректные дату и время",
            },
            "end": {
                "required": "Укажите окончание слота",
                "invalid": "Введите корректные дату и время",
            },
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["doctor"].empty_label = "Выберите врача"

        for field_name in ["start", "end"]:
            self.fields[field_name].input_formats = [
                "%Y-%m-%dT%H:%M",
                "%Y-%m-%dT%H:%M:%S",
            ]

    def clean(self):
        cleaned_data = super().clean()

        doctor = cleaned_data.get("doctor")
        start = cleaned_data.get("start")
        end = cleaned_data.get("end")

        if start is None or end is None:
            return cleaned_data

        if end <= start:
            self.add_error(
                "end",
                "Окончание слота должно быть позже начала",
            )
            return cleaned_data

        if doctor is None:
            return cleaned_data

        overlapping_slots = Schedule.objects.filter(
            doctor=doctor,
            start__lt=end,
            end__gt=start,
        )

        if self.instance.pk is not None:
            overlapping_slots = overlapping_slots.exclude(
                pk=self.instance.pk,
            )

        if overlapping_slots.exists():
            raise forms.ValidationError(
                "У выбранного врача уже есть слот, "
                "который пересекается с указанным временем",
            )

        return cleaned_data