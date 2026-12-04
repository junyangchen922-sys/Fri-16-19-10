from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIClient
from tests.factories import make_user, make_listing, make_category


class PriceOrderingTests(TestCase):
    def setUp(self):
        self.user = make_user("price_seller")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_prices_are_sorted_before_pagination_with_stable_ties(self):
        # The cheapest listing is the oldest, outside the default first page.
        listings = [make_listing(self.user, price=str(i // 2)) for i in range(25)]
        expected = sorted(listings, key=lambda item: (Decimal(item.price), item.pk))
        first = self.client.get("/api/v1/listings", {"ordering": "price"})
        second = self.client.get(first.data["next"])
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(len(first.data["results"]), 20)
        self.assertEqual(len(second.data["results"]), 5)
        self.assertIn("ordering=price", first.data["next"])
        self.assertEqual([row["listing_id"] for row in first.data["results"] + second.data["results"]],
                         [item.pk for item in expected])

    def test_price_ordering_respects_search_category_and_active_status(self):
        books = make_category("Books")
        other = make_category("Other")
        high = make_listing(self.user, books, title="Guide expensive", price="20")
        low = make_listing(self.user, books, title="Guide cheap", price="2")
        make_listing(self.user, other, title="Guide wrong category", price="0")
        make_listing(self.user, books, title="Unrelated", price="0")
        for status in ("draft", "reserved", "sold"):
            make_listing(self.user, books, title="Guide hidden", price="0", status=status)
        response = self.client.get("/api/v1/listings", {"q": " GUIDE ", "category": books.pk, "ordering": "price"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["listing_id"] for row in response.data["results"]], [low.pk, high.pk])

    def test_default_order_stays_newest_first(self):
        old = make_listing(self.user, price="1")
        new = make_listing(self.user, price="100")
        response = self.client.get("/api/v1/listings")
        self.assertEqual([row["listing_id"] for row in response.data["results"]], [new.pk, old.pk])

    def test_invalid_ordering_is_rejected(self):
        response = self.client.get("/api/v1/listings", {"ordering": "seller__email"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("ordering", response.data)
