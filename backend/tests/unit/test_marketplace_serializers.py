"""Unit tests for the marketplace serializers."""

from django.test import RequestFactory, TestCase
from rest_framework.exceptions import ValidationError

from accounts.models import User
from marketplace.models import Listing
from marketplace.serializers import CategorySerializer, ListingImageSerializer, ListingImageWriteSerializer, ListingSerializer

from tests.factories import make_category, make_image, make_listing, make_user


class ListingSerializerTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.seller = make_user("alice", display_name="Alice A.")
        self.category = make_category()

    def context(self, user=None):
        request = self.factory.get("/api/v1/listings")
        request.user = user or self.seller
        return {"request": request}

    def valid_payload(self, **overrides):
        payload = {
            "title": "Django Book",
            "description": "A useful guide",
            "price": "10.00",
            "item_condition": "good",
            "category_id": self.category.category_id,
        }
        payload.update(overrides)
        return payload

    def test_valid_payload_maps_category_id_to_category(self):
        serializer = ListingSerializer(data=self.valid_payload(), context=self.context())

        self.assertTrue(serializer.is_valid(), serializer.errors)
        listing = serializer.save(seller=self.seller)

        self.assertEqual(listing.category, self.category)
        self.assertEqual(listing.seller, self.seller)

    def test_blank_description_is_rejected(self):
        serializer = ListingSerializer(data=self.valid_payload(description="   "), context=self.context())

        self.assertFalse(serializer.is_valid())
        self.assertIn("description", serializer.errors)

    def test_validate_description_guard_rejects_whitespace_directly(self):
        """DRF trims CharField input before validation, so the explicit guard is
        exercised here to prove whitespace-only descriptions can never be stored."""
        serializer = ListingSerializer(context=self.context())

        with self.assertRaises(ValidationError):
            serializer.validate_description("   ")

    def test_negative_price_is_rejected(self):
        serializer = ListingSerializer(data=self.valid_payload(price="-5.00"), context=self.context())

        self.assertFalse(serializer.is_valid())
        self.assertIn("price", serializer.errors)

    def test_invalid_condition_is_rejected(self):
        serializer = ListingSerializer(data=self.valid_payload(item_condition="mint"), context=self.context())

        self.assertFalse(serializer.is_valid())
        self.assertIn("item_condition", serializer.errors)

    def test_unknown_category_is_rejected(self):
        serializer = ListingSerializer(data=self.valid_payload(category_id=99999), context=self.context())

        self.assertFalse(serializer.is_valid())
        self.assertIn("category_id", serializer.errors)

    def test_category_id_is_required_on_create(self):
        payload = self.valid_payload()
        payload.pop("category_id")
        serializer = ListingSerializer(data=payload, context=self.context())

        self.assertFalse(serializer.is_valid())
        self.assertIn("category_id", serializer.errors)

    def test_seller_block_exposes_only_safe_fields(self):
        listing = make_listing(self.seller, self.category)

        data = ListingSerializer(listing, context=self.context()).data

        self.assertEqual(set(data["seller"]), {"user_id", "username", "display_name", "avatar_url", "avatar", "rating", "review_count"})
        self.assertEqual(data["seller"]["display_name"], "Alice A.")

    def test_seller_display_name_is_blank_without_profile(self):
        seller = make_user("bob")
        listing = make_listing(seller, self.category)

        data = ListingSerializer(listing, context=self.context()).data

        self.assertEqual(data["seller"]["display_name"], "")

    def test_read_only_fields_and_nested_images(self):
        listing = make_listing(self.seller, self.category)
        make_image(listing, url="https://example.com/1.jpg", display_order=0)

        data = ListingSerializer(listing, context=self.context()).data

        self.assertEqual(data["category"], {"category_id": self.category.category_id, "category_name": self.category.category_name})
        self.assertEqual(len(data["images"]), 1)
        self.assertEqual(data["images"][0]["image_url"], "https://example.com/1.jpg")

    def test_is_favourite_is_false_for_anonymous_users(self):
        from django.contrib.auth.models import AnonymousUser

        listing = make_listing(self.seller, self.category)
        listing._is_favourite = True

        data = ListingSerializer(listing, context=self.context(AnonymousUser())).data

        self.assertFalse(data["is_favourite"])

    def test_is_favourite_reflects_annotation(self):
        listing = make_listing(self.seller, self.category)

        self.assertFalse(ListingSerializer(listing, context=self.context()).data["is_favourite"])

        listing._is_favourite = True
        self.assertTrue(ListingSerializer(listing, context=self.context()).data["is_favourite"])

    def test_seller_and_ids_cannot_be_written(self):
        other = make_user("mallory")
        listing = make_listing(self.seller, self.category)
        serializer = ListingSerializer(
            listing,
            data={"seller": other.user_id, "listing_id": 4242, "title": "Renamed"},
            partial=True,
            context=self.context(),
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        updated = serializer.save()

        self.assertEqual(updated.seller, self.seller)
        self.assertEqual(updated.listing_id, listing.listing_id)
        self.assertEqual(updated.title, "Renamed")


class CategoryAndImageSerializerTests(TestCase):
    def setUp(self):
        self.seller = make_user("alice", display_name="Alice A.")
        self.category = make_category()

    def test_category_fields(self):
        category = make_category("Electronics")

        self.assertEqual(CategorySerializer(category).data, {"category_id": category.category_id, "category_name": "Electronics"})

    def test_image_write_serializer_rejects_invalid_url(self):
        serializer = ListingImageWriteSerializer(data={"image_url": "nope", "is_primary": True})

        self.assertFalse(serializer.is_valid())
        self.assertIn("image_url", serializer.errors)

    def test_image_write_serializer_accepts_a_link(self):
        serializer = ListingImageWriteSerializer(data={"image_url": "https://example.com/a.jpg"})

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertFalse(serializer.validated_data["is_primary"])

    def test_image_write_serializer_needs_exactly_one_source(self):
        both = ListingImageWriteSerializer(data={"file_id": 1, "image_url": "https://example.com/a.jpg"})
        neither = ListingImageWriteSerializer(data={})

        self.assertFalse(both.is_valid())
        self.assertFalse(neither.is_valid())

    def test_image_read_serializer_resolves_a_link(self):
        listing = make_listing(self.seller, self.category)
        image = make_image(listing, url="https://example.com/a.jpg")

        data = ListingImageSerializer(image).data

        self.assertEqual(data["url"], "https://example.com/a.jpg")
        self.assertIsNone(data["file_id"])


class ListingStatusSerializerTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.seller = make_user("alice", display_name="Alice A.")
        self.category = make_category()

    def context(self):
        request = self.factory.get("/api/v1/listings")
        request.user = self.seller
        return {"request": request}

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

    def test_a_listing_may_be_created_as_a_draft(self):
        serializer = ListingSerializer(data=self.payload(status="draft"), context=self.context())

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.save(seller=self.seller).status, Listing.Status.DRAFT)

    def test_the_order_owned_statuses_cannot_be_set_by_a_seller(self):
        for status in ["reserved", "sold"]:
            with self.subTest(status=status):
                serializer = ListingSerializer(data=self.payload(status=status), context=self.context())

                self.assertFalse(serializer.is_valid())
                self.assertIn("status", serializer.errors)

    def test_a_listing_the_state_machine_owns_cannot_be_relisted_by_hand(self):
        reserved = make_listing(self.seller, self.category, status=Listing.Status.RESERVED)

        serializer = ListingSerializer(reserved, data={"status": "active"}, partial=True, context=self.context())

        self.assertFalse(serializer.is_valid())
        self.assertIn("status", serializer.errors)

    def test_a_draft_can_be_published(self):
        draft = make_listing(self.seller, self.category, status=Listing.Status.DRAFT)

        serializer = ListingSerializer(draft, data={"status": "active"}, partial=True, context=self.context())

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.save().status, Listing.Status.ACTIVE)

    def test_the_status_is_part_of_the_listing_body(self):
        data = ListingSerializer(make_listing(self.seller, self.category), context=self.context()).data

        self.assertEqual(data["status"], Listing.Status.ACTIVE)

    def test_a_seller_without_reviews_reports_no_rating(self):
        data = ListingSerializer(make_listing(self.seller, self.category), context=self.context()).data

        self.assertIsNone(data["seller"]["rating"])
        self.assertEqual(data["seller"]["review_count"], 0)
