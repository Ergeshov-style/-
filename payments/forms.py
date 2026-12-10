from django import forms

from core.forms import DateInput, StyledFormMixin
from students.models import Student

from .models import Payment


class StudentChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.full_name} ({obj.student_id})"


class PaymentForm(StyledFormMixin, forms.ModelForm):
    student = StudentChoiceField(label="Студент", queryset=Student.objects.all())

    class Meta:
        model = Payment
        fields = ["student", "amount", "payment_date", "payment_period", "status", "description"]
        widgets = {"payment_date": DateInput()}
        help_texts = {"payment_period": "Например: Сентябрь 2026"}

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount <= 0:
            raise forms.ValidationError("Сумма должна быть больше нуля.")
        return amount
