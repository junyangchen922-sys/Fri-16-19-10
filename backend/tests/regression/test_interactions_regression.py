"""Regression tests for comments, favourites and the saved-items collection."""

from django.test import TestCase
from rest_framework.test import APIClient

from interactions.models import Comment, Favourite

from tests.factories import make_category, make_comment, make_favourite, make_listing, make_user


class CommentRegressionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.seller = make_user("alice", display_name="Alice A.")
        self.buyer = make_user("bob")
        self.listing = make_listing(self.seller, make_category())
        self.url = f"/api/v1/listings/{self.listing.listing_id}/comments"
        self.client.force_authenticate(self.buyer)

    def test_comment_can_be_posted_and_listed(self):
        created = self.client.post(self.url, {"content": "  Is this still available?  "}, format="json")

        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["content"], "Is this still available?")
        self.assertEqual(created.data["sender"]["username"], "bob")

        listed = self.client.get(self.url)
        self.assertEqual(listed.data["count"], 1)
        self.assertEqual(listed.data["results"][0]["comment_id"], created.data["comment_id"])

    def test_comments_are_listed_oldest_first(self):
        make_comment(self.listing, self.buyer, content="First")
        make_comment(self.listing, self.seller, content="Second")

        response = self.client.get(self.url)

        self.assertEqual([c["content"] for c in response.data["results"]], ["First", "Second"])

    def test_comments_are_scoped_to_their_listing(self):
        other_listing = make_listing(self.seller, self.listing.category, title="Other")
        make_comment(other_listing, self.buyer, content="Other thread")
        make_comment(self.listing, self.buyer, content="This thread")

        response = self.client.get(self.url)

        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["content"], "This thread")

    def test_blank_comment_is_rejected(self):
        response = self.client.post(self.url, {"content": "   "}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("content", response.data)
        self.assertEqual(Comment.objects.count(), 0)

    def test_comment_on_missing_listing_returns_404(self):
        response = self.client.post("/api/v1/listings/999999/comments", {"content": "Hello"}, format="json")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(Comment.objects.count(), 0)

    def test_comments_survive_and_cascade_with_the_listing(self):
        make_comment(self.listing, self.buyer)

        self.listing.delete()

        self.assertEqual(Comment.objects.count(), 0)


class FavouriteRegressionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.seller = make_user("alice")
        self.buyer = make_user("bob")
        self.listing = make_listing(self.seller, make_category())
        self.url = f"/api/v1/listings/{self.listing.listing_id}/favourite"
        self.client.force_authenticate(self.buyer)

    def test_favourite_is_idempotent(self):
        first = self.client.post(self.url)
        second = self.client.post(self.url)

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertTrue(first.data["favourited"])
        self.assertEqual(first.data["favourite_id"], second.data["favourite_id"])
        self.assertEqual(Favourite.objects.filter(user=self.buyer, listing=self.listing).count(), 1)

    def test_unfavourite_is_idempotent(self):
        self.client.post(self.url)

        first = self.client.delete(self.url)
        second = self.client.delete(self.url)

        self.assertEqual(first.status_code, 204)
        self.assertEqual(second.status_code, 204)
        self.assertFalse(Favourite.objects.filter(user=self.buyer).exists())

    def test_favourite_on_missing_listing_returns_404(self):
        self.assertEqual(self.client.post("/api/v1/listings/999999/favourite").status_code, 404)

    def test_favourites_are_per_user(self):
        self.client.post(self.url)
        self.client.force_authenticate(self.seller)

        self.assertEqual(self.client.get("/api/v1/me/favourites").data["count"], 0)

    def test_is_favourite_flag_follows_the_toggle(self):
        listings_url = "/api/v1/listings"

        self.assertFalse(self.client.get(listings_url).data["results"][0]["is_favourite"])

        self.client.post(self.url)
        self.assertTrue(self.client.get(listings_url).data["results"][0]["is_favourite"])
        self.assertTrue(self.client.get(f"{listings_url}/{self.listing.listing_id}").data["is_favourite"])

        self.client.delete(self.url)
        self.assertFalse(self.client.get(listings_url).data["results"][0]["is_favourite"])

    def test_saved_items_collection(self):
        other = make_listing(self.seller, self.listing.category, title="Not saved")
        make_favourite(self.buyer, self.listing)

        response = self.client.get("/api/v1/me/favourites")

        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["listing_id"], self.listing.listing_id)
        self.assertTrue(response.data["results"][0]["is_favourite"])
        self.assertNotIn(other.listing_id, [r["listing_id"] for r in response.data["results"]])

    def test_deleting_a_listing_removes_it_from_saved_items(self):
        make_favourite(self.buyer, self.listing)

        self.client.force_authenticate(self.seller)
        self.client.delete(f"/api/v1/listings/{self.listing.listing_id}")
        self.client.force_authenticate(self.buyer)

        self.assertEqual(self.client.get("/api/v1/me/favourites").data["count"], 0)
