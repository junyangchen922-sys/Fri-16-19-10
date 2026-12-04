"""Regression guards against N+1 query growth on the list endpoints."""

from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.db import connection
from rest_framework.test import APIClient

from tests.factories import make_category, make_comment, make_favourite, make_image, make_listing, make_user


class QueryCountRegressionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.viewer = make_user("viewer", display_name="Viewer")
        self.category = make_category()
        self.client.force_authenticate(self.viewer)
        self.seeded = 0

    def seed_listings(self, count):
        listings = []
        for _ in range(count):
            index = self.seeded
            self.seeded += 1
            seller = make_user(f"seller{index}", display_name=f"Seller {index}")
            listing = make_listing(seller, self.category, title=f"Item {index}")
            make_image(listing, url=f"https://example.com/{index}.jpg", display_order=0)
            make_favourite(self.viewer, listing)
            listings.append(listing)
        return listings

    def count_queries(self, url):
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
        return len(ctx.captured_queries)

    def test_listing_list_query_count_is_independent_of_result_size(self):
        self.seed_listings(1)
        baseline = self.count_queries("/api/v1/listings")

        self.seed_listings(5)
        scaled = self.count_queries("/api/v1/listings")

        self.assertEqual(baseline, scaled, "listing list grew queries with result size (N+1 regression)")
        self.assertLessEqual(scaled, 4)

    def test_saved_items_query_count_is_independent_of_result_size(self):
        self.seed_listings(1)
        baseline = self.count_queries("/api/v1/me/favourites")

        self.seed_listings(5)
        scaled = self.count_queries("/api/v1/me/favourites")

        self.assertEqual(baseline, scaled)
        self.assertLessEqual(scaled, 4)

    def test_my_listings_query_count_is_independent_of_result_size(self):
        for index in range(2):
            make_listing(self.viewer, self.category, title=f"Mine {index}")
        baseline = self.count_queries("/api/v1/me/listings")

        for index in range(5):
            make_listing(self.viewer, self.category, title=f"More {index}")
        scaled = self.count_queries("/api/v1/me/listings")

        self.assertEqual(baseline, scaled)

    def test_comment_list_query_count_is_independent_of_result_size(self):
        listing = make_listing(self.viewer, self.category)
        url = f"/api/v1/listings/{listing.listing_id}/comments"
        make_comment(listing, make_user("commenter0", display_name="C0"))
        baseline = self.count_queries(url)

        for index in range(1, 5):
            make_comment(listing, make_user(f"commenter{index}", display_name=f"C{index}"))
        scaled = self.count_queries(url)

        self.assertEqual(baseline, scaled)
        self.assertLessEqual(scaled, 3)

    def test_listing_detail_uses_a_bounded_number_of_queries(self):
        listing = self.seed_listings(1)[0]

        self.assertLessEqual(self.count_queries(f"/api/v1/listings/{listing.listing_id}"), 3)
