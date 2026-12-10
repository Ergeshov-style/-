"""Построители отчётов. Каждый возвращает (заголовки, строки)."""
import json
from decimal import Decimal

from django.utils import timezone

from django.db.models import Count, Sum

from dormitory.models import Dormitory, Room, StudentPlacement
from payments.models import Payment
from payments.services import debtors_queryset
from students.models import Student


def _date(value):
    return value.strftime("%d.%m.%Y") if value else ""


def students_report():
    headers = ["Билет", "Фамилия", "Имя", "Отчество", "Дата рождения", "Пол", "Телефон", "Email", "Факультет", "Курс", "Группа"]
    rows = [
        [s.student_id, s.last_name, s.first_name, s.middle_name, _date(s.birth_date), s.get_gender_display(),
         s.phone, s.email, s.faculty, s.course, s.group]
        for s in Student.objects.all()
    ]
    return headers, rows


def residents_report():
    headers = ["Билет", "Студент", "Факультет", "Курс", "Группа", "Общежитие", "Блок", "Этаж", "Комната", "Место", "Дата заселения"]
    placements = (
        StudentPlacement.objects.filter(is_active=True)
        .select_related("student", "room__block__dormitory")
        .order_by("room__block__dormitory__name", "room__block__name", "room__room_number", "bed_number")
    )
    rows = [
        [p.student.student_id, p.student.full_name, p.student.faculty, p.student.course, p.student.group,
         p.room.block.dormitory.name, p.room.block.name, p.room.block.floor, p.room.room_number,
         p.bed_number, _date(p.check_in_date)]
        for p in placements
    ]
    return headers, rows


def _rooms_rows(rooms):
    return [
        [r.block.dormitory.name, r.block.name, r.block.floor, r.room_number, r.capacity, r.occupied, r.free]
        for r in rooms
    ]


ROOM_HEADERS = ["Общежитие", "Блок", "Этаж", "Комната", "Вместимость", "Занято", "Свободно"]


def free_rooms_report():
    return ROOM_HEADERS, _rooms_rows(Room.objects.with_free_places().select_related("block__dormitory"))


def occupied_rooms_report():
    rooms = Room.objects.with_occupancy().filter(occupied_total__gt=0).select_related("block__dormitory")
    return ROOM_HEADERS, _rooms_rows(rooms)


def debtors_report():
    headers = ["Билет", "Студент", "Группа", "Неоплаченных платежей", "Сумма долга, сом"]
    rows = [[s.student_id, s.full_name, s.group, s.debt_count, s.debt] for s in debtors_queryset()]
    return headers, rows


def history_report():
    headers = ["Билет", "Студент", "Общежитие", "Блок", "Комната", "Место", "Заселён", "Выселен", "Статус", "Примечание"]
    placements = StudentPlacement.objects.select_related("student", "room__block__dormitory").order_by("-check_in_date", "-id")
    rows = [
        [p.student.student_id, p.student.full_name, p.room.block.dormitory.name, p.room.block.name,
         p.room.room_number, p.bed_number, _date(p.check_in_date), _date(p.check_out_date),
         "Проживает" if p.is_active else "Выселен", p.note]
        for p in placements
    ]
    return headers, rows


def statistics_report():
    total_places = Room.objects.aggregate(total=Sum("capacity"))["total"] or 0
    occupied = StudentPlacement.objects.filter(is_active=True).count()
    debtors = debtors_queryset()
    paid_total = Payment.objects.filter(status=Payment.Status.PAID).aggregate(total=Sum("amount"))["total"] or 0
    rows = [
        ["Студентов в базе", Student.objects.count()],
        ["Проживает студентов", occupied],
        ["Не проживает студентов", Student.objects.count() - occupied],
        ["Общежитий", Dormitory.objects.count()],
        ["Комнат", Room.objects.count()],
        ["Всего мест", total_places],
        ["Занято мест", occupied],
        ["Свободно мест", max(total_places - occupied, 0)],
        ["Заполненность, %", round(occupied / total_places * 100) if total_places else 0],
        ["Должников", debtors.count()],
        ["Общая сумма долга, сом", sum(d.debt for d in debtors)],
        ["Получено оплат, сом", paid_total],
    ]
    for row in Dormitory.objects.annotate(rooms_count=Count("blocks__rooms")).values_list("name", "rooms_count"):
        rows.append([f"Комнат в «{row[0]}»", row[1]])
    return ["Показатель", "Значение"], rows


REPORTS = {
    "students": ("Список всех студентов", "Все зарегистрированные студенты с контактами и учебными данными.", students_report),
    "residents": ("Проживающие студенты", "Кто и где живёт сейчас: общежитие, блок, комната и место.", residents_report),
    "free-rooms": ("Свободные комнаты", "Комнаты, в которых остались свободные места.", free_rooms_report),
    "occupied-rooms": ("Занятые комнаты", "Комнаты, где есть проживающие, с числом занятых и свободных мест.", occupied_rooms_report),
    "debtors": ("Список должников", "Студенты с неоплаченными или просроченными платежами.", debtors_report),
    "history": ("История заселения", "Все заселения и выселения с датами.", history_report),
    "statistics": ("Общая статистика общежития", "Ключевые показатели: места, заполненность, долги.", statistics_report),
}


def build_json_payload(slug):
    """Отчёт в виде словаря, готового к сохранению в JSON."""
    title, description, builder = REPORTS[slug]
    headers, rows = builder()
    return {
        "report": title,
        "slug": slug,
        "description": description,
        "generated_at": timezone.localtime().isoformat(timespec="seconds"),
        "columns": headers,
        "count": len(rows),
        "rows": [dict(zip(headers, row)) for row in rows],
    }


def dump_json(payload):
    """Сериализация без экранирования кириллицы; суммы (Decimal) записываются числами."""

    def default(value):
        if isinstance(value, Decimal):
            return int(value) if value == value.to_integral_value() else float(value)
        return str(value)

    return json.dumps(payload, ensure_ascii=False, indent=2, default=default)
