"""Regression tests for the upload endpoints and the two things uploads attach to.

These cover the contract in ``docs/IMAGE_UPLOAD_PLAN.md``: storing bytes through
``POST /uploads``, attaching a stored file to a listing or a profile avatar, and
the ownership and reference rules that decide what may be deleted.
"""

import io
import os
from datetime import timedelta
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from marketplace.models import ListingImage
from uploads.models import MediaFile
from uploads.storage import MAX_BYTES_PER_OWNER, MAX_UPLOAD_BYTES

from tests.factories import image_bytes, make_category, make_listing, make_media_file, make_user
from tests.media import MediaRootMixin

UPLOADS_URL = "/api/v1/uploads"
LISTINGS_URL = "/api/v1/listings"
ME_URL = "/api/v1/auth/me"


def upload_part(raw=None, name="photo.png", content_type="image/png"):
    """One multipart file part, defaulting to a small valid PNG."""

    return SimpleUploadedFile(name, raw if raw is not None else image_bytes(), content_type=content_type)


class UploadCreateRegressionTests(MediaRootMixin, TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = make_user("alice", display_name="Alice A.")
        self.client.force_authenticate(self.user)

    def test_anonymous_upload_is_refused(self):
        self.client.force_authenticate(None)

        response = self.client.post(UPLOADS_URL, {"file": upload_part()}, format="multipart")

        self.assertEqual(response.status_code, 401)

    def test_upload_returns_the_documented_body_and_writes_the_bytes(self):
        response = self.client.post(UPLOADS_URL, {"file": upload_part(image_bytes(40, 30), name="Desk Lamp.png")}, format="multipart")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            set(response.data),
            {"file_id", "url", "width", "height", "byte_size", "content_type", "original_name", "created_at"},
        )
        self.assertEqual((response.data["width"], response.data["height"]), (40, 30))
        self.assertEqual(response.data["content_type"], "image/png")
        self.assertEqual(response.data["original_name"], "Desk Lamp.png")

        media = MediaFile.objects.get(file_id=response.data["file_id"])
        self.assertEqual(media.owner, self.user)
        self.assertTrue(Path(media.file.path).exists())
        self.assertEqual(media.byte_size, os.path.getsize(media.file.path))

    def test_the_returned_url_is_absolute_and_under_the_media_prefix(self):
        response = self.client.post(UPLOADS_URL, {"file": upload_part()}, format="multipart")

        self.assertTrue(response.data["url"].startswith("http://"))
        self.assertIn("/media/uploads/", response.data["url"])

    def test_the_trailing_slash_form_is_accepted(self):
        response = self.client.post(f"{UPLOADS_URL}/", {"file": upload_part()}, format="multipart")

        self.assertEqual(response.status_code, 201)

    def test_re_uploading_identical_bytes_reuses_the_first_row(self):
        raw = image_bytes(48, 48)
        first = self.client.post(UPLOADS_URL, {"file": upload_part(raw)}, format="multipart")

        second = self.client.post(UPLOADS_URL, {"file": upload_part(raw, name="copy.png")}, format="multipart")

        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.data["file_id"], first.data["file_id"])
        self.assertEqual(MediaFile.objects.filter(owner=self.user).count(), 1)

    def test_two_accounts_may_upload_the_same_photo(self):
        raw = image_bytes(48, 48)
        self.client.post(UPLOADS_URL, {"file": upload_part(raw)}, format="multipart")
        self.client.force_authenticate(make_user("bob"))

        response = self.client.post(UPLOADS_URL, {"file": upload_part(raw)}, format="multipart")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(MediaFile.objects.count(), 2)

    def test_a_missing_file_part_is_a_validation_error(self):
        response = self.client.post(UPLOADS_URL, {}, format="multipart")

        self.assertEqual(response.status_code, 400)
        self.assertIn("file", response.data)

    def test_a_text_file_renamed_as_a_png_is_refused(self):
        response = self.client.post(UPLOADS_URL, {"file": upload_part(b"not an image at all", name="fake.png")}, format="multipart")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(MediaFile.objects.count(), 0)

    def test_an_svg_is_refused(self):
        svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'

        response = self.client.post(UPLOADS_URL, {"file": upload_part(svg, name="logo.svg", content_type="image/svg+xml")}, format="multipart")

        self.assertEqual(response.status_code, 400)

    def test_an_oversized_file_is_refused(self):
        oversized = b"\x89PNG\r\n\x1a\n" + os.urandom(MAX_UPLOAD_BYTES)

        response = self.client.post(UPLOADS_URL, {"file": upload_part(oversized, name="huge.png")}, format="multipart")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(MediaFile.objects.count(), 0)

    def test_reaching_the_storage_quota_refuses_further_uploads(self):
        filled = make_media_file(self.user, image_bytes(12, 12))
        MediaFile.objects.filter(pk=filled.pk).update(byte_size=MAX_BYTES_PER_OWNER)

        response = self.client.post(UPLOADS_URL, {"file": upload_part()}, format="multipart")

        self.assertEqual(response.status_code, 400)
        self.assertIn("storage limit", str(response.data))
        self.assertEqual(MediaFile.objects.filter(owner=self.user).count(), 1)

    def test_a_large_photo_is_stored_scaled_down(self):
        response = self.client.post(UPLOADS_URL, {"file": upload_part(image_bytes(2400, 1200, fmt="JPEG"), name="wide.jpg")}, format="multipart")

        self.assertEqual(response.status_code, 201)
        self.assertEqual((response.data["width"], response.data["height"]), (1600, 800))


