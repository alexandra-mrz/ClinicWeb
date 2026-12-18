from django import forms

from .models import Role


SYSTEM_ROLE_NAMES = frozenset({
    "Оператор БД",
    "Администратор безопасности",
    "Администратор БД",
})


class RoleForm(forms.ModelForm):
    class Meta:
        model = Role
        fields = ["name", "description"]
        labels = {
            "name": "Название роли",
            "description": "Описание",
        }
        widgets = {
            "description": forms.Textarea(
                attrs={"rows": 3},
            ),
        }
        error_messages = {
            "name": {
                "required": "Введите название роли",
                "unique": "Роль с таким названием уже существует",
                "max_length": (
                    "Название роли должно содержать "
                    "не более 50 символов"
                ),
            },
            "description": {
                "max_length": (
                    "Описание должно содержать "
                    "не более 255 символов"
                ),
            },
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.system_role = (
            self.instance.pk is not None
            and self.instance.name in SYSTEM_ROLE_NAMES
        )

        if self.system_role:
            self.fields["name"].disabled = True