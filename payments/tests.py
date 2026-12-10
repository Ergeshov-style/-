from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.roles import ROLE_ACCOUNTANT, ROLE_STAFF
from core.testing import PASSWORD, make_student, make_user
from payments.models import Payment
from payments.services import debtors_queryset


class PaymentTests(TestCase):
    def setUp(self):
        self.student = make_student(1)
        user = make_user(ROLE_ACCOUNTANT)
        self.client.login(username=user.username, password=PASSWORD)

    def _data(self, **extra):
        data = {"student": self.student.pk, "amount": "1500.00", "payment_date": "2026-09-05",
                "payment_period": "Сентябрь 2026", "status": "paid", "description": ""}
        data.update(extra)
        return data

    def test_create_and_edit_payment(self):
        self.client.post(reverse("payment_create"), self._data())
        payment = Payment.objects.get()
        self.assertEqual(payment.amount, Decimal("1500.00"))
        self.client.post(reverse("payment_edit", args=[payment.pk]), self._data(amount="1800", status="pending"))
        payment.refresh_from_db()
        self.assertEqual((payment.amount, payment.status), (Decimal("1800"), "pending"))

    def test_amount_must_be_positive(self):
        response = self.client.post(reverse("payment_create"), self._data(amount="-5"))
        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(response.status_code, 200)

    def test_debtors_are_calculated_from_unpaid_payments(self):
        other = make_student(2)
        Payment.objects.create(student=self.student, amount=1000, payment_period="Август", status="overdue")
        Payment.objects.create(student=self.student, amount=500, payment_period="Сентябрь", status="pending")
        Payment.objects.create(student=self.student, amount=700, payment_period="Июль", status="paid")
        Payment.objects.create(student=other, amount=900, payment_period="Сентябрь", status="paid")
        debtors = list(debtors_queryset())
        self.assertEqual(len(debtors), 1)
        self.assertEqual((debtors[0].debt, debtors[0].debt_count), (1500, 2))
        response = self.client.get(reverse("debtor_list"))
        self.assertContains(response, self.student.last_name)
        self.assertNotContains(response, other.last_name)

    def test_mark_paid_removes_debt(self):
        payment = Payment.objects.create(student=self.student, amount=1000, payment_period="Август", status="overdue")
        self.client.post(reverse("payment_mark_paid", args=[payment.pk]))
        payment.refresh_from_db()
        self.assertEqual(payment.status, "paid")
        self.assertEqual(debtors_queryset().count(), 0)

    def test_search_by_student_and_status_filter(self):
        Payment.objects.create(student=self.student, amount=1000, payment_period="Август", status="overdue")
        Payment.objects.create(student=make_student(2), amount=1000, payment_period="Август", status="paid")
        response = self.client.get(reverse("payment_list"), {"q": self.student.last_name})
        self.assertEqual(len(response.context["page"]), 1)
        response = self.client.get(reverse("payment_list"), {"status": "paid"})
        self.assertEqual(len(response.context["page"]), 1)

    def test_staff_has_no_access_to_payments(self):
        self.client.logout()
        staff = make_user(ROLE_STAFF)
        self.client.login(username=staff.username, password=PASSWORD)
        self.assertEqual(self.client.get(reverse("payment_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("debtor_list")).status_code, 403)