class UploadDeleteRegressionTests(MediaRootMixin, TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = make_user("alice", display_name="Alice A.")
        self.media = make_media_file(self.user)
        self.client.force_authenticate(self.user)

    def test_an_unreferenced_file_is_deleted_with_its_bytes(self):
        path = Path(self.media.file.path)

        response = self.client.delete(f"{UPLOADS_URL}/{self.media.file_id}")

        self.assertEqual(response.status_code, 204)
        self.assertFalse(MediaFile.objects.filter(pk=self.media.pk).exists())
        self.assertFalse(path.exists())

    def test_a_file_a_listing_still_uses_answers_conflict(self):
        listing = make_listing(self.user)
        ListingImage.objects.create(listing=listing, file=self.media, display_order=0, is_primary=True)

        response = self.client.delete(f"{UPLOADS_URL}/{self.media.file_id}")

        self.assertEqual(response.status_code, 409)
        self.assertTrue(MediaFile.objects.filter(pk=self.media.pk).exists())

    def test_a_file_used_as_an_avatar_answers_conflict(self):
        profile = self.user.profile
        profile.avatar_file = self.media
        profile.save(update_fields=["avatar_file"])

        response = self.client.delete(f"{UPLOADS_URL}/{self.media.file_id}")

        self.assertEqual(response.status_code, 409)

    def test_another_accounts_file_is_reported_as_missing(self):
        other = make_media_file(make_user("bob"))

        response = self.client.delete(f"{UPLOADS_URL}/{other.file_id}")

        self.assertEqual(response.status_code, 404)
        self.assertTrue(MediaFile.objects.filter(pk=other.pk).exists())

    def test_anonymous_delete_is_refused(self):
        self.client.force_authenticate(None)

        response = self.client.delete(f"{UPLOADS_URL}/{self.media.file_id}")

        self.assertEqual(response.status_code, 401)


class ListingImageWriteRegressionTests(MediaRootMixin, TestCase):
    def setUp(self):
        self.client = APIClient()
        self.seller = make_user("alice", display_name="Alice A.")
        self.category = make_category("Books")
        self.client.force_authenticate(self.seller)

    def payload(self, **overrides):
        data = {
            "title": "Desk lamp",
            "description": "Barely used",
            "price": "20.00",
            "item_condition": "good",
            "category_id": self.category.category_id,
        }
        data.update(overrides)
        return data

    def test_a_listing_can_be_created_with_an_uploaded_photo(self):
        media = make_media_file(self.seller)

        response = self.client.post(LISTINGS_URL, self.payload(images=[{"file_id": media.file_id}]), format="json")

        self.assertEqual(response.status_code, 201)
        image = response.data["images"][0]
        self.assertEqual(image["file_id"], media.file_id)
        self.assertEqual(image["image_url"], "")
        self.assertIn("/media/uploads/", image["url"])
        self.assertTrue(image["is_primary"])
        self.assertEqual(image["display_order"], 0)

    def test_a_listing_can_still_be_created_with_an_external_link(self):
        response = self.client.post(LISTINGS_URL, self.payload(images=[{"image_url": "https://example.com/a.jpg"}]), format="json")

        self.assertEqual(response.status_code, 201)
        image = response.data["images"][0]
        self.assertIsNone(image["file_id"])
        self.assertEqual(image["image_url"], "https://example.com/a.jpg")
        self.assertEqual(image["url"], "https://example.com/a.jpg")

    def test_uploads_and_links_can_be_mixed_in_one_listing(self):
        media = make_media_file(self.seller)

        response = self.client.post(
            LISTINGS_URL,
            self.payload(images=[{"image_url": "https://example.com/a.jpg"}, {"file_id": media.file_id}]),
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual([image["display_order"] for image in response.data["images"]], [0, 1])
        self.assertEqual([bool(image["file_id"]) for image in response.data["images"]], [False, True])

    def test_display_order_follows_the_array_and_the_first_entry_is_the_cover(self):
        first = make_media_file(self.seller, image_bytes(10, 10))
        second = make_media_file(self.seller, image_bytes(11, 11))

        response = self.client.post(LISTINGS_URL, self.payload(images=[{"file_id": first.file_id}, {"file_id": second.file_id}]), format="json")

        self.assertEqual([image["file_id"] for image in response.data["images"]], [first.file_id, second.file_id])
        self.assertEqual([image["is_primary"] for image in response.data["images"]], [True, False])

    def test_an_explicit_cover_choice_is_honoured(self):
        first = make_media_file(self.seller, image_bytes(10, 10))
        second = make_media_file(self.seller, image_bytes(11, 11))

        response = self.client.post(
            LISTINGS_URL,
            self.payload(images=[{"file_id": first.file_id}, {"file_id": second.file_id, "is_primary": True}]),
            format="json",
        )

        self.assertEqual([image["is_primary"] for image in response.data["images"]], [False, True])

    def test_two_cover_images_are_refused(self):
        first = make_media_file(self.seller, image_bytes(10, 10))
        second = make_media_file(self.seller, image_bytes(11, 11))

        response = self.client.post(
            LISTINGS_URL,
            self.payload(images=[{"file_id": first.file_id, "is_primary": True}, {"file_id": second.file_id, "is_primary": True}]),
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("images", response.data)

    def test_patching_the_array_replaces_the_whole_set(self):
        first = make_media_file(self.seller, image_bytes(10, 10))
        created = self.client.post(LISTINGS_URL, self.payload(images=[{"file_id": first.file_id}]), format="json")
        second = make_media_file(self.seller, image_bytes(11, 11))

        response = self.client.patch(
            f"{LISTINGS_URL}/{created.data['listing_id']}",
            {"images": [{"file_id": second.file_id}, {"file_id": first.file_id}]},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual([image["file_id"] for image in response.data["images"]], [second.file_id, first.file_id])
        self.assertEqual(ListingImage.objects.filter(listing_id=created.data["listing_id"]).count(), 2)

    def test_an_empty_array_clears_the_images(self):
        media = make_media_file(self.seller)
        created = self.client.post(LISTINGS_URL, self.payload(images=[{"file_id": media.file_id}]), format="json")

        response = self.client.patch(f"{LISTINGS_URL}/{created.data['listing_id']}", {"images": []}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["images"], [])
        self.assertTrue(MediaFile.objects.filter(pk=media.pk).exists())

    def test_omitting_the_array_leaves_the_images_alone(self):
        media = make_media_file(self.seller)
        created = self.client.post(LISTINGS_URL, self.payload(images=[{"file_id": media.file_id}]), format="json")

        response = self.client.patch(f"{LISTINGS_URL}/{created.data['listing_id']}", {"title": "Renamed"}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual([image["file_id"] for image in response.data["images"]], [media.file_id])

    def test_another_accounts_file_is_reported_as_an_unknown_id(self):
        stranger = make_media_file(make_user("bob"))

        response = self.client.post(LISTINGS_URL, self.payload(images=[{"file_id": stranger.file_id}]), format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("Unknown image file id", str(response.data["images"]))

    def test_more_than_eight_images_are_refused(self):
        media = [make_media_file(self.seller, image_bytes(10, 10 + index)) for index in range(9)]

        response = self.client.post(LISTINGS_URL, self.payload(images=[{"file_id": item.file_id} for item in media]), format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("at most 8", str(response.data["images"]))

    def test_an_entry_naming_both_sources_is_refused(self):
        media = make_media_file(self.seller)

        response = self.client.post(
            LISTINGS_URL,
            self.payload(images=[{"file_id": media.file_id, "image_url": "https://example.com/a.jpg"}]),
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_an_entry_naming_neither_source_is_refused(self):
        response = self.client.post(LISTINGS_URL, self.payload(images=[{}]), format="json")

        self.assertEqual(response.status_code, 400)

    def test_a_non_list_images_value_is_refused(self):
        response = self.client.post(LISTINGS_URL, self.payload(images={"file_id": 1}), format="json")

        self.assertEqual(response.status_code, 400)

    def test_a_failed_image_set_does_not_leave_a_listing_behind(self):
        stranger = make_media_file(make_user("bob"))

        self.client.post(LISTINGS_URL, self.payload(images=[{"file_id": stranger.file_id}]), format="json")

        self.assertEqual(self.client.get(LISTINGS_URL).data["count"], 0)


class AvatarUploadRegressionTests(MediaRootMixin, TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = make_user("alice", display_name="Alice A.")
        self.client.force_authenticate(self.user)

    def test_an_uploaded_avatar_is_stored_and_reported(self):
        media = make_media_file(self.user)

        response = self.client.patch(ME_URL, {"avatar_file_id": media.file_id}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["profile"]["avatar_file_id"], media.file_id)
        self.assertIn("/media/uploads/", response.data["profile"]["avatar"])
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.avatar_file_id, media.file_id)

    def test_null_clears_the_uploaded_avatar_and_falls_back_to_the_link(self):
        media = make_media_file(self.user)
        self.client.patch(ME_URL, {"avatar_file_id": media.file_id, "avatar_url": "https://example.com/old.png"}, format="json")

        response = self.client.patch(ME_URL, {"avatar_file_id": None}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["profile"]["avatar_file_id"])
        self.assertEqual(response.data["profile"]["avatar"], "https://example.com/old.png")

    def test_another_accounts_file_cannot_become_an_avatar(self):
        stranger = make_media_file(make_user("bob"))

        response = self.client.patch(ME_URL, {"avatar_file_id": stranger.file_id}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("avatar_file_id", response.data)

    def test_choosing_a_new_avatar_releases_the_previous_file(self):
        first = make_media_file(self.user, image_bytes(10, 10))
        second = make_media_file(self.user, image_bytes(11, 11))
        self.client.patch(ME_URL, {"avatar_file_id": first.file_id}, format="json")

        response = self.client.patch(ME_URL, {"avatar_file_id": second.file_id}, format="json")

        self.assertEqual(response.data["profile"]["avatar_file_id"], second.file_id)
        # The old photo is no longer referenced, so the client can clean it up.
        self.assertEqual(self.client.delete(f"{UPLOADS_URL}/{first.file_id}").status_code, 204)

    def test_an_uploaded_avatar_appears_beside_a_listing_seller(self):
        media = make_media_file(self.user)
        self.client.patch(ME_URL, {"avatar_file_id": media.file_id}, format="json")
        make_listing(self.user)

        response = self.client.get(LISTINGS_URL)

        seller = response.data["results"][0]["seller"]
        self.assertIn("/media/uploads/", seller["avatar"])
        self.assertEqual(seller["avatar_url"], "")


class PurgeOrphanUploadsRegressionTests(MediaRootMixin, TestCase):
    def setUp(self):
        self.user = make_user("alice", display_name="Alice A.")

    def purge(self, **options):
        """Run the command with its report captured so the suite stays quiet."""

        from django.core.management import call_command

        call_command("purge_orphan_uploads", stdout=io.StringIO(), **options)

    def test_a_recent_orphan_is_left_alone(self):
        make_media_file(self.user)

        self.purge()

        self.assertEqual(MediaFile.objects.count(), 1)

    def test_an_old_orphan_is_deleted_with_its_bytes(self):
        media = make_media_file(self.user)
        path = Path(media.file.path)
        MediaFile.objects.filter(pk=media.pk).update(created_at=timezone.now() - timedelta(hours=25))

        self.purge()

        self.assertEqual(MediaFile.objects.count(), 0)
        self.assertFalse(path.exists())

    def test_a_referenced_file_is_never_deleted(self):
        media = make_media_file(self.user)
        ListingImage.objects.create(listing=make_listing(self.user), file=media, display_order=0, is_primary=True)

        self.purge(min_age_hours=0)

        self.assertTrue(MediaFile.objects.filter(pk=media.pk).exists())

    def test_a_dry_run_reports_without_deleting(self):
        make_media_file(self.user)

        self.purge(min_age_hours=0, dry_run=True)

        self.assertEqual(MediaFile.objects.count(), 1)
