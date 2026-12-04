"""Unit tests for the upload validation, normalisation and path rules."""

import io
import os
from unittest.mock import patch

from django.test import SimpleTestCase
from PIL import GifImagePlugin, Image, PngImagePlugin

from uploads.storage import (
    MAX_SOURCE_DIMENSION,
    MAX_STORED_LONG_EDGE,
    MAX_UPLOAD_BYTES,
    ImageRejected,
    _to_encodable_mode,
    checksum_for,
    media_upload_path,
    normalise_image,
)

from tests.factories import image_bytes


class MediaUploadPathTests(SimpleTestCase):
    """The stored name is generated, never taken from the client."""

    class Stub:
        content_type = "image/jpeg"

    def test_path_is_bucketed_by_year_and_month(self):
        path = media_upload_path(self.Stub(), "whatever.png")

        self.assertRegex(path, r"^uploads/\d{4}/\d{2}/[0-9a-f]{32}\.jpg$")

    def test_client_filename_is_ignored(self):
        path = media_upload_path(self.Stub(), "../../etc/passwd")

        self.assertNotIn("passwd", path)
        self.assertNotIn("..", path)

    def test_two_uploads_never_share_a_name(self):
        first = media_upload_path(self.Stub(), "a.jpg")
        second = media_upload_path(self.Stub(), "a.jpg")

        self.assertNotEqual(first, second)

    def test_extension_follows_the_detected_content_type(self):
        stub = self.Stub()
        stub.content_type = "image/webp"

        self.assertTrue(media_upload_path(stub, "a.jpg").endswith(".webp"))

    def test_unknown_content_type_falls_back_to_a_neutral_extension(self):
        stub = self.Stub()
        stub.content_type = "application/octet-stream"

        self.assertTrue(media_upload_path(stub, "a.jpg").endswith(".bin"))


class NormaliseImageRejectionTests(SimpleTestCase):
    """Everything the endpoint refuses, refused in the layer that decides it."""

    def test_empty_payload_is_rejected(self):
        with self.assertRaises(ImageRejected):
            normalise_image(b"")

    def test_payload_over_the_size_cap_is_rejected_before_decoding(self):
        # A PNG signature followed by noise: the size check has to fire first,
        # because these bytes would never survive a decode.
        oversized = b"\x89PNG\r\n\x1a\n" + os.urandom(MAX_UPLOAD_BYTES)

        with self.assertRaises(ImageRejected) as caught:
            normalise_image(oversized)

        self.assertIn("5 MB", str(caught.exception))

    def test_text_renamed_as_an_image_is_rejected(self):
        with self.assertRaises(ImageRejected) as caught:
            normalise_image(b"this is not an image, it just ends in .png")

        self.assertIn("not a readable", str(caught.exception))

    def test_svg_is_rejected(self):
        svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'

        with self.assertRaises(ImageRejected) as caught:
            normalise_image(svg)

        self.assertIn("SVG", str(caught.exception))

    def test_xml_declaration_before_the_svg_tag_is_still_rejected(self):
        svg = b'<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg"/>'

        with self.assertRaises(ImageRejected):
            normalise_image(svg)

    def test_readable_but_unsupported_format_is_rejected(self):
        with self.assertRaises(ImageRejected) as caught:
            normalise_image(image_bytes(fmt="GIF"))

        self.assertIn("JPEG, PNG or WebP", str(caught.exception))

    def test_unsupported_codec_never_parses_the_upload(self):
        raw = image_bytes(fmt="GIF")
        with patch.object(GifImagePlugin.GifImageFile, "_open") as unsupported_decoder:
            with self.assertRaises(ImageRejected):
                normalise_image(raw)
        unsupported_decoder.assert_not_called()

    def test_excessive_dimensions_are_rejected_before_pixel_decoding(self):
        buffer = io.BytesIO()
        Image.new("L", (MAX_SOURCE_DIMENSION + 1, 4)).save(buffer, format="PNG")
        with patch.object(PngImagePlugin.PngImageFile, "load") as decode_pixels:
            with self.assertRaisesRegex(ImageRejected, "8000px"):
                normalise_image(buffer.getvalue())
        decode_pixels.assert_not_called()

    def test_image_larger_than_the_dimension_cap_is_rejected(self):
        buffer = io.BytesIO()
        # One very long thin strip stays small on disk while breaking the cap,
        # so the test does not need a multi-megabyte fixture.
        Image.new("L", (MAX_SOURCE_DIMENSION + 1, 4)).save(buffer, format="PNG")

        with self.assertRaises(ImageRejected) as caught:
            normalise_image(buffer.getvalue())

        self.assertIn("8000px", str(caught.exception))


