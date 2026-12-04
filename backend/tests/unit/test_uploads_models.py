"""Unit tests for the media file table, its quota rules and its delete rules."""

from pathlib import Path

from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from marketplace.models import ListingImage
from uploads.models import MediaFile
from uploads.storage import MAX_BYTES_PER_OWNER, MAX_FILES_PER_OWNER, normalise_image

from tests.factories import image_bytes, make_listing, make_media_file, make_user
from tests.media import MediaRootMixin


class MediaFileStorageTests(MediaRootMixin, TestCase):
    def setUp(self):
        self.owner = make_user("alice")

    def test_stored_row_records_the_normalised_metadata(self):
        media = make_media_file(self.owner, name="Holiday Photo.PNG", width=40, height=30)

        self.assertEqual((media.width, media.height), (40, 30))
        self.assertEqual(media.content_type, "image/png")
        self.assertEqual(media.original_name, "Holiday Photo.PNG")
        self.assertEqual(media.byte_size, media.file.size)

    def test_bytes_are_written_under_the_generated_path(self):
        media = make_media_file(self.owner)

        self.assertTrue(Path(media.file.path).exists())
        self.assertTrue(media.file.name.startswith("uploads/"))

    def test_string_representation_prefers_the_original_name(self):
        self.assertEqual(str(make_media_file(self.owner, name="desk.png")), "desk.png")

    def test_string_representation_falls_back_to_the_stored_name(self):
        media = make_media_file(self.owner, name="")

        self.assertEqual(str(media), media.file.name)

    def test_delete_removes_the_stored_bytes_with_the_row(self):
        media = make_media_file(self.owner)
        path = Path(media.file.path)

        media.delete()

        self.assertFalse(path.exists())
        self.assertFalse(MediaFile.objects.filter(pk=media.pk).exists())


class MediaFileDeduplicationTests(MediaRootMixin, TestCase):
    def setUp(self):
        self.owner = make_user("alice")
        self.raw = image_bytes(32, 32)

    def test_existing_for_finds_the_owners_earlier_row(self):
        first = make_media_file(self.owner, self.raw)

        self.assertEqual(MediaFile.existing_for(self.owner, first.checksum), first)

    def test_existing_for_ignores_another_owners_row(self):
        make_media_file(self.owner, self.raw)
        other = make_user("bob")

        self.assertIsNone(MediaFile.existing_for(other, normalise_image(self.raw).checksum))

    def test_two_owners_may_hold_identical_bytes(self):
        first = make_media_file(self.owner, self.raw)
        second = make_media_file(make_user("bob"), self.raw)

        self.assertEqual(first.checksum, second.checksum)
        self.assertNotEqual(first.file.name, second.file.name)

    def test_the_database_refuses_a_duplicate_for_one_owner(self):
        make_media_file(self.owner, self.raw)

        with transaction.atomic(), self.assertRaises(IntegrityError):
            make_media_file(self.owner, self.raw)


class MediaFileQuotaTests(MediaRootMixin, TestCase):
    def setUp(self):
        self.owner = make_user("alice")

    def test_no_error_while_the_account_is_under_the_caps(self):
        make_media_file(self.owner)

        self.assertIsNone(MediaFile.quota_error(self.owner))

    def test_file_count_cap_is_reported(self):
        media = make_media_file(self.owner)
        MediaFile.objects.filter(pk=media.pk).update(byte_size=1)
        # Cloning the row's metadata is enough to reach the cap: the quota is a
        # count over the table, and writing a hundred real images would only
        # make the test slow.
        MediaFile.objects.bulk_create(
            MediaFile(owner=self.owner, file=media.file.name, content_type=media.content_type, byte_size=1, width=1, height=1, checksum=f"{index:064d}")
            for index in range(MAX_FILES_PER_OWNER - 1)
        )

        self.assertIn(str(MAX_FILES_PER_OWNER), MediaFile.quota_error(self.owner))

    def test_byte_total_cap_is_reported(self):
        media = make_media_file(self.owner)
        MediaFile.objects.filter(pk=media.pk).update(byte_size=MAX_BYTES_PER_OWNER)

        self.assertIn("storage limit", MediaFile.quota_error(self.owner))

    def test_another_owners_files_do_not_count_towards_the_quota(self):
        crowded = make_user("bob")
        media = make_media_file(crowded)
        MediaFile.objects.filter(pk=media.pk).update(byte_size=MAX_BYTES_PER_OWNER)

        self.assertIsNone(MediaFile.quota_error(self.owner))


