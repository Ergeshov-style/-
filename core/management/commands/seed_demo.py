"""Заполнение базы демонстрационными данными (повторный запуск дублей не создаёт)."""
import random
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.roles import ROLE_ACCOUNTANT, ROLE_STAFF
from dormitory.models import Block, Dormitory, Room
from dormitory.services import PlacementError, check_in
from payments.models import Payment
from students.models import Student

DORMITORIES = [
    {
        "name": "Общежитие №1 «Алатоо»",
        "address": "г. Бишкек, ул. Студенческая, 12",
        "total_floors": 5,
        "description": "Основное общежитие для студентов первых и вторых курсов.",
        "blocks": [("Блок А", 1), ("Блок А", 2), ("Блок Б", 1), ("Блок Б", 2)],
    },
    {
        "name": "Общежитие №2 «Ак-Мөөр»",
        "address": "г. Бишкек, пр. Мира, 47",
        "total_floors": 4,
        "description": "Общежитие для старшекурсников и магистрантов.",
        "blocks": [("Корпус 1", 1), ("Корпус 1", 2), ("Корпус 2", 1)],
    },
]

# (общежитие, блок, этаж, номер комнаты, вместимость)
ROOMS = [
    (0, "Блок А", 1, "101", 3), (0, "Блок А", 1, "102", 3), (0, "Блок А", 1, "103", 2),
    (0, "Блок А", 2, "201", 3), (0, "Блок А", 2, "202", 4),
    (0, "Блок Б", 1, "111", 2), (0, "Блок Б", 1, "112", 3),
    (0, "Блок Б", 2, "211", 4), (0, "Блок Б", 2, "212", 2), (0, "Блок Б", 2, "213", 3),
    (1, "Корпус 1", 1, "101", 2), (1, "Корпус 1", 1, "102", 2), (1, "Корпус 1", 1, "103", 3),
    (1, "Корпус 1", 2, "201", 4), (1, "Корпус 1", 2, "202", 3), (1, "Корпус 1", 2, "203", 2),
    (1, "Корпус 2", 1, "301", 3), (1, "Корпус 2", 1, "302", 2), (1, "Корпус 2", 1, "303", 4),
    (1, "Корпус 2", 1, "304", 3),
]

FACULTIES = [
    ("Информационные технологии", "ИТ"),
    ("Экономика и управление", "ЭУ"),
    ("Юриспруденция", "ЮР"),
    ("Медицинский", "МЕД"),
    ("Педагогический", "ПЕД"),
]

STUDENTS = [
    ("Айбек", "Токтогулов", "Маратович", "M"), ("Айгерим", "Сыдыкова", "Нурлановна", "F"),
    ("Данияр", "Осмонов", "Бакытович", "M"), ("Элина", "Жумабаева", "Асановна", "F"),
    ("Нурбек", "Касымов", "Эркинович", "M"), ("Мээрим", "Абдыкадырова", "Талантовна", "F"),
    ("Артём", "Иванов", "Сергеевич", "M"), ("Екатерина", "Петрова", "Александровна", "F"),
    ("Эмир", "Бекмуратов", "Русланович", "M"), ("Алия", "Турдубаева", "Кубатовна", "F"),
    ("Тимур", "Алиев", "Ильясович", "M"), ("Асель", "Мамытова", "Бекболотовна", "F"),
    ("Максим", "Смирнов", "Андреевич", "M"), ("Анастасия", "Кузнецова", "Дмитриевна", "F"),
    ("Бекзат", "Исаков", "Нурбекович", "M"), ("Жанара", "Ормонова", "Мирбековна", "F"),
    ("Улан", "Абдрахманов", "Каныбекович", "M"), ("Диана", "Сатыбалдиева", "Эрмековна", "F"),
    ("Сергей", "Волков", "Павлович", "M"), ("Мария", "Соколова", "Игоревна", "F"),
    ("Эрлан", "Курманов", "Талантович", "M"), ("Айдана", "Нурмаматова", "Жаныбековна", "F"),
    ("Кубанычбек", "Дуйшеев", "Мелисович", "M"), ("Салтанат", "Усенова", "Рахатовна", "F"),
    ("Роман", "Лебедев", "Олегович", "M"), ("Ольга", "Морозова", "Викторовна", "F"),
    ("Азамат", "Джумабеков", "Аманович", "M"), ("Бермет", "Токтосунова", "Чынгызовна", "F"),
    ("Илья", "Новиков", "Романович", "M"), ("Назира", "Эсенбекова", "Азаматовна", "F"),
]

CITIES = ["г. Ош", "г. Джалал-Абад", "г. Каракол", "г. Нарын", "г. Талас", "г. Баткен", "г. Токмок", "г. Кант"]
DEMO_PASSWORD = "Demo12345!"


