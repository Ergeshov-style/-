"""Бизнес-логика заселения. Все операции выполняются внутри транзакций."""
from django.db import IntegrityError, transaction
from django.utils import timezone

from students.models import Student

from .models import Room, StudentPlacement


class PlacementError(Exception):
    """Ошибка заселения; текст предназначен для показа пользователю."""


class RoomFullError(PlacementError):
    pass


class NoFreePlacesError(PlacementError):
    pass


@transaction.atomic
def check_in(student, room, bed_number=None, note=""):
    """Заселяет студента в комнату. Проверяет вместимость и занятость места."""
    # Блокировка строк защищает от одновременного заселения (на СУБД с поддержкой блокировок)
    room = Room.objects.select_for_update().select_related("block__dormitory").get(pk=room.pk)
    student = Student.objects.select_for_update().get(pk=student.pk)

    if StudentPlacement.objects.filter(student=student, is_active=True).exists():
        raise PlacementError(f"Студент «{student.short_name}» уже проживает в общежитии. Сначала выселите или переселите его.")

    taken = set(StudentPlacement.objects.filter(room=room, is_active=True).values_list("bed_number", flat=True))
    if len(taken) >= room.capacity:
        raise RoomFullError(f"В комнате {room.room_number} нет свободных мест.")

    if bed_number:
        if bed_number > room.capacity:
            raise PlacementError(f"В комнате только {room.capacity} мест(а). Выберите место от 1 до {room.capacity}.")
        if bed_number in taken:
            raise PlacementError(f"Место {bed_number} в комнате {room.room_number} уже занято.")
    else:
        bed_number = next(n for n in range(1, room.capacity + 1) if n not in taken)

    try:
        with transaction.atomic():
            return StudentPlacement.objects.create(student=student, room=room, bed_number=bed_number, note=note)
    except IntegrityError:
        raise PlacementError("Не удалось заселить: место только что заняли. Повторите попытку.")


def find_candidate_rooms(student):
    """Комнаты со свободными местами. Сначала — подходящие по полу, затем самые заполненные."""
    rooms = list(
        Room.objects.with_free_places().select_related("block__dormitory").prefetch_related("placements__student")
    )

    def sort_key(room):
        genders = {p.student.gender for p in room.placements.all() if p.is_active}
        compatible = not genders or genders == {student.gender}
        return (0 if compatible else 1, room.free, room.block.dormitory.name, room.block.name, room.block.floor, room.room_number)

    return sorted(rooms, key=sort_key)


def auto_check_in(student, note=""):
    """Автоматически подбирает свободную комнату и заселяет студента."""
    if StudentPlacement.objects.filter(student=student, is_active=True).exists():
        raise PlacementError(f"Студент «{student.short_name}» уже проживает в общежитии.")
    for room in find_candidate_rooms(student):
        try:
            return check_in(student, room, note=note)
        except RoomFullError:
            continue  # комнату успели занять — пробуем следующую
    raise NoFreePlacesError("Свободных мест нет: заселить студента автоматически невозможно.")


@transaction.atomic
def check_out(placement, note=""):
    """Выселяет студента: закрывает запись заселения, сохраняя историю."""
    placement = StudentPlacement.objects.select_for_update().get(pk=placement.pk)
    if not placement.is_active:
        raise PlacementError("Студент уже выселен.")
    placement.is_active = False
    placement.check_out_date = timezone.localdate()
    if note:
        placement.note = note
    placement.save(update_fields=["is_active", "check_out_date", "note"])
    return placement


@transaction.atomic
def move(placement, new_room, bed_number=None, note=""):
    """Переселяет студента в другую комнату (старая запись закрывается, создаётся новая)."""
    placement = StudentPlacement.objects.select_for_update().select_related("student").get(pk=placement.pk)
    if not placement.is_active:
        raise PlacementError("Нельзя переселить студента, который уже выселен.")
    if placement.room_id == new_room.pk:
        raise PlacementError("Студент уже проживает в этой комнате. Выберите другую комнату.")
    student = placement.student
    check_out(placement, note="Переселён")
    return check_in(student, new_room, bed_number=bed_number, note=note or "Переселение")
