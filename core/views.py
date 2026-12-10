from datetime import date

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.shortcuts import render
from django.utils import timezone

from accounts.roles import login_with_role_required
from dormitory.models import Dormitory, Room, StudentPlacement
from payments.models import Payment
from payments.services import debtors_queryset
from students.models import Student

MONTHS_SHORT = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]


def _last_months(count=6):
    today = timezone.localdate()
    year, month = today.year, today.month
    result = []
    for _ in range(count):
        result.append(date(year, month, 1))
        month -= 1
        if month == 0:
            month, year = 12, year - 1
    return list(reversed(result))


def _income_chart():
    months = _last_months()
    sums = {
        row["month"]: row["total"]
        for row in Payment.objects.filter(status=Payment.Status.PAID, payment_date__gte=months[0])
        .annotate(month=TruncMonth("payment_date"))
        .values("month")
        .annotate(total=Sum("amount"))
    }
    totals = [sums.get(m, 0) or 0 for m in months]
    top = max(totals) if totals and max(totals) > 0 else 1
    return [
        {"label": f"{MONTHS_SHORT[m.month - 1]} {str(m.year)[2:]}", "total": total, "percent": round(total / top * 100)}
        for m, total in zip(months, totals)
    ]


@login_with_role_required
def dashboard(request):
    total_places = Room.objects.aggregate(total=Sum("capacity"))["total"] or 0
    occupied_places = StudentPlacement.objects.filter(is_active=True).count()
    free_places = max(total_places - occupied_places, 0)
    occupancy = round(occupied_places / total_places * 100) if total_places else 0

    places_by_dorm = {
        row["block__dormitory"]: row
        for row in Room.objects.values("block__dormitory").annotate(places=Sum("capacity"), rooms=Count("id"))
    }
    occupied_by_dorm = {
        row["room__block__dormitory"]: row["count"]
        for row in StudentPlacement.objects.filter(is_active=True)
        .values("room__block__dormitory")
        .annotate(count=Count("id"))
    }
    dormitories = list(Dormitory.objects.all())
    for dorm in dormitories:
        dorm.places = places_by_dorm.get(dorm.pk, {}).get("places") or 0
        dorm.rooms_total = places_by_dorm.get(dorm.pk, {}).get("rooms") or 0
        dorm.occupied = occupied_by_dorm.get(dorm.pk, 0)
        dorm.free = dorm.places - dorm.occupied
        dorm.percent = round(dorm.occupied / dorm.places * 100) if dorm.places else 0

    debtors = debtors_queryset()
    context = {
        "students_total": Student.objects.count(),
        "dormitories_total": Dormitory.objects.count(),
        "rooms_total": Room.objects.count(),
        "total_places": total_places,
        "occupied_places": occupied_places,
        "free_places": free_places,
        "occupancy": occupancy,
        "debtors_total": debtors.count(),
        "debt_sum": sum(d.debt for d in debtors),
        "top_debtors": debtors.order_by("-debt")[:5],
        "dormitories": dormitories,
        "recent_placements": StudentPlacement.objects.select_related(
            "student", "room__block__dormitory"
        ).order_by("-created_at", "-id")[:8],
        "income_chart": _income_chart(),
        "today": timezone.localdate(),
    }
    return render(request, "dashboard.html", context)


def permission_denied(request, exception=None):
    return render(request, "403.html", status=403)


def page_not_found(request, exception=None):
    return render(request, "404.html", status=404)


def csrf_failure(request, reason=""):
    return render(request, "403.html", {"csrf": True}, status=403)