class Command(BaseCommand):
    help = "Добавляет демонстрационные данные: общежития, комнаты, студентов, платежи и заселения."

    @transaction.atomic
    def handle(self, *args, **options):
        rng = random.Random(2026)
        dormitories = self._create_dormitories()
        rooms = self._create_rooms(dormitories)
        students = self._create_students(rng)
        placed = self._create_placements(rng, students, rooms)
        payments = self._create_payments(rng, students)
        users = self._create_users()

        self.stdout.write(self.style.SUCCESS("Демонстрационные данные готовы."))
        self.stdout.write(
            f"Общежитий: {Dormitory.objects.count()}, блоков: {Block.objects.count()}, "
            f"комнат: {Room.objects.count()}, студентов: {Student.objects.count()}."
        )
        self.stdout.write(f"Новых заселений: {placed}, новых платежей: {payments}.")
        if users:
            self.stdout.write(
                f"Созданы демо-пользователи (пароль {DEMO_PASSWORD}): staff_demo (сотрудник), buh_demo (бухгалтер)."
            )

    def _create_dormitories(self):
        result = []
        for data in DORMITORIES:
            dorm, _ = Dormitory.objects.get_or_create(
                name=data["name"],
                defaults={
                    "address": data["address"],
                    "total_floors": data["total_floors"],
                    "description": data["description"],
                },
            )
            for block_name, floor in data["blocks"]:
                Block.objects.get_or_create(dormitory=dorm, name=block_name, floor=floor)
            result.append(dorm)
        return result

    def _create_rooms(self, dormitories):
        rooms = []
        for dorm_index, block_name, floor, number, capacity in ROOMS:
            block = Block.objects.get(dormitory=dormitories[dorm_index], name=block_name, floor=floor)
            room, _ = Room.objects.get_or_create(
                block=block,
                room_number=number,
                defaults={"capacity": capacity, "description": "Мебель, шкафы, письменные столы."},
            )
            rooms.append(room)
        return rooms

    def _create_students(self, rng):
        students = []
        for index, (first, last, middle, gender) in enumerate(STUDENTS, start=1):
            faculty, code = FACULTIES[index % len(FACULTIES)]
            course = index % 4 + 1
            if gender == "F" and last.endswith(("ов", "ев", "ин")):
                last += "а"
            student, _ = Student.objects.get_or_create(
                student_id=f"ST-2026-{index:03d}",
                defaults={
                    "first_name": first,
                    "last_name": last,
                    "middle_name": middle,
                    "birth_date": date(2008 - course, rng.randint(1, 12), rng.randint(1, 28)),
                    "gender": gender,
                    "phone": f"+996 700 {rng.randint(100, 999)} {rng.randint(100, 999)}",
                    "email": f"student{index:03d}@example.com",
                    "faculty": faculty,
                    "course": course,
                    "group": f"{code}-{course}{rng.randint(1, 3)}",
                    "address": f"{rng.choice(CITIES)}, ул. Центральная, {rng.randint(1, 80)}",
                },
            )
            students.append(student)
        return students

    def _create_placements(self, rng, students, rooms):
        """Заселяет студентов в комнаты с учётом пола (мужские и женские комнаты раздельно)."""
        placed = 0
        male_rooms = rooms[0::2]
        female_rooms = rooms[1::2]
        counters = {"M": 0, "F": 0}
        for student in students[:24]:
            if student.placements.exists():
                continue
            pool = male_rooms if student.gender == "M" else female_rooms
            start = counters[student.gender] % len(pool)
            counters[student.gender] += 1
            for room in pool[start:] + pool[:start]:
                try:
                    placement = check_in(student, room, note="Демонстрационное заселение")
                except PlacementError:
                    continue
                placement.check_in_date = timezone.localdate() - timedelta(days=rng.randint(5, 120))
                placement.save(update_fields=["check_in_date"])
                placed += 1
                break
        return placed

    def _create_payments(self, rng, students):
        today = timezone.localdate()
        created = 0
        periods = []
        for back in (2, 1, 0):
            month = today.month - back
            year = today.year
            if month <= 0:
                month += 12
                year -= 1
            periods.append((date(year, month, 1), f"{self._month_name(month)} {year}"))

        for index, student in enumerate(students[:24]):
            for position, (start, label) in enumerate(periods):
                if position == 2:
                    status = Payment.Status.PAID if index % 4 else Payment.Status.PENDING
                elif position == 1:
                    status = Payment.Status.PAID if index % 6 else Payment.Status.OVERDUE
                else:
                    status = Payment.Status.PAID
                _, was_created = Payment.objects.get_or_create(
                    student=student,
                    payment_period=label,
                    defaults={
                        "amount": Decimal("1500.00") if student.course < 3 else Decimal("1800.00"),
                        "payment_date": start + timedelta(days=rng.randint(1, 20)),
                        "status": status,
                        "description": "Оплата проживания в общежитии",
                    },
                )
                created += int(was_created)
        return created

    @staticmethod
    def _month_name(month):
        return [
            "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
            "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
        ][month - 1]

    def _create_users(self):
        created_any = False
        for username, role, first_name in (
            ("staff_demo", ROLE_STAFF, "Сотрудник"),
            ("buh_demo", ROLE_ACCOUNTANT, "Бухгалтер"),
        ):
            user, created = User.objects.get_or_create(
                username=username, defaults={"first_name": first_name, "last_name": "Демо"}
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
                created_any = True
            user.groups.set(Group.objects.filter(name=role))
        return created_any
