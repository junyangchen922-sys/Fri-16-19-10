"""Unit tests for the order serializers."""

from django.test import TestCase

from orders.models import Order
from orders.serializers import (
    OrderCreateSerializer,
    OrderReviewSerializer,
    OrderSerializer,
    OrderTransitionSerializer,
    listing_summary,
)

from tests.factories import make_address, make_category, make_image, make_listing, make_order, make_user


class OrderSerializerTests(TestCase):
    def setUp(self):
        self.seller = make_user("alice", display_name="Alice A.")
        self.buyer = make_user("bob", display_name="Bob B.")
        self.listing = make_listing(self.seller, make_category(), price="49.99")
        make_image(self.listing, url="https://example.com/primary.jpg", display_order=0, is_primary=True)
        self.address = make_address(self.buyer, "Bob B.", is_default=True)

    def test_the_order_body_carries_everything_a_card_renders(self):
        order = make_order(self.buyer, self.listing, address=self.address, status=Order.Status.TO_SHIP)

        data = OrderSerializer(order).data

        self.assertEqual(
            set(data),
            {
                "order_id",
                "status",
                "unit_price",
                "listing",
                "buyer",
                "seller",
                "shipping_address",
                "shipping_snapshot",
                "events",
                "review",
                "created_at",
                "updated_at",
            },
        )
        self.assertEqual(data["status"], Order.Status.TO_SHIP)
        self.assertEqual(data["listing"]["title"], "Django Book")
        self.assertEqual(data["listing"]["image_url"], "https://example.com/primary.jpg")
        self.assertEqual(data["buyer"]["display_name"], "Bob B.")
        self.assertEqual(data["seller"]["username"], "alice")
        self.assertEqual(len(data["events"]), 2)
        self.assertIsNone(data["review"])

    def test_every_field_is_read_only(self):
        self.assertEqual(OrderSerializer().fields["status"].read_only, True)
        self.assertTrue(all(field.read_only for field in OrderSerializer().fields.values()))

    def test_a_completed_order_embeds_its_review(self):
        order = make_order(self.buyer, self.listing, status=Order.Status.COMPLETED, rating=4, comment="Quick delivery.")

        data = OrderSerializer(order).data

        self.assertEqual(data["review"]["rating"], 4)
        self.assertEqual(data["review"]["comment"], "Quick delivery.")

    def test_events_expose_the_actor_and_the_hop(self):
        order = make_order(self.buyer, self.listing, status=Order.Status.TO_RECEIVE)

        events = OrderSerializer(order).data["events"]

        self.assertEqual(set(events[0]), {"event_id", "from_status", "to_status", "actor", "note", "created_at"})
        self.assertEqual(events[-1]["actor"]["username"], "alice")
        self.assertEqual(events[-1]["to_status"], Order.Status.TO_RECEIVE)

    def test_listing_summary_falls_back_when_no_image_is_primary(self):
        bare = make_listing(self.seller, title="No pictures")

        self.assertEqual(listing_summary(bare)["image_url"], "")

        make_image(bare, url="https://example.com/only.jpg", display_order=0, is_primary=False)
        self.assertEqual(listing_summary(bare)["image_url"], "https://example.com/only.jpg")


class OrderCreateSerializerTests(TestCase):
    def setUp(self):
        self.seller = make_user("alice")
        self.buyer = make_user("bob")
        self.listing = make_listing(self.seller, make_category())
        self.address = make_address(self.buyer, "Bob B.", is_default=True)

    def serializer(self, **payload):
        return OrderCreateSerializer(data=payload, context={"user": self.buyer})

    def test_valid_ids_are_resolved_into_objects(self):
        serializer = self.serializer(listing_id=self.listing.pk, address_id=self.address.pk)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["listing_id"], self.listing)
        self.assertEqual(serializer.validated_data["address_id"], self.address)

    def test_an_unknown_listing_is_a_field_error(self):
        serializer = self.serializer(listing_id=99999, address_id=self.address.pk)

        self.assertFalse(serializer.is_valid())
        self.assertIn("listing_id", serializer.errors)

    def test_another_users_address_cannot_be_used(self):
        foreign = make_address(make_user("carol"), "Carol C.", is_default=True)

        serializer = self.serializer(listing_id=self.listing.pk, address_id=foreign.pk)

        self.assertFalse(serializer.is_valid())
        self.assertIn("address_id", serializer.errors)

    def test_both_ids_are_required(self):
        serializer = self.serializer()

        self.assertFalse(serializer.is_valid())
        self.assertEqual(set(serializer.errors), {"listing_id", "address_id"})


class ReviewAndTransitionSerializerTests(TestCase):
    def test_rating_bounds_are_validated_before_the_database(self):
        for rating in [0, 6]:
            with self.subTest(rating=rating):
                serializer = OrderReviewSerializer(data={"rating": rating})
                self.assertFalse(serializer.is_valid())
                self.assertIn("rating", serializer.errors)

    def test_a_rating_is_required_and_a_comment_is_optional(self):
        serializer = OrderReviewSerializer(data={"rating": 5})

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data.get("comment", ""), "")

    def test_review_ids_and_timestamps_cannot_be_written(self):
        self.assertTrue(OrderReviewSerializer().fields["review_id"].read_only)
        self.assertTrue(OrderReviewSerializer().fields["created_at"].read_only)

    def test_the_action_is_normalised(self):
        serializer = OrderTransitionSerializer(data={"action": "  PAY "})

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["action"], "pay")

    def test_an_action_is_required(self):
        serializer = OrderTransitionSerializer(data={})

        self.assertFalse(serializer.is_valid())
        self.assertIn("action", serializer.errors)
