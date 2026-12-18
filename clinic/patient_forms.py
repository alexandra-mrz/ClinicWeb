from django import forms
from django.utils import timezone

from .models import Patient


class PatientForm(forms.ModelForm):
    email = forms.EmailField(
        label="Почта",
        required=False,
        max_length=254,
        error_messages={
            "invalid": "Введите корректный адрес электронной почты",
        },
    )

    class Meta:
        model = Patient
        fields = [
            "last_name",
            "first_name",
            "patronymic",
            "birth_date",
            "policy_number",
            "phone",
            "email",
        ]
        labels = {
            "last_name": "Фамилия",
            "first_name": "Имя",
            "patronymic": "Отчество",
            "birth_date": "Дата рождения",
            "policy_number": "Номер полиса",
            "phone": "Телефон",
        }
        widgets = {
            "birth_date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"},
            ),
        }
        error_messages = {
            "policy_number": {
                "unique": "Пациент с таким номером полиса уже существует",
            },
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["birth_date"].input_formats = ["%Y-%m-%d"]

    def clean_birth_date(self):
        birth_date = self.cleaned_data["birth_date"]

        if birth_date > timezone.localdate():
            raise forms.ValidationError(
                "Дата рождения не может быть в будущем"
            )

        return birth_date

    def clean_email(self):
        return self.cleaned_data.get("email") or None