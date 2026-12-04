"""Unit tests for the comment serializer."""

from django.test import TestCase
from rest_framework.exceptions import ValidationError

from interactions.serializers import CommentSerializer

from tests.factories import make_comment, make_listing, make_user


class CommentSerializerTests(TestCase):
    def setUp(self):
        self.seller = make_user("alice", display_name="Alice A.")
        self.buyer = make_user("bob")
        self.listing = make_listing(self.seller)

    def test_content_is_trimmed(self):
        serializer = CommentSerializer(data={"content": "  Still available?  "})

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["content"], "Still available?")

    def test_whitespace_only_content_is_rejected(self):
        serializer = CommentSerializer(data={"content": "    "})

        self.assertFalse(serializer.is_valid())
        self.assertIn("content", serializer.errors)

    def test_empty_content_is_rejected(self):
        serializer = CommentSerializer(data={"content": ""})

        self.assertFalse(serializer.is_valid())
        self.assertIn("content", serializer.errors)

    def test_validate_content_guard_rejects_whitespace_directly(self):
        """DRF trims CharField input before validation, so the explicit guard is
        exercised here to prove whitespace-only content can never be stored."""
        serializer = CommentSerializer()

        with self.assertRaises(ValidationError):
            serializer.validate_content("   ")

    def test_content_longer_than_1000_characters_is_rejected(self):
        serializer = CommentSerializer(data={"content": "x" * 1001})

        self.assertFalse(serializer.is_valid())
        self.assertIn("content", serializer.errors)

    def test_sender_block_exposes_only_safe_fields(self):
        comment = make_comment(self.listing, self.seller)

        data = CommentSerializer(comment).data

        self.assertEqual(set(data), {"comment_id", "sender", "content", "created_at"})
        # The shared author block, so an avatar travels with the comment and no
        # private column such as the email address ever leaks.
        self.assertEqual(set(data["sender"]), {"user_id", "username", "display_name", "avatar_url", "avatar"})
        self.assertEqual(data["sender"]["display_name"], "Alice A.")

    def test_sender_display_name_is_blank_without_profile(self):
        comment = make_comment(self.listing, self.buyer)

        self.assertEqual(CommentSerializer(comment).data["sender"]["display_name"], "")

    def test_sender_cannot_be_written(self):
        serializer = CommentSerializer(data={"content": "Hello", "sender": self.buyer.user_id})

        self.assertTrue(serializer.is_valid(), serializer.errors)
        comment = serializer.save(listing=self.listing, sender=self.seller)

        self.assertEqual(comment.sender, self.seller)
