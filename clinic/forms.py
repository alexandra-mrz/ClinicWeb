from django import forms

from .models import Diagnosis, Service, Specialty
from django.contrib.auth.hashers import check_password, make_password

from .models import ClinicUser

class AppointmentSearchForm(forms.Form):
    patient = forms.CharField(
        label="ФИО пациента",
        required=False,
        max_length=300,
    )
    policy_number = forms.CharField(
        label="Номер полиса",
        required=False,
        max_length=30,
    )
    doctor = forms.CharField(
        label="ФИО врача",
        required=False,
        max_length=300,
    )
    specialty = forms.ModelChoiceField(
        label="Специальность",
        queryset=Specialty.objects.all(),
        required=False,
        empty_label="Все специальности",
    )
    service = forms.ModelChoiceField(
        label="Услуга",
        queryset=Service.objects.all(),
        required=False,
        empty_label="Все услуги",
    )
    diagnosis = forms.ModelChoiceField(
        label="Диагноз",
        queryset=Diagnosis.objects.all(),
        required=False,
        empty_label="Все диагнозы",
    )
    date = forms.DateField(
        label="Дата приема",
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={"type": "date"},
        ),
        error_messages={
            "invalid": "Укажите корректную дату приема",
        },
    )
    text = forms.CharField(
        label="Поиск в заметках и заключениях",
        required=False,
        max_length=500,
        widget=forms.TextInput(
            attrs={"placeholder": "Слово или часть фразы"},
        ),
    )

class ReportPeriodForm(forms.Form):
    start_date = forms.DateField(
        label="Начало периода",
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={"type": "date"},
        ),
        error_messages={
            "invalid": "Укажите корректную дату начала периода",
        },
    )
    end_date = forms.DateField(
        label="Конец периода",
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={"type": "date"},
        ),
        error_messages={
            "invalid": "Укажите корректную дату окончания периода",
        },
    )

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")

        if start_date and end_date and start_date > end_date:
            self.add_error(
                "end_date",
                "Конец периода не может быть раньше начала",
            )

        return cleaned_data

class ClinicLoginForm(forms.Form):
    username = forms.CharField(
        label="Логин",
        max_length=50,
        widget=forms.TextInput(
            attrs={
                "autocomplete": "username",
                "autofocus": True,
            }
        ),
        error_messages={
            "required": "Введите логин",
            "max_length": "Логин не должен превышать 50 символов",
        },
    )
    password = forms.CharField(
        label="Пароль",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "current-password",
            }
        ),
        error_messages={
            "required": "Введите пароль",
        },
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = None

    def clean(self):
        cleaned_data = super().clean()

        username = cleaned_data.get("username")
        password = cleaned_data.get("password")

        if not username or not password:
            return cleaned_data

        user = (
            ClinicUser.objects
            .select_related("role")
            .filter(username=username)
            .first()
        )

        if user is None:
            # Выполняем хеширование и для отсутствующего пользователя
            make_password(password)
            password_valid = False
        else:
            password_valid = check_password(
                password,
                user.password_hash,
            )

        if (
            user is None
            or not password_valid
            or user.active != 1
        ):
            raise forms.ValidationError(
                "Неверный логин или пароль либо учетная запись отключена"
            )

        self.user = user
        return cleaned_data