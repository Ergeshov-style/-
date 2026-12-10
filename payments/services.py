from django.db.models import Count, Q, Sum

from students.models import Student

from .models import Payment

UNPAID_STATUSES = [Payment.Status.PENDING, Payment.Status.OVERDUE]


def debtors_queryset():
    """Студенты с неоплаченными платежами; к каждому добавлены сумма (debt) и число (debt_count)."""
    unpaid = Q(payments__status__in=UNPAID_STATUSES)
    return (
        Student.objects.annotate(
            debt=Sum("payments__amount", filter=unpaid),
            debt_count=Count("payments", filter=unpaid),
        )
        .filter(debt__gt=0)
        .order_by("-debt", "last_name")
    )
