from decimal import Decimal

from django import forms
from django.utils import timezone

from .models import Appointment, Payment


class AppointmentChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        start = timezone.localtime(obj.schedule.start)

        return (
            f"Прием № {obj.pk} | {obj.patient} | "
            f"{start:%d.%m.%Y %H:%M} | {obj.service.name}"
        )


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = [
            "amount",
            "paid_at",
            "method",
        ]
        labels = {
            "amount": "Сумма, руб",
            "paid_at": "Дата и время оплаты",
            "method": "Способ оплаты",
        }
        widgets = {
            "amount": forms.NumberInput(
                attrs={
                    "min": "0.01",
                    "step": "0.01",
                },
            ),
            "paid_at": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={
                    "type": "datetime-local",
                    "step": "60",
                },
            ),
            "method": forms.TextInput(
                attrs={
                    "placeholder": "Например, наличные или карта",
                },
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["paid_at"].input_formats = [
            "%Y-%m-%dT%H:%M",
            "%Y-%m-%dT%H:%M:%S",
        ]

        if not self.is_bound and self.instance.pk is None:
            self.initial.setdefault(
                "paid_at",
                timezone.localtime().replace(second=0, microsecond=0),
            )

    def clean_amount(self):
        amount = self.cleaned_data["amount"]

        if amount <= Decimal("0"):
            raise forms.ValidationError(
                "Сумма оплаты должна быть больше нуля",
            )

        return amount


class PaymentCreateForm(PaymentForm):
    appointment = AppointmentChoiceField(
        queryset=Appointment.objects.none(),
        label="Прием",
        empty_label="Выберите прием",
        error_messages={
            "required": "Выберите прием",
            "invalid_choice": "Выберите существующий прием",
        },
    )

    class Meta(PaymentForm.Meta):
        fields = [
            "appointment",
            "amount",
            "paid_at",
            "method",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["appointment"].queryset = (
            Appointment.objects.select_related(
                "patient",
                "schedule",
                "service",
            )
            .order_by("-schedule__start", "-id")
        )