class NormaliseImageOutputTests(SimpleTestCase):
    """What the accepted bytes turn into."""

    def test_supported_formats_keep_their_type(self):
        for fmt, content_type in (("PNG", "image/png"), ("JPEG", "image/jpeg"), ("WEBP", "image/webp")):
            with self.subTest(fmt=fmt):
                self.assertEqual(normalise_image(image_bytes(fmt=fmt)).content_type, content_type)

    def test_small_image_keeps_its_dimensions(self):
        normalised = normalise_image(image_bytes(40, 30))

        self.assertEqual((normalised.width, normalised.height), (40, 30))

    def test_long_edge_is_capped_and_the_aspect_ratio_is_kept(self):
        normalised = normalise_image(image_bytes(3200, 1600))

        self.assertEqual(normalised.width, MAX_STORED_LONG_EDGE)
        self.assertEqual(normalised.height, MAX_STORED_LONG_EDGE // 2)

    def test_reported_byte_size_matches_the_stored_content(self):
        normalised = normalise_image(image_bytes(64, 64))

        self.assertEqual(normalised.byte_size, len(normalised.content))

    def test_stored_content_is_a_decodable_image_of_the_reported_size(self):
        normalised = normalise_image(image_bytes(50, 20, fmt="JPEG"))

        with Image.open(io.BytesIO(normalised.content)) as stored:
            self.assertEqual(stored.size, (50, 20))
            self.assertEqual(stored.format, "JPEG")

    def test_exif_is_not_carried_into_the_stored_bytes(self):
        raw = image_bytes(40, 30, fmt="JPEG", orientation=1)
        with Image.open(io.BytesIO(raw)) as source:
            self.assertTrue(dict(source.getexif()))

        normalised = normalise_image(raw)

        with Image.open(io.BytesIO(normalised.content)) as stored:
            self.assertFalse(dict(stored.getexif()))

    def test_exif_orientation_is_applied_before_the_tag_is_dropped(self):
        # Orientation 6 means "rotate 90 degrees", so a landscape source has to
        # come back as a portrait image with no tag left to interpret.
        normalised = normalise_image(image_bytes(40, 30, fmt="JPEG", orientation=6))

        self.assertEqual((normalised.width, normalised.height), (30, 40))

    def test_cmyk_jpeg_is_converted_to_a_writable_mode(self):
        # A print-ready photo decodes to CMYK, which the JPEG encoder refuses to
        # write back, so the conversion step is what keeps the upload working.
        buffer = io.BytesIO()
        Image.new("CMYK", (20, 20), (10, 20, 30, 40)).save(buffer, format="JPEG")

        normalised = normalise_image(buffer.getvalue())

        self.assertEqual(normalised.content_type, "image/jpeg")
        with Image.open(io.BytesIO(normalised.content)) as stored:
            self.assertEqual(stored.mode, "RGB")


class EncodableModeTests(SimpleTestCase):
    """The colour-mode guard, checked directly for the formats a real upload cannot reach.

    A JPEG decodes to RGB, L or CMYK and a WebP to RGB or RGBA, so the WebP arm
    of the guard cannot be reached through :func:`normalise_image` today. It
    still has to hold, because a future Pillow release deciding to hand back a
    palette WebP would otherwise break every WebP upload.
    """

    def test_grayscale_is_converted_before_a_webp_encode(self):
        converted = _to_encodable_mode(Image.new("L", (8, 8)), "WEBP")

        self.assertEqual(converted.mode, "RGB")

    def test_transparency_is_kept_for_a_webp_encode(self):
        converted = _to_encodable_mode(Image.new("LA", (8, 8)), "WEBP")

        self.assertEqual(converted.mode, "RGBA")

    def test_a_mode_the_encoder_accepts_is_left_alone(self):
        source = Image.new("RGB", (8, 8))

        self.assertIs(_to_encodable_mode(source, "WEBP"), source)


class ChecksumTests(SimpleTestCase):
    """The digest is taken from the upload, not from the re-encoded result."""

    def test_checksum_is_stable_for_identical_bytes(self):
        raw = image_bytes(24, 24)

        self.assertEqual(checksum_for(raw), checksum_for(bytes(raw)))

    def test_checksum_differs_for_different_bytes(self):
        self.assertNotEqual(checksum_for(image_bytes(24, 24)), checksum_for(image_bytes(24, 25)))

    def test_checksum_is_a_hex_sha256(self):
        self.assertRegex(checksum_for(b"abc"), r"^[0-9a-f]{64}$")

    def test_normalised_checksum_describes_the_uploaded_bytes(self):
        raw = image_bytes(30, 30, fmt="JPEG")

        normalised = normalise_image(raw)

        self.assertEqual(normalised.checksum, checksum_for(raw))
        self.assertNotEqual(normalised.checksum, checksum_for(normalised.content))
