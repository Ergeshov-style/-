from django.contrib import messages
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.roles import MANAGE_PAYMENTS, role_required
from core.utils import confirm_delete, paginate, search_q
from dormitory.models import StudentPlacement
from students.models import Student

from .forms import PaymentForm
from .models import Payment
from .services import debtors_queryset


@role_required(MANAGE_PAYMENTS)
def payment_list(request):
    payments = Payment.objects.select_related("student")
    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    period = request.GET.get("period", "").strip()
    student_id = request.GET.get("student", "")

    if q:
        payments = payments.filter(search_q(q, "student__last_name", "student__first_name", "student__student_id"))
    if status in Payment.Status.values:
        payments = payments.filter(status=status)
    if period:
        payments = payments.filter(search_q(period, "payment_period"))
    selected_student = None
    if student_id.isdigit():
        payments = payments.filter(student_id=int(student_id))
        selected_student = Student.objects.filter(pk=int(student_id)).first()

    totals = payments.aggregate(total=Sum("amount"))
    page, query_string = paginate(request, payments)
    return render(
        request, "payments/list.html",
        {
            "page": page, "query_string": query_string, "q": q, "status": status, "period": period,
            "selected_student": selected_student, "student_id": student_id,
            "statuses": Payment.Status.choices, "total": totals["total"] or 0,
        },
    )


@role_required(MANAGE_PAYMENTS)
def payment_create(request):
    initial = {"student": request.GET["student"]} if request.GET.get("student", "").isdigit() else None
    form = PaymentForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        payment = form.save()
        messages.success(request, f"Платёж студента «{payment.student.short_name}» добавлен.")
        return redirect("payment_list")
    return render(request, "payments/create.html", {"form": form, "title": "Новый платёж"})


@role_required(MANAGE_PAYMENTS)
def payment_edit(request, pk):
    payment = get_object_or_404(Payment, pk=pk)
    form = PaymentForm(request.POST or None, instance=payment)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Платёж сохранён.")
        return redirect("payment_list")
    return render(request, "payments/create.html", {"form": form, "title": "Изменить платёж", "payment": payment})


@role_required(MANAGE_PAYMENTS)
def payment_delete(request, pk):
    payment = get_object_or_404(Payment, pk=pk)
    return confirm_delete(
        request, payment,
        title="Удалить платёж?",
        text=f"{payment.student.short_name}, {payment.payment_period}, {payment.amount} сом.",
        back_url="payment_list", success_url="payment_list", success_message="Платёж удалён.",
    )


@role_required(MANAGE_PAYMENTS)
@require_POST
def payment_mark_paid(request, pk):
    payment = get_object_or_404(Payment, pk=pk)
    payment.status = Payment.Status.PAID
    payment.payment_date = timezone.localdate()
    payment.save(update_fields=["status", "payment_date"])
    messages.success(request, f"Платёж за «{payment.payment_period}» отмечен как оплаченный.")
    next_url = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = "payment_list"
    return redirect(next_url)


@role_required(MANAGE_PAYMENTS)
def debtor_list(request):
    debtors = debtors_queryset()
    q = request.GET.get("q", "").strip()
    if q:
        debtors = debtors.filter(search_q(q, "last_name", "first_name", "student_id"))
    total_debt = sum(d.debt for d in debtors)
    page, query_string = paginate(request, debtors)
    rooms = {
        p.student_id: p.room
        for p in StudentPlacement.objects.filter(is_active=True, student__in=[s.pk for s in page])
        .select_related("room__block__dormitory")
    }
    for student in page:
        student.room = rooms.get(student.pk)
    return render(
        request, "payments/debtors.html",
        {"page": page, "query_string": query_string, "q": q, "total_debt": total_debt},
    )