class MediaFileReferenceTests(MediaRootMixin, TestCase):
    def setUp(self):
        self.owner = make_user("alice", display_name="Alice A.")
        self.media = make_media_file(self.owner)

    def test_unreferenced_file_reports_no_references(self):
        self.assertFalse(self.media.is_referenced())

    def test_listing_image_counts_as_a_reference(self):
        listing = make_listing(self.owner)
        ListingImage.objects.create(listing=listing, file=self.media, display_order=0, is_primary=True)

        self.assertTrue(self.media.is_referenced())

    def test_profile_avatar_counts_as_a_reference(self):
        profile = self.owner.profile
        profile.avatar_file = self.media
        profile.save(update_fields=["avatar_file"])

        self.assertTrue(self.media.is_referenced())

    def test_a_referenced_file_cannot_be_deleted_out_from_under_a_listing(self):
        listing = make_listing(self.owner)
        ListingImage.objects.create(listing=listing, file=self.media, display_order=0, is_primary=True)

        with transaction.atomic(), self.assertRaises(ProtectedError):
            self.media.delete()

    def test_deleting_a_file_clears_the_avatar_rather_than_the_profile(self):
        profile = self.owner.profile
        profile.avatar_file = self.media
        profile.save(update_fields=["avatar_file"])

        self.media.delete()
        profile.refresh_from_db()

        self.assertIsNone(profile.avatar_file_id)


class ListingImageSourceTests(MediaRootMixin, TestCase):
    def setUp(self):
        self.owner = make_user("alice")
        self.listing = make_listing(self.owner)

    def test_exactly_one_source_is_required(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            ListingImage.objects.create(listing=self.listing, display_order=0)

    def test_both_sources_at_once_are_rejected(self):
        media = make_media_file(self.owner)

        with transaction.atomic(), self.assertRaises(IntegrityError):
            ListingImage.objects.create(listing=self.listing, file=media, image_url="https://example.com/a.jpg", display_order=0)

    def test_source_url_resolves_an_upload_to_the_media_path(self):
        media = make_media_file(self.owner)
        image = ListingImage.objects.create(listing=self.listing, file=media, display_order=0, is_primary=True)

        self.assertEqual(image.source_url(), media.file.url)
        self.assertTrue(image.source_url().startswith("/media/uploads/"))

    def test_source_url_returns_the_external_link_unchanged(self):
        image = ListingImage.objects.create(listing=self.listing, image_url="https://example.com/a.jpg", display_order=0, is_primary=True)

        self.assertEqual(image.source_url(), "https://example.com/a.jpg")

    def test_string_representation_names_the_listing(self):
        image = ListingImage.objects.create(listing=self.listing, image_url="https://example.com/a.jpg", display_order=0)

        self.assertEqual(str(image), f"Image {image.image_id} of listing {self.listing.listing_id}")


class ProfileAvatarTests(MediaRootMixin, TestCase):
    def setUp(self):
        self.owner = make_user("alice", display_name="Alice A.")

    def test_uploaded_avatar_wins_over_an_external_link(self):
        media = make_media_file(self.owner)
        profile = self.owner.profile
        profile.avatar_url = "https://example.com/old.png"
        profile.avatar_file = media
        profile.save(update_fields=["avatar_url", "avatar_file"])

        self.assertEqual(profile.avatar(), media.file.url)

    def test_external_link_is_used_when_nothing_was_uploaded(self):
        profile = self.owner.profile
        profile.avatar_url = "https://example.com/old.png"
        profile.save(update_fields=["avatar_url"])

        self.assertEqual(profile.avatar(), "https://example.com/old.png")

    def test_an_uploaded_avatar_satisfies_profile_completeness(self):
        profile = self.owner.profile
        profile.avatar_file = make_media_file(self.owner)
        profile.save(update_fields=["avatar_file"])

        self.assertNotIn("avatar_url", profile.missing_fields())
