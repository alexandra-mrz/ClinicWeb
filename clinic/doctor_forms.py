from django import forms

from .models import Doctor


class DoctorForm(forms.ModelForm):
    class Meta:
        model = Doctor
        fields = [
            "last_name",
            "first_name",
            "patronymic",
            "specialty",
            "phone",
        ]
        labels = {
            "last_name": "Фамилия",
            "first_name": "Имя",
            "patronymic": "Отчество",
            "specialty": "Специальность",
            "phone": "Телефон",
        }
        error_messages = {
            "specialty": {
                "required": "Выберите специальность",
                "invalid_choice": "Выберите существующую специальность",
            },
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["specialty"].empty_label = (
            "Выберите специальность"
        )