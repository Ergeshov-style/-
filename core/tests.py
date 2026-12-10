from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.roles import ROLE_STAFF
from core.testing import PASSWORD, make_room, make_student, make_user
from dormitory import services
from dormitory.models import Block, Dormitory, Room, StudentPlacement
from payments.models import Payment
from students.models import Student


class DashboardTests(TestCase):
    def test_numbers_come_from_database(self):
        user = make_user(ROLE_STAFF)
        self.client.login(username=user.username, password=PASSWORD)
        room = make_room(capacity=3)
        make_room(capacity=2, number="102")
        a, b, c = make_student(1), make_student(2), make_student(3)
        services.check_in(a, room)
        services.check_in(b, room)
        Payment.objects.create(student=c, amount=1000, payment_period="Август", status="overdue")
        ctx = self.client.get(reverse("dashboard")).context
        self.assertEqual(ctx["students_total"], 3)
        self.assertEqual(ctx["dormitories_total"], 1)
        self.assertEqual(ctx["rooms_total"], 2)
        self.assertEqual(ctx["total_places"], 5)
        self.assertEqual(ctx["occupied_places"], 2)
        self.assertEqual(ctx["free_places"], 3)
        self.assertEqual(ctx["debtors_total"], 1)
        self.assertEqual(len(ctx["recent_placements"]), 2)
        self.assertEqual(ctx["dormitories"][0].places, 5)

    def test_dashboard_on_empty_database(self):
        user = make_user(ROLE_STAFF)
        self.client.login(username=user.username, password=PASSWORD)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["occupancy"], 0)


class SeedCommandTests(TestCase):
    def test_seed_creates_expected_data_without_duplicates(self):
        call_command("seed_demo", verbosity=0)
        counts = (Dormitory.objects.count(), Block.objects.count(), Room.objects.count(),
                  Student.objects.count(), Payment.objects.count(), StudentPlacement.objects.count())
        self.assertEqual(counts[0], 2)
        self.assertEqual(counts[2], 20)
        self.assertEqual(counts[3], 30)
        self.assertGreater(counts[4], 0)
        self.assertGreater(counts[5], 0)
        call_command("seed_demo", verbosity=0)
        again = (Dormitory.objects.count(), Block.objects.count(), Room.objects.count(),
                 Student.objects.count(), Payment.objects.count(), StudentPlacement.objects.count())
        self.assertEqual(counts, again)
        for room in Room.objects.with_occupancy():
            self.assertLessEqual(room.occupied, room.capacity)
