from django import forms

from .models import Diagnosis, ServiceCategory, Specialty


class SpecialtyForm(forms.ModelForm):
    class Meta:
        model = Specialty
        fields = ["name"]
        labels = {
            "name": "Название специальности",
        }
        error_messages = {
            "name": {
                "required": "Введите название специальности",
                "unique": (
                    "Специальность с таким названием уже существует"
                ),
                "max_length": (
                    "Название специальности должно содержать "
                    "не более 100 символов"
                ),
            },
        }


class ServiceCategoryForm(forms.ModelForm):
    class Meta:
        model = ServiceCategory
        fields = ["name"]
        labels = {
            "name": "Название категории",
        }
        error_messages = {
            "name": {
                "required": "Введите название категории",
                "unique": (
                    "Категория услуг с таким названием уже существует"
                ),
                "max_length": (
                    "Название категории должно содержать "
                    "не более 100 символов"
                ),
            },
        }


class DiagnosisForm(forms.ModelForm):
    class Meta:
        model = Diagnosis
        fields = ["code", "name"]
        labels = {
            "code": "Код диагноза",
            "name": "Название диагноза",
        }
        error_messages = {
            "code": {
                "required": "Введите код диагноза",
                "unique": "Диагноз с таким кодом уже существует",
                "max_length": (
                    "Код диагноза должен содержать "
                    "не более 20 символов"
                ),
            },
            "name": {
                "required": "Введите название диагноза",
                "max_length": (
                    "Название диагноза должно содержать "
                    "не более 255 символов"
                ),
            },
        }