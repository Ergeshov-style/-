from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from accounts.roles import ROLE_ACCOUNTANT, ROLE_ADMIN, ROLE_STAFF, get_role
from core.testing import PASSWORD, make_room, make_student, make_user

ALL_ROLE_URLS = {
    "dashboard": (),
    "student_list": (), "student_create": (),
    "dormitory_list": (), "room_list": (), "room_create": (), "placement_list": (), "placement_create": (),
    "payment_list": (), "payment_create": (), "debtor_list": (),
    "report_index": (),
    "user_list": (), "user_create": (),
}
EXPECTED = {
    ROLE_ADMIN: set(ALL_ROLE_URLS),
    ROLE_STAFF: {"dashboard", "student_list", "student_create", "dormitory_list", "room_list", "room_create",
                 "placement_list", "placement_create"},
    ROLE_ACCOUNTANT: {"dashboard", "student_list", "payment_list", "payment_create", "debtor_list", "report_index"},
}


class AuthTests(TestCase):
    def test_anonymous_is_redirected_to_login(self):
        for name in ALL_ROLE_URLS:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertIn(reverse("login"), response["Location"], name)

    def test_login_and_logout(self):
        user = make_user(ROLE_STAFF)
        response = self.client.post(reverse("login"), {"username": user.username, "password": PASSWORD})
        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        self.client.post(reverse("logout"))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 302)

    def test_wrong_password_shows_russian_error(self):
        user = make_user(ROLE_STAFF)
        response = self.client.post(reverse("login"), {"username": user.username, "password": "bad"})
        self.assertContains(response, "Неверный логин или пароль")

    def test_user_without_role_has_no_access(self):
        user = make_user(None)
        self.client.login(username=user.username, password=PASSWORD)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 403)

    def test_role_matrix(self):
        for role, allowed in EXPECTED.items():
            user = make_user(None, superuser=True) if role == ROLE_ADMIN else make_user(role)
            client = Client()
            client.login(username=user.username, password=PASSWORD)
            for name in ALL_ROLE_URLS:
                status = client.get(reverse(name)).status_code
                expected = 200 if name in allowed else 403
                self.assertEqual(status, expected, f"{role}: {name} -> {status}")

    def test_there_is_no_public_registration(self):
        for path in ("/register/", "/signup/", "/accounts/register/"):
            self.assertEqual(self.client.get(path).status_code, 404)

    def test_post_forms_require_csrf(self):
        user = make_user(ROLE_STAFF)
        client = Client(enforce_csrf_checks=True)
        client.login(username=user.username, password=PASSWORD)
        response = client.post(reverse("student_create"), {"student_id": "X"})
        self.assertEqual(response.status_code, 403)

    def test_logout_requires_post(self):
        user = make_user(ROLE_STAFF)
        self.client.login(username=user.username, password=PASSWORD)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)


class UserManagementTests(TestCase):
    def setUp(self):
        self.admin = make_user(None, username="boss", superuser=True)
        self.client.login(username="boss", password=PASSWORD)

    def test_admin_creates_user_with_role(self):
        response = self.client.post(reverse("user_create"), {
            "username": "newstaff", "last_name": "Тестов", "first_name": "Тест", "email": "",
            "role": ROLE_ACCOUNTANT, "password1": "Str0ng-pass-987", "password2": "Str0ng-pass-987",
        })
        self.assertRedirects(response, reverse("user_list"))
        self.assertEqual(get_role(User.objects.get(username="newstaff")), ROLE_ACCOUNTANT)

    def test_password_mismatch_and_weak_password(self):
        response = self.client.post(reverse("user_create"), {
            "username": "x1", "role": ROLE_STAFF, "password1": "12345678", "password2": "other",
        })
        self.assertContains(response, "Пароли не совпадают")
        self.assertFalse(User.objects.filter(username="x1").exists())

    def test_admin_cannot_demote_or_disable_self(self):
        response = self.client.post(reverse("user_edit", args=[self.admin.pk]), {
            "last_name": "", "first_name": "", "email": "", "role": ROLE_STAFF, "is_active": "on",
        })
        self.assertContains(response, "Нельзя менять собственную роль")

    def test_change_role_and_deactivate(self):
        user = make_user(ROLE_STAFF, username="emp")
        self.client.post(reverse("user_edit", args=[user.pk]), {
            "last_name": "", "first_name": "", "email": "", "role": ROLE_ACCOUNTANT,
        })
        user.refresh_from_db()
        self.assertTrue(user.groups.filter(name=ROLE_ACCOUNTANT).exists())
        self.assertFalse(user.is_active)
