from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Count, F, Q
from django.urls import reverse
from django.utils import timezone


class Dormitory(models.Model):
    name = models.CharField("Название", max_length=150, unique=True)
    address = models.CharField("Адрес", max_length=255)
    total_floors = models.PositiveSmallIntegerField("Количество этажей", validators=[MinValueValidator(1)])
    description = models.TextField("Описание", blank=True)

    class Meta:
        verbose_name = "общежитие"
        verbose_name_plural = "общежития"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Block(models.Model):
    dormitory = models.ForeignKey(Dormitory, verbose_name="Общежитие", on_delete=models.CASCADE, related_name="blocks")
    name = models.CharField("Название блока или корпуса", max_length=100)
    floor = models.PositiveSmallIntegerField("Этаж", validators=[MinValueValidator(1)])

    class Meta:
        verbose_name = "блок"
        verbose_name_plural = "блоки"
        ordering = ["dormitory__name", "name", "floor"]
        constraints = [
            models.UniqueConstraint(
                fields=["dormitory", "name", "floor"],
                name="unique_block_per_floor",
                violation_error_message="Такой блок на этом этаже уже существует.",
            ),
        ]

    def __str__(self):
        return f"{self.dormitory.name}, {self.name}, {self.floor} этаж"


class RoomQuerySet(models.QuerySet):
    def with_occupancy(self):
        """Добавляет к комнатам число занятых мест (occupied_total) одним запросом."""
        return self.annotate(occupied_total=Count("placements", filter=Q(placements__is_active=True)))

    def with_free_places(self):
        return self.with_occupancy().filter(occupied_total__lt=F("capacity"))


class Room(models.Model):
    room_number = models.CharField("Номер комнаты", max_length=20)
    block = models.ForeignKey(Block, verbose_name="Блок", on_delete=models.CASCADE, related_name="rooms")
    capacity = models.PositiveSmallIntegerField("Вместимость (мест)", validators=[MinValueValidator(1)])
    description = models.TextField("Описание", blank=True)

    objects = RoomQuerySet.as_manager()

    class Meta:
        verbose_name = "комната"
        verbose_name_plural = "комнаты"
        ordering = ["block__dormitory__name", "block__name", "block__floor", "room_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["block", "room_number"],
                name="unique_room_number_in_block",
                violation_error_message="Комната с таким номером в этом блоке уже существует.",
            ),
        ]

    def __str__(self):
        return f"Комната {self.room_number} ({self.block})"

    @property
    def label(self):
        return f"{self.block.dormitory.name}, {self.block.name}, комн. {self.room_number}"

    @property
    def occupied(self):
        """Занятые места: берётся из аннотации, если она есть, иначе считается запросом."""
        if hasattr(self, "occupied_total"):
            return self.occupied_total
        return self.placements.filter(is_active=True).count()

    @property
    def free(self):
        return max(self.capacity - self.occupied, 0)

    @property
    def is_full(self):
        return self.occupied >= self.capacity

    def get_absolute_url(self):
        return reverse("room_detail", args=[self.pk])


class StudentPlacement(models.Model):
    """Запись о заселении студента. Хранит историю заселений и выселений."""

    student = models.ForeignKey(
        "students.Student", verbose_name="Студент", on_delete=models.CASCADE, related_name="placements"
    )
    room = models.ForeignKey(Room, verbose_name="Комната", on_delete=models.PROTECT, related_name="placements")
    bed_number = models.PositiveSmallIntegerField("Место", validators=[MinValueValidator(1)])
    check_in_date = models.DateField("Дата заселения", default=timezone.localdate)
    check_out_date = models.DateField("Дата выселения", null=True, blank=True)
    is_active = models.BooleanField("Проживает сейчас", default=True)
    note = models.CharField("Примечание", max_length=255, blank=True)
    created_at = models.DateTimeField("Создано", auto_now_add=True)

    class Meta:
        verbose_name = "заселение"
        verbose_name_plural = "заселения"
        ordering = ["-check_in_date", "-id"]
        constraints = [
            # Один студент не может занимать две комнаты одновременно
            models.UniqueConstraint(
                fields=["student"], condition=Q(is_active=True), name="unique_active_placement_per_student"
            ),
            # Одно место в комнате не может быть занято двумя студентами
            models.UniqueConstraint(
                fields=["room", "bed_number"], condition=Q(is_active=True), name="unique_active_bed_in_room"
            ),
        ]

    def __str__(self):
        return f"{self.student.short_name} → {self.room.label}, место {self.bed_number}"
