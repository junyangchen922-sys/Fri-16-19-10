"""Unit tests for the upload serialiser helpers other apps depend on."""

from django.test import RequestFactory, TestCase
from rest_framework import serializers

from uploads.serializers import absolute_media_url, resolve_owned_files

from tests.factories import image_bytes, make_media_file, make_user
from tests.media import MediaRootMixin


class AbsoluteMediaUrlTests(MediaRootMixin, TestCase):
    """The helper every read path uses to turn a stored file into a URL."""

    def setUp(self):
        self.media = make_media_file(make_user("alice"))

    def test_an_empty_field_yields_an_empty_string(self):
        self.assertEqual(absolute_media_url(None), "")

    def test_without_a_request_the_relative_path_is_returned(self):
        self.assertEqual(absolute_media_url(self.media.file), self.media.file.url)

    def test_with_a_request_the_url_is_made_absolute(self):
        request = RequestFactory().get("/api/v1/listings")

        url = absolute_media_url(self.media.file, request)

        self.assertTrue(url.startswith("http://testserver/media/uploads/"))
        self.assertTrue(url.endswith(self.media.file.url))


class ResolveOwnedFilesTests(MediaRootMixin, TestCase):
    """Ownership is resolved once, for listings and avatars alike."""

    def setUp(self):
        self.owner = make_user("alice")

    def test_the_owners_ids_resolve_to_their_rows(self):
        first = make_media_file(self.owner, image_bytes(10, 10))
        second = make_media_file(self.owner, image_bytes(11, 11))

        resolved = resolve_owned_files(self.owner, [first.file_id, second.file_id])

        self.assertEqual(set(resolved), {first.file_id, second.file_id})
        self.assertEqual(resolved[first.file_id], first)

    def test_a_stranger_s_id_is_reported_as_unknown(self):
        stranger = make_media_file(make_user("bob"))

        with self.assertRaises(serializers.ValidationError) as caught:
            resolve_owned_files(self.owner, [stranger.file_id])

        self.assertIn("Unknown image file id", str(caught.exception.detail))

    def test_an_id_that_never_existed_is_reported_the_same_way(self):
        with self.assertRaises(serializers.ValidationError) as caught:
            resolve_owned_files(self.owner, [9999])

        self.assertIn("9999", str(caught.exception.detail))
