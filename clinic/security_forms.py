from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import ClinicUser


class ClinicUserCreateForm(forms.ModelForm):
    password = forms.CharField(
        label="Пароль",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password"}
        ),
    )
    password_confirmation = forms.CharField(
        label="Повторите пароль",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password"}
        ),
    )
    active = forms.BooleanField(
        label="Учетная запись активна",
        required=False,
        initial=True,
    )

    class Meta:
        model = ClinicUser
        fields = [
            "username",
            "last_name",
            "first_name",
            "patronymic",
            "role",
            "active",
        ]
        labels = {
            "username": "Логин",
            "last_name": "Фамилия",
            "first_name": "Имя",
            "patronymic": "Отчество",
            "role": "Роль",
        }
        error_messages = {
            "username": {
                "unique": "Пользователь с таким логином уже существует",
            },
        }

    def clean(self):
        cleaned_data = super().clean()

        password = cleaned_data.get("password")
        confirmation = cleaned_data.get("password_confirmation")

        if password and confirmation and password != confirmation:
            self.add_error(
                "password_confirmation",
                "Пароли не совпадают",
            )

        if password:
            candidate = ClinicUser(
                username=cleaned_data.get("username", ""),
                last_name=cleaned_data.get("last_name", ""),
                first_name=cleaned_data.get("first_name", ""),
            )

            try:
                validate_password(password, user=candidate)
            except ValidationError as error:
                self.add_error("password", error)

        return cleaned_data

class ClinicUserUpdateForm(forms.ModelForm):
    active = forms.BooleanField(
        label="Учетная запись активна",
        required=False,
    )

    class Meta:
        model = ClinicUser
        fields = [
            "username",
            "last_name",
            "first_name",
            "patronymic",
            "role",
            "active",
        ]
        labels = {
            "username": "Логин",
            "last_name": "Фамилия",
            "first_name": "Имя",
            "patronymic": "Отчество",
            "role": "Роль",
        }
        error_messages = {
            "username": {
                "unique": "Пользователь с таким логином уже существует",
            },
        }

class ClinicUserPasswordForm(forms.Form):
    password = forms.CharField(
        label="Новый пароль",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password"}
        ),
    )
    password_confirmation = forms.CharField(
        label="Повторите новый пароль",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password"}
        ),
    )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean(self):
        cleaned_data = super().clean()

        password = cleaned_data.get("password")
        confirmation = cleaned_data.get("password_confirmation")

        if password and confirmation and password != confirmation:
            self.add_error(
                "password_confirmation",
                "Пароли не совпадают",
            )

        if password:
            try:
                validate_password(password, user=self.user)
            except ValidationError as error:
                self.add_error("password", error)

        return cleaned_data