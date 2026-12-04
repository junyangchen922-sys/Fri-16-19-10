"""Regression tests for the listing CRUD, search and pagination contract."""

from django.test import TestCase
from rest_framework.test import APIClient

from marketplace.models import Listing

from tests.factories import make_category, make_image, make_listing, make_user

LISTINGS_URL = "/api/v1/listings"


class ListingLifecycleRegressionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.seller = make_user("alice", display_name="Alice A.")
        self.category = make_category("Books")
        self.client.force_authenticate(self.seller)

    def payload(self, **overrides):
        data = {
            "title": "Django Book",
            "description": "A useful guide",
            "price": "10.00",
            "item_condition": "good",
            "category_id": self.category.category_id,
        }
        data.update(overrides)
        return data

    def test_create_read_update_delete_round_trip(self):
        created = self.client.post(LISTINGS_URL, self.payload(), format="json")
        self.assertEqual(created.status_code, 201)
        listing_id = created.data["listing_id"]
        self.assertEqual(created.data["seller"]["username"], "alice")
        self.assertEqual(created.data["category"]["category_name"], "Books")
        self.assertFalse(created.data["is_favourite"])

        detail = self.client.get(f"{LISTINGS_URL}/{listing_id}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["title"], "Django Book")

        patched = self.client.patch(f"{LISTINGS_URL}/{listing_id}", {"title": "Django Book 2e", "price": "12.50"}, format="json")
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.data["title"], "Django Book 2e")
        self.assertEqual(patched.data["price"], "12.50")

        deleted = self.client.delete(f"{LISTINGS_URL}/{listing_id}")
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(Listing.objects.filter(listing_id=listing_id).exists())
        self.assertEqual(self.client.get(f"{LISTINGS_URL}/{listing_id}").status_code, 404)

    def test_seller_is_taken_from_the_session_not_the_payload(self):
        other = make_user("mallory")

        created = self.client.post(LISTINGS_URL, self.payload(seller=other.user_id), format="json")

        self.assertEqual(created.status_code, 201)
        self.assertEqual(Listing.objects.get(listing_id=created.data["listing_id"]).seller, self.seller)

    def test_validation_errors_are_field_scoped(self):
        cases = {
            "description": self.payload(description="   "),
            "price": self.payload(price="-1.00"),
            "item_condition": self.payload(item_condition="mint"),
            "category_id": self.payload(category_id=99999),
            "title": self.payload(title=""),
        }

        for field, payload in cases.items():
            with self.subTest(field=field):
                response = self.client.post(LISTINGS_URL, payload, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.data)
        self.assertEqual(Listing.objects.count(), 0)

    def test_missing_listing_returns_404(self):
        self.assertEqual(self.client.get(f"{LISTINGS_URL}/999999").status_code, 404)
        self.assertEqual(self.client.patch(f"{LISTINGS_URL}/999999", {"title": "x"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(f"{LISTINGS_URL}/999999").status_code, 404)

    def test_images_are_returned_in_display_order(self):
        listing = make_listing(self.seller, self.category)
        make_image(listing, url="https://example.com/2.jpg", display_order=2, is_primary=False)
        make_image(listing, url="https://example.com/1.jpg", display_order=1, is_primary=True)

        response = self.client.get(f"{LISTINGS_URL}/{listing.listing_id}")

        self.assertEqual([i["image_url"] for i in response.data["images"]], ["https://example.com/1.jpg", "https://example.com/2.jpg"])


class TrailingSlashRegressionTests(TestCase):
    """Both spellings of a route reach the same view with the same payload."""

    def setUp(self):
        self.client = APIClient()
        self.seller = make_user("alice")
        self.listing = make_listing(self.seller, make_category())
        self.client.force_authenticate(self.seller)

    def test_collection_and_detail_answer_with_or_without_the_slash(self):
        without_slash = self.client.get(LISTINGS_URL)
        with_slash = self.client.get(f"{LISTINGS_URL}/")

        self.assertEqual(with_slash.status_code, 200)
        self.assertEqual(with_slash.data, without_slash.data)

        detail = self.client.get(f"{LISTINGS_URL}/{self.listing.listing_id}/")

        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["listing_id"], self.listing.listing_id)

    def test_query_string_survives_the_slash(self):
        response = self.client.get(f"{LISTINGS_URL}/?q=django")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)


class ListingOwnershipRegressionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.seller = make_user("alice")
        self.intruder = make_user("mallory")
        self.listing = make_listing(self.seller, make_category())

    def test_non_owner_cannot_update_or_delete(self):
        self.client.force_authenticate(self.intruder)

        patched = self.client.patch(f"{LISTINGS_URL}/{self.listing.listing_id}", {"title": "Hijacked"}, format="json")
        deleted = self.client.delete(f"{LISTINGS_URL}/{self.listing.listing_id}")

        self.assertEqual(patched.status_code, 403)
        self.assertEqual(deleted.status_code, 403)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.title, "Django Book")

    def test_non_owner_can_still_read(self):
        self.client.force_authenticate(self.intruder)

        self.assertEqual(self.client.get(f"{LISTINGS_URL}/{self.listing.listing_id}").status_code, 200)

    def test_put_also_requires_ownership(self):
        self.client.force_authenticate(self.intruder)

        response = self.client.put(
            f"{LISTINGS_URL}/{self.listing.listing_id}",
            {"title": "Hijacked", "description": "d", "price": "1.00", "item_condition": "good", "category_id": self.listing.category_id},
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_my_listings_only_returns_own_listings(self):
        make_listing(self.intruder, self.listing.category, title="Intruder item")
        self.client.force_authenticate(self.seller)

        response = self.client.get("/api/v1/me/listings")

        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["title"], "Django Book")

    def test_my_listings_rejects_a_status_outside_the_choices(self):
        self.client.force_authenticate(self.seller)

        response = self.client.get("/api/v1/me/listings", {"status": "posted"})

        self.assertEqual(response.status_code, 400)
        self.assertIn("status", response.data)


class ListingSearchRegressionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.seller = make_user("alice")
        self.books = make_category("Books")
        self.electronics = make_category("Electronics")
        self.book = make_listing(self.seller, self.books, title="Django Book")
        self.headphones = make_listing(self.seller, self.electronics, title="Wireless Headphones")
        self.client.force_authenticate(self.seller)

    def test_results_are_newest_first(self):
        response = self.client.get(LISTINGS_URL)

        self.assertEqual([r["title"] for r in response.data["results"]], ["Wireless Headphones", "Django Book"])

    def test_title_search_is_case_insensitive_containment(self):
        response = self.client.get(LISTINGS_URL, {"q": "django"})

        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["title"], "Django Book")

    def test_search_only_matches_titles(self):
        response = self.client.get(LISTINGS_URL, {"q": "useful guide"})

        self.assertEqual(response.data["count"], 0)

    def test_blank_search_returns_everything(self):
        response = self.client.get(LISTINGS_URL, {"q": "   "})

        self.assertEqual(response.data["count"], 2)

    def test_category_filter(self):
        response = self.client.get(LISTINGS_URL, {"category": self.electronics.category_id})

        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["title"], "Wireless Headphones")

    def test_search_and_category_filters_combine(self):
        response = self.client.get(LISTINGS_URL, {"q": "django", "category": self.electronics.category_id})

        self.assertEqual(response.data["count"], 0)

    def test_non_numeric_category_filter_returns_400(self):
        response = self.client.get(LISTINGS_URL, {"category": "books"})

        self.assertEqual(response.status_code, 400)
        self.assertIn("category", response.data)


class ListingPaginationRegressionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.seller = make_user("alice")
        self.category = make_category()
        Listing.objects.bulk_create(
            [
                Listing(seller=self.seller, category=self.category, title=f"Item {i:03d}", description="d", price="1.00", item_condition="good")
                for i in range(105)
            ]
        )
        self.client.force_authenticate(self.seller)

    def test_default_page_size_and_envelope(self):
        response = self.client.get(LISTINGS_URL)

        self.assertEqual(set(response.data), {"count", "next", "previous", "results"})
        self.assertEqual(response.data["count"], 105)
        self.assertEqual(len(response.data["results"]), 20)
        self.assertIsNotNone(response.data["next"])
        self.assertIsNone(response.data["previous"])

    def test_second_page_links_back(self):
        response = self.client.get(LISTINGS_URL, {"page": 2})

        self.assertIsNotNone(response.data["previous"])
        self.assertEqual(len(response.data["results"]), 20)

    def test_page_size_override_is_capped_at_100(self):
        self.assertEqual(len(self.client.get(LISTINGS_URL, {"page_size": 5}).data["results"]), 5)
        self.assertEqual(len(self.client.get(LISTINGS_URL, {"page_size": 1000}).data["results"]), 100)

    def test_out_of_range_page_returns_404(self):
        self.assertEqual(self.client.get(LISTINGS_URL, {"page": 99}).status_code, 404)

    def test_categories_endpoint_is_not_paginated(self):
        response = self.client.get("/api/v1/categories")

        self.assertIsInstance(response.data, list)
        self.assertEqual([c["category_name"] for c in response.data], ["Books"])
