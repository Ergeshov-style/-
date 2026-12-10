from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Student(models.Model):
    class Gender(models.TextChoices):
        MALE = "M", "Мужской"
        FEMALE = "F", "Женский"

    COURSE_CHOICES = [(i, f"{i} курс") for i in range(1, 7)]

    student_id = models.CharField("Номер студенческого билета", max_length=30, unique=True)
    first_name = models.CharField("Имя", max_length=100)
    last_name = models.CharField("Фамилия", max_length=100)
    middle_name = models.CharField("Отчество", max_length=100, blank=True)
    birth_date = models.DateField("Дата рождения")
    gender = models.CharField("Пол", max_length=1, choices=Gender.choices)
    phone = models.CharField("Телефон", max_length=30, blank=True)
    email = models.EmailField("Электронная почта", blank=True)
    faculty = models.CharField("Факультет", max_length=150)
    course = models.PositiveSmallIntegerField("Курс", choices=COURSE_CHOICES)
    group = models.CharField("Группа", max_length=30)
    address = models.CharField("Адрес проживания", max_length=255, blank=True)
    created_at = models.DateTimeField("Дата регистрации", auto_now_add=True)

    class Meta:
        verbose_name = "студент"
        verbose_name_plural = "студенты"
        ordering = ["last_name", "first_name", "middle_name"]

    def __str__(self):
        return f"{self.full_name} ({self.student_id})"

    def clean(self):
        if self.birth_date and self.birth_date > timezone.localdate():
            raise ValidationError({"birth_date": "Дата рождения не может быть в будущем."})

    @property
    def full_name(self):
        return " ".join(part for part in (self.last_name, self.first_name, self.middle_name) if part)

    @property
    def short_name(self):
        return f"{self.last_name} {self.first_name}"

    @property
    def current_placement(self):
        """Текущее заселение студента (или None). Использует prefetch, если он есть."""
        if hasattr(self, "active_placements"):
            return self.active_placements[0] if self.active_placements else None
        return self.placements.filter(is_active=True).select_related("room__block__dormitory").first()

    def get_absolute_url(self):
        return reverse("student_detail", args=[self.pk])
