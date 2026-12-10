from django.test import TestCase
from django.urls import reverse

from accounts.roles import ROLE_ACCOUNTANT, ROLE_STAFF
from core.testing import PASSWORD, make_room, make_student, make_user
from dormitory import services
from students.models import Student

VALID = {
    "student_id": "st-2026-900", "last_name": "Иванов", "first_name": "Иван", "middle_name": "Иванович",
    "birth_date": "2005-03-10", "gender": "M", "phone": "+996 700 123 456", "email": "ivan@example.com",
    "faculty": "Экономика", "course": 2, "group": "ЭК-21", "address": "г. Ош",
}


class StudentViewsTests(TestCase):
    def setUp(self):
        self.user = make_user(ROLE_STAFF)
        self.client.login(username=self.user.username, password=PASSWORD)

    def test_create_student(self):
        response = self.client.post(reverse("student_create"), VALID)
        student = Student.objects.get()
        self.assertRedirects(response, reverse("student_detail", args=[student.pk]))
        self.assertEqual(student.student_id, "ST-2026-900")

    def test_duplicate_student_id_is_rejected(self):
        make_student(1, student_id="ST-2026-900")
        response = self.client.post(reverse("student_create"), VALID)
        self.assertContains(response, "уже зарегистрирован")
        self.assertEqual(Student.objects.count(), 1)

    def test_future_birth_date_and_bad_phone_are_rejected(self):
        data = {**VALID, "birth_date": "2999-01-01", "phone": "abc"}
        response = self.client.post(reverse("student_create"), data)
        self.assertContains(response, "в будущем")
        self.assertContains(response, "корректный номер")

    def test_edit_student(self):
        student = make_student(1)
        self.client.post(reverse("student_edit", args=[student.pk]), {**VALID, "student_id": student.student_id, "last_name": "Петров"})
        student.refresh_from_db()
        self.assertEqual(student.last_name, "Петров")

    def test_search_and_filters(self):
        make_student(1, last_name="Токтогулов", course=1, faculty="Медицинский")
        make_student(2, last_name="Смирнов", course=3)
        by_name = self.client.get(reverse("student_list"), {"q": "токтогул"})
        self.assertEqual(len(by_name.context["page"]), 1)
        by_ticket = self.client.get(reverse("student_list"), {"q": "T-0002"})
        self.assertEqual(by_ticket.context["page"][0].last_name, "Смирнов")
        by_course = self.client.get(reverse("student_list"), {"course": "1"})
        self.assertEqual(len(by_course.context["page"]), 1)
        by_faculty = self.client.get(reverse("student_list"), {"faculty": "Медицинский"})
        self.assertEqual(len(by_faculty.context["page"]), 1)

    def test_pagination(self):
        for i in range(1, 30):
            make_student(i)
        response = self.client.get(reverse("student_list"))
        self.assertTrue(response.context["page"].has_next())

    def test_delete_student(self):
        student = make_student(1)
        self.client.post(reverse("student_delete", args=[student.pk]))
        self.assertFalse(Student.objects.exists())

    def test_living_student_cannot_be_deleted(self):
        student = make_student(1)
        services.check_in(student, make_room())
        self.client.post(reverse("student_delete", args=[student.pk]))
        self.assertTrue(Student.objects.filter(pk=student.pk).exists())

    def test_profile_shows_history(self):
        student = make_student(1)
        services.check_in(student, make_room())
        response = self.client.get(reverse("student_detail", args=[student.pk]))
        self.assertContains(response, "История проживания")


class StudentPermissionTests(TestCase):
    def test_accountant_can_view_but_not_edit(self):
        user = make_user(ROLE_ACCOUNTANT)
        self.client.login(username=user.username, password=PASSWORD)
        student = make_student(1)
        self.assertEqual(self.client.get(reverse("student_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("student_detail", args=[student.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("student_create")).status_code, 403)
        self.assertEqual(self.client.post(reverse("student_delete", args=[student.pk])).status_code, 403)
        self.assertTrue(Student.objects.exists())
