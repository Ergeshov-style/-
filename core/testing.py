"""Вспомогательные функции для тестов."""
from datetime import date

from django.contrib.auth.models import Group, User

from dormitory.models import Block, Dormitory, Room
from students.models import Student

PASSWORD = "Test-pass-12345"


def make_user(role=None, username=None, superuser=False):
    username = username or f"user_{role or 'none'}_{User.objects.count()}"
    if superuser:
        return User.objects.create_superuser(username, password=PASSWORD)
    user = User.objects.create_user(username, password=PASSWORD)
    if role:
        group, _ = Group.objects.get_or_create(name=role)
        user.groups.add(group)
    return user


def make_room(capacity=2, number="101", dormitory_name="Тестовое общежитие"):
    dormitory, _ = Dormitory.objects.get_or_create(
        name=dormitory_name, defaults={"address": "г. Бишкек, ул. Тестовая, 1", "total_floors": 5}
    )
    block, _ = Block.objects.get_or_create(dormitory=dormitory, name="Блок А", floor=1)
    return Room.objects.create(block=block, room_number=number, capacity=capacity)


def make_student(index=1, gender="M", **extra):
    data = {
        "student_id": f"T-{index:04d}",
        "first_name": f"Имя{index}",
        "last_name": f"Фамилия{index}",
        "birth_date": date(2005, 5, 17),
        "gender": gender,
        "faculty": "Информационные технологии",
        "course": 2,
        "group": "ИТ-21",
    }
    data.update(extra)
    return Student.objects.create(**data)
