from django.test import TestCase
from django.urls import reverse

from accounts.roles import ROLE_STAFF
from core.testing import PASSWORD, make_room, make_student, make_user
from dormitory import services
from dormitory.forms import RoomForm
from dormitory.models import Room, StudentPlacement


class PlacementServiceTests(TestCase):
    def test_check_in_updates_occupied_and_free_places(self):
        room = make_room(capacity=3)
        services.check_in(make_student(1), room)
        room = Room.objects.with_occupancy().get(pk=room.pk)
        self.assertEqual((room.occupied, room.free), (1, 2))

    def test_cannot_exceed_room_capacity(self):
        room = make_room(capacity=1)
        services.check_in(make_student(1), room)
        with self.assertRaises(services.RoomFullError):
            services.check_in(make_student(2), room)
        self.assertEqual(StudentPlacement.objects.filter(room=room, is_active=True).count(), 1)

    def test_student_cannot_live_in_two_rooms(self):
        student = make_student(1)
        services.check_in(student, make_room(number="101"))
        with self.assertRaises(services.PlacementError):
            services.check_in(student, make_room(number="102"))
        with self.assertRaises(services.PlacementError):
            services.auto_check_in(student)

    def test_database_constraint_blocks_second_active_placement(self):
        from django.db import IntegrityError, transaction

        student, room = make_student(1), make_room(capacity=2)
        StudentPlacement.objects.create(student=student, room=room, bed_number=1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            StudentPlacement.objects.create(student=student, room=room, bed_number=2)

    def test_bed_numbers_are_unique_and_validated(self):
        room = make_room(capacity=2)
        services.check_in(make_student(1), room, bed_number=2)
        with self.assertRaises(services.PlacementError):
            services.check_in(make_student(2), room, bed_number=2)
        with self.assertRaises(services.PlacementError):
            services.check_in(make_student(3), room, bed_number=5)
        placement = services.check_in(make_student(4), room)
        self.assertEqual(placement.bed_number, 1)

    def test_auto_check_in_finds_free_room(self):
        make_room(capacity=1, number="101")
        free = make_room(capacity=2, number="102")
        services.check_in(make_student(1), Room.objects.get(room_number="101"))
        placement = services.auto_check_in(make_student(2))
        self.assertEqual(placement.room, free)

    def test_auto_check_in_without_places(self):
        with self.assertRaises(services.NoFreePlacesError):
            services.auto_check_in(make_student(1))

    def test_auto_check_in_prefers_same_gender_rooms(self):
        male_room = make_room(capacity=2, number="101")
        mixed_free = make_room(capacity=2, number="102")
        services.check_in(make_student(1, gender="M"), male_room)
        placement = services.auto_check_in(make_student(2, gender="F"))
        self.assertEqual(placement.room, mixed_free)

    def test_move_and_history(self):
        student = make_student(1)
        old, new = make_room(number="101"), make_room(number="102")
        placement = services.check_in(student, old)
        new_placement = services.move(placement, new)
        placement.refresh_from_db()
        self.assertFalse(placement.is_active)
        self.assertIsNotNone(placement.check_out_date)
        self.assertEqual(new_placement.room, new)
        self.assertEqual(student.placements.count(), 2)
        self.assertEqual(student.placements.filter(is_active=True).count(), 1)

    def test_move_to_full_room_keeps_old_placement(self):
        student = make_student(1)
        old, full = make_room(number="101"), make_room(capacity=1, number="102")
        services.check_in(make_student(2), full)
        placement = services.check_in(student, old)
        with self.assertRaises(services.PlacementError):
            services.move(placement, full)
        placement.refresh_from_db()
        self.assertTrue(placement.is_active)

    def test_check_out_frees_place_and_keeps_history(self):
        room = make_room(capacity=1)
        placement = services.check_in(make_student(1), room)
        services.check_out(placement)
        self.assertEqual(Room.objects.with_occupancy().get(pk=room.pk).free, 1)
        self.assertEqual(StudentPlacement.objects.count(), 1)
        with self.assertRaises(services.PlacementError):
            services.check_out(placement)
        services.check_in(make_student(2), room)


class RoomFormTests(TestCase):
    def test_cannot_reduce_capacity_below_occupied(self):
        room = make_room(capacity=3)
        services.check_in(make_student(1), room)
        services.check_in(make_student(2), room)
        form = RoomForm({"block": room.block_id, "room_number": "101", "capacity": 1}, instance=room)
        self.assertFalse(form.is_valid())
        self.assertIn("capacity", form.errors)

    def test_duplicate_room_number_in_block_is_rejected(self):
        room = make_room(number="101")
        form = RoomForm({"block": room.block_id, "room_number": "101", "capacity": 2})
        self.assertFalse(form.is_valid())


class DormitoryViewsTests(TestCase):
    def setUp(self):
        self.user = make_user(ROLE_STAFF)
        self.client.login(username=self.user.username, password=PASSWORD)

    def test_room_with_residents_cannot_be_deleted(self):
        room = make_room()
        services.check_in(make_student(1), room)
        self.client.post(reverse("room_delete", args=[room.pk]))
        self.assertTrue(Room.objects.filter(pk=room.pk).exists())

    def test_empty_room_can_be_deleted(self):
        room = make_room()
        self.client.post(reverse("room_delete", args=[room.pk]))
        self.assertFalse(Room.objects.filter(pk=room.pk).exists())

    def test_room_with_history_is_protected_from_deletion(self):
        room = make_room()
        services.check_out(services.check_in(make_student(1), room))
        response = self.client.post(reverse("room_delete", args=[room.pk]), follow=True)
        self.assertTrue(Room.objects.filter(pk=room.pk).exists())
        self.assertContains(response, "Удаление невозможно")

    def test_auto_placement_via_form(self):
        make_room(capacity=2)
        student = make_student(1)
        response = self.client.post(
            reverse("placement_create"), {"student": student.pk, "action": "auto"}, follow=True
        )
        self.assertContains(response, "заселён")
        self.assertTrue(student.placements.filter(is_active=True).exists())

    def test_auto_placement_shows_message_when_no_places(self):
        student = make_student(1)
        response = self.client.post(reverse("placement_create"), {"student": student.pk, "action": "auto"})
        self.assertContains(response, "Свободных мест нет")
        self.assertFalse(student.placements.exists())

    def test_manual_placement_requires_room(self):
        student = make_student(1)
        response = self.client.post(reverse("placement_create"), {"student": student.pk, "action": "manual"})
        self.assertContains(response, "Выберите комнату")

    def test_manual_placement_into_full_room_is_not_offered(self):
        room = make_room(capacity=1)
        services.check_in(make_student(1), room)
        other = make_student(2)
        response = self.client.post(
            reverse("placement_create"), {"student": other.pk, "room": room.pk, "action": "manual"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(other.placements.exists())

    def test_evict_and_move_views(self):
        student = make_student(1)
        a, b = make_room(number="101"), make_room(number="102")
        placement = services.check_in(student, a)
        self.client.post(reverse("placement_move", args=[placement.pk]), {"room": b.pk})
        self.assertEqual(student.current_placement.room, b)
        self.client.post(reverse("placement_evict", args=[student.current_placement.pk]))
        self.assertIsNone(student.current_placement)
