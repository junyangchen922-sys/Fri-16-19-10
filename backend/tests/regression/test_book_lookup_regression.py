"""ISBN assistance remains optional and avoids repeated external calls."""

import io
import json
from unittest.mock import patch
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from marketplace.book_lookup import BookLookupUnavailable, fetch_book
from marketplace.models import BookLookupCache, Listing
from tests.factories import make_category, make_listing, make_user

LOOKUP_URL = "/api/v1/books/lookup"
BOOK = {
    "isbn": "9780140328721",
    "title": "Fantastic Mr Fox",
    "authors": ["Roald Dahl"],
    "publishers": ["Puffin"],
    "publish_date": "1988",
    "cover_url": "https://covers.openlibrary.org/b/id/1-M.jpg",
    "source_url": "https://openlibrary.org/isbn/9780140328721",
}


class OpenLibraryResponseTests(TestCase):
    @patch("marketplace.book_lookup.urlopen")
    def test_external_response_is_reduced_to_safe_listing_suggestions(self, open_url):
        payload = {f"ISBN:{BOOK['isbn']}": {
            "title": BOOK["title"], "authors": [{"name": "Roald Dahl"}],
            "publishers": [{"name": "Puffin"}], "publish_date": "1988",
            "cover": {"medium": BOOK["cover_url"]},
        }}
        open_url.return_value.__enter__.return_value = io.BytesIO(json.dumps(payload).encode())
        self.assertEqual(fetch_book(BOOK["isbn"]), BOOK)
        request = open_url.call_args.args[0]
        self.assertEqual(request.full_url.split("?")[0], "https://openlibrary.org/api/books")
        self.assertEqual(open_url.call_args.kwargs["timeout"], 3)


class BookLookupRegressionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = make_user("reader")

    def test_lookup_requires_a_session(self):
        self.assertEqual(self.client.get(f"{LOOKUP_URL}?isbn={BOOK['isbn']}").status_code, 401)

    def test_invalid_isbn_is_rejected_before_external_access(self):
        self.client.force_authenticate(self.user)
        with patch("marketplace.book_lookup.fetch_book") as fetch:
            response = self.client.get(f"{LOOKUP_URL}?isbn=not-an-isbn")
        self.assertEqual(response.status_code, 400)
        fetch.assert_not_called()

    @patch("marketplace.book_lookup.fetch_book", return_value=BOOK)
    def test_first_lookup_is_saved_and_second_uses_the_database(self, fetch):
        self.client.force_authenticate(self.user)
        first = self.client.get(f"{LOOKUP_URL}?isbn=978-0140328721")
        second = self.client.get(f"{LOOKUP_URL}?isbn={BOOK['isbn']}")
        self.assertEqual(first.status_code, 200)
        self.assertFalse(first.data["cached"])
        self.assertEqual(second.data["title"], BOOK["title"])
        self.assertTrue(second.data["cached"])
        self.assertEqual(BookLookupCache.objects.count(), 1)
        fetch.assert_called_once_with(BOOK["isbn"])

    @patch("marketplace.book_lookup.fetch_book", side_effect=BookLookupUnavailable())
    def test_outage_returns_stale_cache_or_a_manual_entry_message(self, fetch):
        self.client.force_authenticate(self.user)
        missing = self.client.get(f"{LOOKUP_URL}?isbn={BOOK['isbn']}")
        self.assertEqual(missing.status_code, 503)
        self.assertIn("manually", missing.data["detail"])
        BookLookupCache.objects.create(isbn=BOOK["isbn"], metadata=BOOK)
        BookLookupCache.objects.filter(pk=BOOK["isbn"]).update(fetched_at=timezone.now() - timedelta(days=31))
        cached = self.client.get(f"{LOOKUP_URL}?isbn={BOOK['isbn']}")
        self.assertEqual(cached.status_code, 200)
        self.assertTrue(cached.data["cached"])
        self.assertEqual(fetch.call_count, 2)

    @patch("marketplace.book_lookup.fetch_book", return_value=None)
    def test_unknown_book_does_not_block_normal_listing_creation(self, fetch):
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get(f"{LOOKUP_URL}?isbn={BOOK['isbn']}").status_code, 404)
        category = make_category("Books")
        created = self.client.post("/api/v1/listings", {
            "title": "My book", "description": "Entered manually", "price": "5.00",
            "item_condition": "good", "category_id": category.category_id,
        }, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(Listing.objects.count(), 1)


class OrderOwnedListingRegressionTests(TestCase):
    def test_draft_details_are_visible_only_to_the_seller(self):
        seller = make_user("seller")
        draft = make_listing(seller, make_category("Books"), status=Listing.Status.DRAFT)
        client = APIClient()
        client.force_authenticate(make_user("visitor"))
        self.assertEqual(client.get(f"/api/v1/listings/{draft.listing_id}").status_code, 404)
        client.force_authenticate(seller)
        self.assertEqual(client.get(f"/api/v1/listings/{draft.listing_id}").status_code, 200)

    def test_reserved_listing_cannot_be_changed_by_omitting_status(self):
        seller = make_user("seller")
        listing = make_listing(seller, make_category("Books"), status=Listing.Status.RESERVED)
        client = APIClient()
        client.force_authenticate(seller)
        response = client.patch(f"/api/v1/listings/{listing.listing_id}", {"price": "1.00"}, format="json")
        self.assertEqual(response.status_code, 409)
        listing.refresh_from_db()
        self.assertNotEqual(str(listing.price), "1.00")
