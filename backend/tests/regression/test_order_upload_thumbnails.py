"""An uploaded listing cover must remain visible throughout the order flow."""
from urllib.parse import urlsplit

from django.test import TestCase
from rest_framework.test import APIClient

from orders.serializers import listing_summary
from tests.factories import make_address, make_image, make_listing, make_upload_image, make_user
from tests.media import MediaRootMixin


class OrderUploadThumbnailRegressionTests(MediaRootMixin, TestCase):
    def setUp(self):
        self.seller = make_user("thumbnail_seller")
        self.buyer = make_user("thumbnail_buyer")
        self.listing = make_listing(self.seller)
        make_image(self.listing, url="https://example.com/secondary.jpg", display_order=0, is_primary=False)
        self.cover = make_upload_image(self.listing, display_order=1, is_primary=True)
        self.address = make_address(self.buyer)
        self.buyer_client = APIClient()
        self.buyer_client.force_authenticate(self.buyer)
        self.seller_client = APIClient()
        self.seller_client.force_authenticate(self.seller)

    def assert_cover(self, payload):
        self.assertEqual(urlsplit(payload["listing"]["image_url"]).path, self.cover.file.file.url)

    def place(self):
        response = self.buyer_client.post("/api/v1/orders", {"listing_id": self.listing.pk, "address_id": self.address.pk}, format="json", secure=True)
        self.assertEqual(response.status_code, 201)
        self.assert_cover(response.data)
        return response.data["order_id"]

    def test_create_detail_and_both_collections_resolve_uploaded_cover(self):
        order_id = self.place()
        self.assert_cover(self.buyer_client.get(f"/api/v1/orders/{order_id}", secure=True).data)
        purchased = self.buyer_client.get("/api/v1/me/purchases", secure=True).data["results"][0]
        sold = self.seller_client.get("/api/v1/me/sales", secure=True).data["results"][0]
        self.assert_cover(purchased)
        self.assert_cover(sold)
        self.assertTrue(purchased["listing"]["image_url"].startswith("https://testserver/media/"))

    def test_uploaded_cover_survives_payment_shipping_receipt_and_review(self):
        order_id = self.place()
        for client, action in ((self.buyer_client, "pay"), (self.seller_client, "ship"), (self.buyer_client, "confirm")):
            response = client.post(f"/api/v1/orders/{order_id}/transitions", {"action": action}, format="json", secure=True)
            self.assertEqual(response.status_code, 200)
            self.assert_cover(response.data)
        response = self.buyer_client.post(f"/api/v1/orders/{order_id}/review", {"rating": 5, "comment": "Test purchase"}, format="json", secure=True)
        self.assertEqual(response.status_code, 201)
        self.assert_cover(response.data)

    def test_uploaded_first_image_is_used_when_no_cover_is_marked(self):
        other_listing = make_listing(self.seller, title="Unmarked uploaded cover")
        image = make_upload_image(other_listing, media=self.cover.file, display_order=0, is_primary=False)
        self.assertEqual(listing_summary(other_listing)["image_url"], image.file.file.url)
