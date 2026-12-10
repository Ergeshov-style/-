from django import forms
from django.utils import timezone

from core.forms import DateInput, StyledFormMixin

from .models import Student


class StudentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Student
        fields = [
            "student_id", "last_name", "first_name", "middle_name", "birth_date", "gender",
            "phone", "email", "faculty", "course", "group", "address",
        ]
        widgets = {"birth_date": DateInput()}
        help_texts = {
            "student_id": "Уникальный номер, например ST-2026-031",
            "phone": "Например: +996 700 123 456",
        }
        error_messages = {
            "student_id": {"unique": "Студент с таким номером билета уже зарегистрирован."},
        }

    def clean_student_id(self):
        return self.cleaned_data["student_id"].strip().upper()

    def clean_birth_date(self):
        birth_date = self.cleaned_data["birth_date"]
        today = timezone.localdate()
        if birth_date > today:
            raise forms.ValidationError("Дата рождения не может быть в будущем.")
        age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
        if age < 14 or age > 80:
            raise forms.ValidationError("Проверьте дату рождения: возраст должен быть от 14 до 80 лет.")
        return birth_date

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        if phone:
            digits = [c for c in phone if c.isdigit()]
            if len(digits) < 9 or len(digits) > 15 or any(c not in "+0123456789 ()-" for c in phone):
                raise forms.ValidationError("Введите корректный номер телефона.")
        return phone
