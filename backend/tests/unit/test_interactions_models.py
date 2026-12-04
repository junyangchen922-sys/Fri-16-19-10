"""Unit tests for comment and favourite models."""

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from interactions.models import Comment, Favourite

from tests.factories import make_comment, make_favourite, make_listing, make_user


class CommentTests(TestCase):
    def setUp(self):
        self.seller = make_user("alice")
        self.buyer = make_user("bob")
        self.listing = make_listing(self.seller)

    def test_comments_are_ordered_oldest_first(self):
        first = make_comment(self.listing, self.buyer, content="First")
        second = make_comment(self.listing, self.seller, content="Second")

        self.assertEqual([c.comment_id for c in self.listing.comments.all()], [first.comment_id, second.comment_id])

    def test_sender_is_protected(self):
        make_comment(self.listing, self.buyer)

        with transaction.atomic(), self.assertRaises(ProtectedError):
            self.buyer.delete()

    def test_blank_content_fails_validation(self):
        comment = Comment(listing=self.listing, sender=self.buyer, content="")
        with self.assertRaises(ValidationError) as ctx:
            comment.full_clean()

        self.assertIn("content", ctx.exception.message_dict)

    def test_content_longer_than_1000_characters_fails_validation(self):
        comment = Comment(listing=self.listing, sender=self.buyer, content="x" * 1001)
        with self.assertRaises(ValidationError) as ctx:
            comment.full_clean()

        self.assertIn("content", ctx.exception.message_dict)

    def test_content_of_exactly_1000_characters_is_valid(self):
        comment = Comment(listing=self.listing, sender=self.buyer, content="x" * 1000)

        comment.full_clean()
        comment.save()

        self.assertEqual(Comment.objects.count(), 1)


class FavouriteTests(TestCase):
    def setUp(self):
        self.user = make_user("alice")
        self.listing = make_listing(make_user("bob"))

    def test_user_listing_pair_is_unique(self):
        make_favourite(self.user, self.listing)
        with transaction.atomic(), self.assertRaises(IntegrityError):
            Favourite.objects.create(user=self.user, listing=self.listing)

    def test_two_users_can_favourite_the_same_listing(self):
        other = make_user("carol")
        make_favourite(self.user, self.listing)
        make_favourite(other, self.listing)

        self.assertEqual(self.listing.favourited_by.count(), 2)

    def test_deleting_user_cascades_favourites(self):
        make_favourite(self.user, self.listing)

        self.user.delete()

        self.assertEqual(Favourite.objects.count(), 0)
