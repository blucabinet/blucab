from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from cabinet.models import CabinetShelf, UserCabinet
from main.forms import UpdateMovieUserList
from main.models import Format, Movie, MovieUserList


@override_settings(
    STORAGES={
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
)
class CabinetShelfTests(TestCase):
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
        self.movie_format, _ = Format.objects.get_or_create(name="Blu-Ray")
        self.movie = Movie.objects.create(
            ean="1234567890123",
            title="Test Movie",
            title_clean="Test Movie",
            format=self.movie_format,
        )
        self.movie_entry = MovieUserList.objects.create(
            user=self.user,
            movie=self.movie,
            cabinet=self.cabinet_a,
        )
        self.client.login(username="alice", password="test-password-123")

    def test_shelf_add_rename_delete_and_natural_sort(self):
        resp = self.client.post(
            reverse("shelf_add", args=[self.cabinet_a.id]),
            {"name": "Shelf 10"},
        )
        self.assertRedirects(resp, reverse("cabinet_manage"))

        self.client.post(
            reverse("shelf_add", args=[self.cabinet_a.id]),
            {"name": "Shelf 2"},
        )
        self.client.post(
            reverse("shelf_add", args=[self.cabinet_a.id]),
            {"name": "Shelf 1"},
        )

        # Duplicate in same cabinet is rejected
        self.client.post(
            reverse("shelf_add", args=[self.cabinet_a.id]),
            {"name": "Shelf 2"},
        )
        self.assertEqual(
            CabinetShelf.objects.filter(cabinet=self.cabinet_a).count(), 3
        )

        # Same name in another cabinet is allowed
        self.client.post(
            reverse("shelf_add", args=[self.cabinet_b.id]),
            {"name": "Shelf 2"},
        )
        self.assertEqual(
            CabinetShelf.objects.filter(cabinet=self.cabinet_b, name="Shelf 2").count(),
            1,
        )

        # Natural sort order on management page
        manage_resp = self.client.get(reverse("cabinet_manage"))
        self.assertEqual(manage_resp.status_code, 200)
        cabinets_ctx = manage_resp.context["cabinets"]
        living_room = next(c for c in cabinets_ctx if c.id == self.cabinet_a.id)
        self.assertEqual(
            [s.name for s in living_room.sorted_shelves],
            ["Shelf 1", "Shelf 2", "Shelf 10"],
        )

        # Rename shelf
        shelf = CabinetShelf.objects.get(cabinet=self.cabinet_a, name="Shelf 2")
        self.client.post(
            reverse("shelf_rename", args=[shelf.id]),
            {"name": "Shelf 3"},
        )
        shelf.refresh_from_db()
        self.assertEqual(shelf.name, "Shelf 3")

        # Duplicate rename in same cabinet rejected
        self.client.post(
            reverse("shelf_rename", args=[shelf.id]),
            {"name": "Shelf 1"},
        )
        shelf.refresh_from_db()
        self.assertEqual(shelf.name, "Shelf 3")

        # Delete shelf keeps movie assigned to cabinet
        self.movie_entry.shelf = shelf
        self.movie_entry.save(update_fields=["shelf"])

        self.client.post(reverse("shelf_delete", args=[shelf.id]))
        self.assertFalse(CabinetShelf.objects.filter(pk=shelf.id).exists())
        self.movie_entry.refresh_from_db()
        self.assertEqual(self.movie_entry.cabinet_id, self.cabinet_a.id)
        self.assertIsNone(self.movie_entry.shelf_id)

    def test_owner_isolation_for_shelves(self):
        other_shelf = CabinetShelf.objects.create(
            cabinet=self.other_cabinet, name="Secret Shelf"
        )

        resp_add = self.client.post(
            reverse("shelf_add", args=[self.other_cabinet.id]),
            {"name": "Injected"},
        )
        self.assertEqual(resp_add.status_code, 404)

        resp_rename = self.client.post(
            reverse("shelf_rename", args=[other_shelf.id]),
            {"name": "Hacked"},
        )
        self.assertEqual(resp_rename.status_code, 404)
        other_shelf.refresh_from_db()
        self.assertEqual(other_shelf.name, "Secret Shelf")

        resp_delete = self.client.post(
            reverse("shelf_delete", args=[other_shelf.id]),
        )
        self.assertEqual(resp_delete.status_code, 404)
        self.assertTrue(CabinetShelf.objects.filter(pk=other_shelf.id).exists())

    def test_delete_cabinet_cascades_shelves_and_clears_movie(self):
        shelf = CabinetShelf.objects.create(cabinet=self.cabinet_a, name="Top")
        self.movie_entry.shelf = shelf
        self.movie_entry.save(update_fields=["shelf"])

        self.cabinet_a.delete()

        self.assertFalse(CabinetShelf.objects.filter(pk=shelf.id).exists())
        self.movie_entry.refresh_from_db()
        self.assertIsNone(self.movie_entry.cabinet_id)
        self.assertIsNone(self.movie_entry.shelf_id)

    def test_update_movie_user_list_form_shelf_validation(self):
        shelf_a = CabinetShelf.objects.create(cabinet=self.cabinet_a, name="A1")
        shelf_b = CabinetShelf.objects.create(cabinet=self.cabinet_b, name="B1")

        base_data = {
            "activated": True,
            "rating": 0,
            "date_added": "2026-01-01",
            "price": "0.00",
        }

        # Mismatched cabinet and shelf must fail
        invalid_form = UpdateMovieUserList(
            data={**base_data, "cabinet": self.cabinet_a.id, "shelf": shelf_b.id},
            instance=self.movie_entry,
            user=self.user,
        )
        self.assertFalse(invalid_form.is_valid())
        self.assertIn("shelf", invalid_form.errors)

        # Matching cabinet and shelf succeeds
        valid_form = UpdateMovieUserList(
            data={**base_data, "cabinet": self.cabinet_a.id, "shelf": shelf_a.id},
            instance=self.movie_entry,
            user=self.user,
        )
        self.assertTrue(valid_form.is_valid(), valid_form.errors)

        # Shelf without cabinet auto-fills cabinet
        autofill_form = UpdateMovieUserList(
            data={**base_data, "cabinet": "", "shelf": shelf_b.id},
            instance=self.movie_entry,
            user=self.user,
        )
        self.assertTrue(autofill_form.is_valid(), autofill_form.errors)
        self.assertEqual(autofill_form.cleaned_data["cabinet"], self.cabinet_b)

    def test_view_shelf_filter_and_modal_display(self):
        shelf_1 = CabinetShelf.objects.create(cabinet=self.cabinet_a, name="Shelf 1")
        shelf_2 = CabinetShelf.objects.create(cabinet=self.cabinet_a, name="Shelf 2")
        self.movie_entry.shelf = shelf_2
        self.movie_entry.save(update_fields=["shelf"])

        resp = self.client.get(
            reverse("view"),
            {"cabinet": self.cabinet_a.id, "shelf": shelf_2.id},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Cabinet: Living Room (Shelf 2)")

        resp_cabinet_only = self.client.get(
            reverse("view"),
            {"cabinet": self.cabinet_a.id},
        )
        self.assertEqual(resp_cabinet_only.status_code, 200)
        gallery_html = resp_cabinet_only.content.decode().split('id="gallery"', 1)[1].split('id="paginationInfo"', 1)[0]
        self.assertIn('Living Room <span class="d-inline-block">(Shelf 2)</span>', gallery_html)

        resp_unfiltered = self.client.get(reverse("view"))
        self.assertEqual(resp_unfiltered.status_code, 200)
        unfiltered_gallery_html = resp_unfiltered.content.decode().split('id="gallery"', 1)[1].split('id="paginationInfo"', 1)[0]
        self.assertNotIn("Living Room", unfiltered_gallery_html)

        resp_other = self.client.get(
            reverse("view"),
            {"cabinet": self.cabinet_a.id, "shelf": shelf_1.id},
        )
        self.assertEqual(resp_other.status_code, 200)
        self.assertNotContains(resp_other, "Test Movie")

        resp_none = self.client.get(
            reverse("view"),
            {"cabinet": self.cabinet_a.id, "shelf": "none"},
        )
        self.assertEqual(resp_none.status_code, 200)
        self.assertNotContains(resp_none, "Test Movie")

    def test_view_list_bulk_actions_for_cabinet_and_shelf(self):
        shelf_a = CabinetShelf.objects.create(cabinet=self.cabinet_a, name="A1")
        shelf_b = CabinetShelf.objects.create(cabinet=self.cabinet_b, name="B1")

        # Assign cabinet + shelf
        self.client.post(
            reverse("view_list"),
            {
                "action": "set_cabinet",
                "cabinet_id": self.cabinet_a.id,
                "shelf_id": shelf_a.id,
                "selected_movies": [self.movie_entry.id],
            },
        )
        self.movie_entry.refresh_from_db()
        self.assertEqual(self.movie_entry.cabinet_id, self.cabinet_a.id)
        self.assertEqual(self.movie_entry.shelf_id, shelf_a.id)

        # Mismatched cabinet + shelf is rejected without changing movie
        self.client.post(
            reverse("view_list"),
            {
                "action": "set_cabinet",
                "cabinet_id": self.cabinet_a.id,
                "shelf_id": shelf_b.id,
                "selected_movies": [self.movie_entry.id],
            },
        )
        self.movie_entry.refresh_from_db()
        self.assertEqual(self.movie_entry.shelf_id, shelf_a.id)

        # Unset shelf keeps cabinet
        self.client.post(
            reverse("view_list"),
            {
                "action": "unset_shelf",
                "selected_movies": [self.movie_entry.id],
            },
        )
        self.movie_entry.refresh_from_db()
        self.assertEqual(self.movie_entry.cabinet_id, self.cabinet_a.id)
        self.assertIsNone(self.movie_entry.shelf_id)

        # Assign shelf again, then switch cabinet without shelf -> clears shelf
        self.movie_entry.shelf = shelf_a
        self.movie_entry.save(update_fields=["shelf"])
        self.client.post(
            reverse("view_list"),
            {
                "action": "set_cabinet",
                "cabinet_id": self.cabinet_b.id,
                "selected_movies": [self.movie_entry.id],
            },
        )
        self.movie_entry.refresh_from_db()
        self.assertEqual(self.movie_entry.cabinet_id, self.cabinet_b.id)
        self.assertIsNone(self.movie_entry.shelf_id)

        # Unset cabinet clears both cabinet and shelf
        self.movie_entry.shelf = shelf_b
        self.movie_entry.save(update_fields=["shelf"])
        self.client.post(
            reverse("view_list"),
            {
                "action": "unset_cabinet",
                "selected_movies": [self.movie_entry.id],
            },
        )
        self.movie_entry.refresh_from_db()
        self.assertIsNone(self.movie_entry.cabinet_id)
        self.assertIsNone(self.movie_entry.shelf_id)

        # Assign shelf directly sets both shelf and its parent cabinet
        self.client.post(
            reverse("view_list"),
            {
                "action": "set_shelf",
                "shelf_id": shelf_b.id,
                "selected_movies": [self.movie_entry.id],
            },
        )
        self.movie_entry.refresh_from_db()
        self.assertEqual(self.movie_entry.cabinet_id, self.cabinet_b.id)
        self.assertEqual(self.movie_entry.shelf_id, shelf_b.id)

        # Other user's shelf is rejected
        other_shelf = CabinetShelf.objects.create(
            cabinet=self.other_cabinet, name="Other Shelf"
        )
        self.client.post(
            reverse("view_list"),
            {
                "action": "set_shelf",
                "shelf_id": other_shelf.id,
                "selected_movies": [self.movie_entry.id],
            },
        )
        self.movie_entry.refresh_from_db()
        self.assertEqual(self.movie_entry.cabinet_id, self.cabinet_b.id)
        self.assertEqual(self.movie_entry.shelf_id, shelf_b.id)
