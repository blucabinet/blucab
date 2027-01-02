from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse

from cabinet.models import CabinetShelf, UserCabinet
from inventory.models import InventoryScan, InventorySession
from main.admin import InventorySessionAdminForm
from main.models import Format, Movie, MovieUserList


@override_settings(
    STORAGES={
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
)
class InventoryShelfTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="alice",
            email="alice@example.com",
            password="test-password-123",
        )
        self.other_user = User.objects.create_user(
            username="bob",
            email="bob@example.com",
            password="test-password-123",
        )
        self.cabinet_a = UserCabinet.objects.create(user=self.user, name="Living Room")
        self.cabinet_b = UserCabinet.objects.create(user=self.user, name="Bedroom")
        self.other_cabinet = UserCabinet.objects.create(
            user=self.other_user, name="Bob Cabinet"
        )
        self.shelf_a1 = CabinetShelf.objects.create(
            cabinet=self.cabinet_a, name="Shelf 1"
        )
        self.shelf_a2 = CabinetShelf.objects.create(
            cabinet=self.cabinet_a, name="Shelf 2"
        )
        self.shelf_b1 = CabinetShelf.objects.create(
            cabinet=self.cabinet_b, name="Shelf B1"
        )
        self.other_shelf = CabinetShelf.objects.create(
            cabinet=self.other_cabinet, name="Secret Shelf"
        )

        self.movie_format, _ = Format.objects.get_or_create(name="Blu-Ray")
        self.movie_1 = Movie.objects.create(
            ean="1111111111111",
            title="Movie One",
            title_clean="Movie One",
            format=self.movie_format,
        )
        self.movie_2 = Movie.objects.create(
            ean="2222222222222",
            title="Movie Two",
            title_clean="Movie Two",
            format=self.movie_format,
        )
        self.movie_3 = Movie.objects.create(
            ean="3333333333333",
            title="Movie Three",
            title_clean="Movie Three",
            format=self.movie_format,
        )
        self.entry_1 = MovieUserList.objects.create(
            user=self.user,
            movie=self.movie_1,
        )
        self.entry_2 = MovieUserList.objects.create(
            user=self.user,
            movie=self.movie_2,
            cabinet=self.cabinet_a,
            shelf=self.shelf_a1,
        )
        self.client.login(username="alice", password="test-password-123")

    def test_scan_applies_default_cabinet_and_shelf(self):
        resp = self.client.post(
            reverse("inventory_check"),
            {
                "action": "scan",
                "ean": self.movie_1.ean,
                "default_cabinet": self.cabinet_a.id,
                "default_shelf": self.shelf_a2.id,
            },
        )
        self.assertRedirects(resp, reverse("inventory_check"))

        session = InventorySession.objects.get(user=self.user)
        self.assertEqual(session.default_cabinet_id, self.cabinet_a.id)
        self.assertEqual(session.default_shelf_id, self.shelf_a2.id)

        self.entry_1.refresh_from_db()
        self.assertEqual(self.entry_1.cabinet_id, self.cabinet_a.id)
        self.assertEqual(self.entry_1.shelf_id, self.shelf_a2.id)

    def test_default_cabinet_without_shelf_preserves_same_cabinet_shelf_and_clears_other(
        self,
    ):
        # Scan entry_2 with default_cabinet=cabinet_a and empty default_shelf -> keeps shelf_a1
        self.client.post(
            reverse("inventory_check"),
            {
                "action": "scan",
                "ean": self.movie_2.ean,
                "default_cabinet": self.cabinet_a.id,
                "default_shelf": "",
            },
        )
        self.entry_2.refresh_from_db()
        self.assertEqual(self.entry_2.cabinet_id, self.cabinet_a.id)
        self.assertEqual(self.entry_2.shelf_id, self.shelf_a1.id)

        # Now move entry_1 to cabinet_a + shelf_a1, then scan with default_cabinet=cabinet_b
        # without default_shelf -> updates cabinet to cabinet_b and clears stale shelf_a1
        self.entry_1.cabinet = self.cabinet_a
        self.entry_1.shelf = self.shelf_a1
        self.entry_1.save(update_fields=["cabinet", "shelf"])

        self.client.post(
            reverse("inventory_check"),
            {
                "action": "scan",
                "ean": self.movie_1.ean,
                "default_cabinet": self.cabinet_b.id,
                "default_shelf": "",
            },
        )
        self.entry_1.refresh_from_db()
        self.assertEqual(self.entry_1.cabinet_id, self.cabinet_b.id)
        self.assertIsNone(self.entry_1.shelf_id)

    def test_switching_default_cabinet_clears_stale_default_shelf_when_omitted(self):
        session = InventorySession.objects.create(
            user=self.user,
            default_cabinet=self.cabinet_a,
            default_shelf=self.shelf_a1,
        )
        cabinet_empty = UserCabinet.objects.create(user=self.user, name="Empty Cab")

        # Simulate browser omitting disabled default_shelf input on POST
        self.client.post(
            reverse("inventory_check"),
            {
                "action": "scan",
                "ean": self.movie_1.ean,
                "default_cabinet": cabinet_empty.id,
            },
        )
        session.refresh_from_db()
        self.assertEqual(session.default_cabinet_id, cabinet_empty.id)
        self.assertIsNone(session.default_shelf_id)

    def test_mismatched_default_shelf_is_rejected(self):
        self.client.post(
            reverse("inventory_check"),
            {
                "action": "scan",
                "ean": self.movie_1.ean,
                "default_cabinet": self.cabinet_a.id,
                "default_shelf": self.shelf_b1.id,
            },
        )
        self.assertFalse(InventoryScan.objects.filter(ean=self.movie_1.ean).exists())

    def test_check_manually_and_add_to_collection_apply_default_shelf(self):
        self.client.post(
            reverse("inventory_check"),
            {
                "action": "check_manually",
                "entry_id": self.entry_1.id,
                "default_cabinet": self.cabinet_a.id,
                "default_shelf": self.shelf_a1.id,
            },
        )
        self.entry_1.refresh_from_db()
        self.assertEqual(self.entry_1.cabinet_id, self.cabinet_a.id)
        self.assertEqual(self.entry_1.shelf_id, self.shelf_a1.id)

        # Scan unknown movie_3 then add_to_collection
        self.client.post(
            reverse("inventory_check"),
            {
                "action": "scan",
                "ean": self.movie_3.ean,
                "default_cabinet": self.cabinet_b.id,
                "default_shelf": self.shelf_b1.id,
            },
        )
        scan = InventoryScan.objects.get(ean=self.movie_3.ean)
        self.client.post(
            reverse("inventory_check"),
            {
                "action": "add_to_collection",
                "scan_id": scan.id,
                "default_cabinet": self.cabinet_b.id,
                "default_shelf": self.shelf_b1.id,
            },
        )
        created_entry = MovieUserList.objects.get(user=self.user, movie=self.movie_3)
        self.assertEqual(created_entry.cabinet_id, self.cabinet_b.id)
        self.assertEqual(created_entry.shelf_id, self.shelf_b1.id)

    def test_inventory_update_row_shelf_and_validation(self):
        # Valid cabinet + shelf
        resp = self.client.post(
            reverse("inventory_update", args=[self.entry_1.id]),
            {
                "cabinet_id": self.cabinet_a.id,
                "shelf_id": self.shelf_a2.id,
                "price": "12.50",
                "date_added": "2026-01-15",
            },
        )
        self.assertRedirects(resp, reverse("inventory_check"))
        self.entry_1.refresh_from_db()
        self.assertEqual(self.entry_1.cabinet_id, self.cabinet_a.id)
        self.assertEqual(self.entry_1.shelf_id, self.shelf_a2.id)

        # Mismatched cabinet + shelf is rejected
        self.client.post(
            reverse("inventory_update", args=[self.entry_1.id]),
            {
                "cabinet_id": self.cabinet_a.id,
                "shelf_id": self.shelf_b1.id,
                "price": "12.50",
                "date_added": "2026-01-15",
            },
        )
        self.entry_1.refresh_from_db()
        self.assertEqual(self.entry_1.shelf_id, self.shelf_a2.id)

        # Other user's shelf returns 404
        resp_other = self.client.post(
            reverse("inventory_update", args=[self.entry_1.id]),
            {
                "cabinet_id": self.cabinet_a.id,
                "shelf_id": self.other_shelf.id,
                "price": "12.50",
                "date_added": "2026-01-15",
            },
        )
        self.assertEqual(resp_other.status_code, 404)

        # Clearing shelf keeps cabinet
        self.client.post(
            reverse("inventory_update", args=[self.entry_1.id]),
            {
                "cabinet_id": self.cabinet_a.id,
                "shelf_id": "",
                "price": "12.50",
                "date_added": "2026-01-15",
            },
        )
        self.entry_1.refresh_from_db()
        self.assertEqual(self.entry_1.cabinet_id, self.cabinet_a.id)
        self.assertIsNone(self.entry_1.shelf_id)

    def test_inventory_check_get_renders_shelf_column_and_default(self):
        resp = self.client.get(reverse("inventory_check"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'id="inventory-default-shelf"')
        self.assertContains(resp, 'id="inventory-shelves-by-cabinet-data"')
        self.assertContains(resp, 'class="form-select form-select-sm inventory-shelf-select"')

    def test_inventory_session_model_and_admin_validation(self):
        # Cabinet belonging to another user is rejected
        session_wrong_cab = InventorySession(
            user=self.user,
            default_cabinet=self.other_cabinet,
        )
        with self.assertRaises(ValidationError) as ctx:
            session_wrong_cab.full_clean()
        self.assertIn("default_cabinet", ctx.exception.message_dict)

        # Shelf belonging to another user is rejected
        session_wrong_shelf_user = InventorySession(
            user=self.user,
            default_cabinet=self.cabinet_a,
            default_shelf=self.other_shelf,
        )
        with self.assertRaises(ValidationError) as ctx:
            session_wrong_shelf_user.full_clean()
        self.assertIn("default_shelf", ctx.exception.message_dict)

        # Shelf without cabinet is rejected
        session_shelf_only = InventorySession(
            user=self.user,
            default_shelf=self.shelf_a1,
        )
        with self.assertRaises(ValidationError) as ctx:
            session_shelf_only.full_clean()
        self.assertIn("default_shelf", ctx.exception.message_dict)

        # Shelf from different cabinet of same user is rejected
        session_mismatch = InventorySession(
            user=self.user,
            default_cabinet=self.cabinet_a,
            default_shelf=self.shelf_b1,
        )
        with self.assertRaises(ValidationError) as ctx:
            session_mismatch.full_clean()
        self.assertIn("default_shelf", ctx.exception.message_dict)

        # Valid combination passes
        session_valid = InventorySession.objects.create(
            user=self.user,
            default_cabinet=self.cabinet_a,
            default_shelf=self.shelf_a1,
        )
        session_valid.full_clean()

        # Admin form filters choices to the session's user
        admin_form = InventorySessionAdminForm(instance=session_valid)
        self.assertNotIn(
            self.other_cabinet,
            list(admin_form.fields["default_cabinet"].queryset),
        )
        self.assertNotIn(
            self.other_shelf,
            list(admin_form.fields["default_shelf"].queryset),
        )
        self.assertEqual(
            admin_form.fields["default_shelf"].label_from_instance(self.shelf_a1),
            "Living Room / Shelf 1",
        )

    def test_movie_user_list_model_clean_validates_cabinet_and_shelf(self):
        entry = MovieUserList(
            user=self.user,
            movie=self.movie_3,
            cabinet=self.other_cabinet,
        )
        with self.assertRaises(ValidationError) as ctx:
            entry.full_clean()
        self.assertIn("cabinet", ctx.exception.message_dict)

        entry_mismatch = MovieUserList(
            user=self.user,
            movie=self.movie_3,
            cabinet=self.cabinet_a,
            shelf=self.shelf_b1,
        )
        with self.assertRaises(ValidationError) as ctx:
            entry_mismatch.full_clean()
        self.assertIn("shelf", ctx.exception.message_dict)

    def test_inventory_update_defaults_endpoint_persists_across_row_save(self):
        # GET is not allowed
        resp_get = self.client.get(reverse("inventory_update_defaults"))
        self.assertEqual(resp_get.status_code, 405)

        # Save defaults via AJAX endpoint
        resp = self.client.post(
            reverse("inventory_update_defaults"),
            {
                "batch_number": "7",
                "default_rented": "false",
                "default_viewed": "true",
                "default_cabinet": self.cabinet_a.id,
                "default_shelf": self.shelf_a2.id,
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"ok": True})

        session = InventorySession.objects.get(user=self.user)
        self.assertEqual(session.current_batch_number, 7)
        self.assertFalse(session.default_rented)
        self.assertTrue(session.default_viewed)
        self.assertEqual(session.default_cabinet_id, self.cabinet_a.id)
        self.assertEqual(session.default_shelf_id, self.shelf_a2.id)

        # Saving a movie row afterwards does not reset the saved defaults
        self.client.post(
            reverse("inventory_update", args=[self.entry_1.id]),
            {
                "cabinet_id": self.cabinet_b.id,
                "shelf_id": self.shelf_b1.id,
                "price": "9.99",
                "date_added": "2026-01-15",
            },
        )
        session.refresh_from_db()
        self.assertEqual(session.current_batch_number, 7)
        self.assertEqual(session.default_cabinet_id, self.cabinet_a.id)
        self.assertEqual(session.default_shelf_id, self.shelf_a2.id)

        # Invalid cabinet/shelf combination returns 400 and preserves previous defaults
        resp_bad = self.client.post(
            reverse("inventory_update_defaults"),
            {
                "default_cabinet": self.cabinet_a.id,
                "default_shelf": self.shelf_b1.id,
            },
        )
        self.assertEqual(resp_bad.status_code, 400)
        self.assertFalse(resp_bad.json()["ok"])
        session.refresh_from_db()
        self.assertEqual(session.default_shelf_id, self.shelf_a2.id)
