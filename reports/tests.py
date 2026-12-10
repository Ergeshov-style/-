import json
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.roles import ROLE_ACCOUNTANT, ROLE_STAFF
from core.testing import PASSWORD, make_room, make_student, make_user
from dormitory import services
from payments.models import Payment
from reports.builders import REPORTS


class ReportTests(TestCase):
    def setUp(self):
        student = make_student(1)
        services.check_in(student, make_room(capacity=2))
        Payment.objects.create(student=student, amount=1000, payment_period="Август", status="overdue")
        user = make_user(ROLE_ACCOUNTANT)
        self.client.login(username=user.username, password=PASSWORD)

    def test_every_report_opens_and_exports_csv(self):
        for slug in REPORTS:
            self.assertEqual(self.client.get(reverse("report_detail", args=[slug])).status_code, 200, slug)
            response = self.client.get(reverse("report_csv", args=[slug]))
            self.assertEqual(response.status_code, 200, slug)
            self.assertIn("text/csv", response["Content-Type"])

    def test_csv_content(self):
        response = self.client.get(reverse("report_csv", args=["residents"]))
        text = response.content.decode("utf-8-sig")
        lines = text.strip().splitlines()
        self.assertTrue(lines[0].startswith("Билет;Студент"))
        self.assertIn("Фамилия1", lines[1])

    def test_debtors_report_and_statistics(self):
        text = self.client.get(reverse("report_csv", args=["debtors"])).content.decode("utf-8-sig")
        self.assertIn("1000", text)
        stats = self.client.get(reverse("report_csv", args=["statistics"])).content.decode("utf-8-sig")
        self.assertIn("Свободно мест;1", stats)

    def test_unknown_report_is_404(self):
        self.assertEqual(self.client.get(reverse("report_detail", args=["nope"])).status_code, 404)

    def test_staff_cannot_open_reports(self):
        self.client.logout()
        staff = make_user(ROLE_STAFF)
        self.client.login(username=staff.username, password=PASSWORD)
        self.assertEqual(self.client.get(reverse("report_index")).status_code, 403)
        self.assertEqual(self.client.get(reverse("report_csv", args=["students"])).status_code, 403)


class JsonReportTests(TestCase):
    def setUp(self):
        student = make_student(1)
        services.check_in(student, make_room(capacity=2))
        Payment.objects.create(student=student, amount=1000, payment_period="Август", status="overdue")
        user = make_user(ROLE_ACCOUNTANT)
        self.client.login(username=user.username, password=PASSWORD)

    def test_json_export_structure_and_cyrillic(self):
        response = self.client.get(reverse("report_json", args=["residents"]))
        self.assertEqual(response.status_code, 200)
        self.assertIn("application/json", response["Content-Type"])
        data = json.loads(response.content.decode("utf-8"))
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["rows"][0]["Студент"], "Фамилия1 Имя1")
        self.assertIn("Фамилия1", response.content.decode("utf-8"))  # кириллица не экранируется

    def test_all_reports_export_to_json(self):
        for slug in REPORTS:
            self.assertEqual(self.client.get(reverse("report_json", args=[slug])).status_code, 200, slug)

    def test_staff_cannot_download_json(self):
        self.client.logout()
        staff = make_user(ROLE_STAFF)
        self.client.login(username=staff.username, password=PASSWORD)
        self.assertEqual(self.client.get(reverse("report_json", args=["students"])).status_code, 403)

    def test_command_saves_files(self):
        with tempfile.TemporaryDirectory() as folder:
            call_command("export_reports_json", dir=folder, verbosity=0)
            files = sorted(p.name for p in Path(folder).glob("*.json"))
            self.assertEqual(files, sorted(f"{slug}.json" for slug in REPORTS))
            data = json.loads((Path(folder) / "debtors.json").read_text(encoding="utf-8"))
            self.assertEqual(data["rows"][0]["Сумма долга, сом"], 1000)
