from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Payment(models.Model):
    class Status(models.TextChoices):
        PAID = "paid", "Оплачено"
        PENDING = "pending", "Ожидает оплаты"
        OVERDUE = "overdue", "Просрочено"

    student = models.ForeignKey(
        "students.Student", verbose_name="Студент", on_delete=models.CASCADE, related_name="payments"
    )
    amount = models.DecimalField("Сумма, сом", max_digits=10, decimal_places=2, validators=[MinValueValidator(0.01)])
    payment_date = models.DateField("Дата оплаты", default=timezone.localdate)
    payment_period = models.CharField("Период оплаты", max_length=50)
    status = models.CharField("Статус", max_length=10, choices=Status.choices, default=Status.PAID)
    description = models.CharField("Описание", max_length=255, blank=True)

    class Meta:
        verbose_name = "платёж"
        verbose_name_plural = "платежи"
        ordering = ["-payment_date", "-id"]

    def __str__(self):
        return f"{self.student.short_name}: {self.amount} ({self.payment_period})"

    @property
    def is_debt(self):
        return self.status != self.Status.PAID
