from decimal import Decimal

from django import forms

from .models import Service


class ServiceForm(forms.ModelForm):
    class Meta:
        model = Service
        fields = [
            "name",
            "category",
            "current_price",
        ]
        labels = {
            "name": "Название услуги",
            "category": "Категория",
            "current_price": "Текущая цена, руб",
        }
        widgets = {
            "current_price": forms.NumberInput(
                attrs={
                    "min": "0",
                    "step": "0.01",
                },
            ),
        }
        error_messages = {
            "name": {
                "required": "Введите название услуги",
            },
            "category": {
                "required": "Выберите категорию",
                "invalid_choice": "Выберите существующую категорию",
            },
            "current_price": {
                "required": "Введите цену услуги",
                "invalid": "Введите корректную цену",
            },
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].empty_label = "Выберите категорию"

    def clean_current_price(self):
        price = self.cleaned_data["current_price"]

        if price < Decimal("0"):
            raise forms.ValidationError(
                "Цена услуги не может быть отрицательной",
            )

        return price