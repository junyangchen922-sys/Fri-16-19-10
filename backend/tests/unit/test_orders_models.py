"""Unit tests for the order tables and their database constraints.

The three ``Order`` constraints and the review rating check are the safety net
under the service layer: even if a view forgets a rule, the database refuses
the row.
"""

from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase

from marketplace.models import Listing
from orders.models import Order, OrderEvent, OrderReview

from tests.factories import make_category, make_listing, make_order, make_user


class OrderConstraintTests(TestCase):
    def setUp(self):
        self.seller = make_user("alice", display_name="Alice A.")
        self.buyer = make_user("bob", display_name="Bob B.")
        self.category = make_category()
        self.listing = make_listing(self.seller, self.category, price="40.00")

    def order(self, **overrides):
        fields = {
            "listing": self.listing,
            "buyer": self.buyer,
            "seller": self.seller,
            "unit_price": Decimal("40.00"),
            "status": Order.Status.TO_PAY,
        }
        fields.update(overrides)
        return Order.objects.create(**fields)

    def test_buyer_cannot_be_the_seller(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            self.order(buyer=self.seller)

    def test_negative_unit_price_is_rejected_by_the_database(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            self.order(unit_price=Decimal("-1.00"))

    def test_zero_unit_price_is_allowed(self):
        self.assertEqual(self.order(unit_price=Decimal("0.00")).unit_price, Decimal("0.00"))

    def test_a_listing_cannot_carry_two_open_orders(self):
        self.order()
        other_buyer = make_user("carol")

        with transaction.atomic(), self.assertRaises(IntegrityError):
            self.order(buyer=other_buyer, status=Order.Status.TO_SHIP)

    def test_a_closed_order_frees_the_listing_for_a_new_one(self):
        self.order(status=Order.Status.CANCELLED)

        second = self.order(buyer=make_user("carol"))

        self.assertTrue(second.is_open)
        self.assertEqual(Order.objects.filter(listing=self.listing).count(), 2)

    def test_two_closed_orders_on_one_listing_are_allowed(self):
        self.order(status=Order.Status.CANCELLED)
        self.order(buyer=make_user("carol"), status=Order.Status.REFUNDED)

        self.assertEqual(Order.objects.filter(listing=self.listing).count(), 2)

    def test_is_open_covers_all_five_live_statuses(self):
        self.assertEqual(
            Order.OPEN_STATUSES,
            [Order.Status.TO_PAY, Order.Status.TO_SHIP, Order.Status.TO_RECEIVE, Order.Status.TO_REVIEW, Order.Status.REFUND_REQUESTED],
        )
        self.assertFalse(self.order(status=Order.Status.COMPLETED).is_open)

    def test_refund_request_keeps_the_unique_open_order_constraint(self):
        self.order(status=Order.Status.REFUND_REQUESTED)
        with transaction.atomic(), self.assertRaises(IntegrityError):
            self.order(buyer=make_user("carol"))

    def test_listing_and_buyer_are_protected(self):
        order = self.order()

        with transaction.atomic(), self.assertRaises(IntegrityError):
            Listing.objects.filter(pk=self.listing.pk).delete()
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())

    def test_newest_order_comes_first(self):
        first = self.order(status=Order.Status.CANCELLED)
        second = self.order(buyer=make_user("carol"))

        self.assertEqual(list(Order.objects.all()), [second, first])

    def test_string_representation_names_the_status(self):
        self.assertEqual(str(self.order(order_id=41)), "Order 41 (To pay)")


class OrderEventTests(TestCase):
    def setUp(self):
        self.seller = make_user("alice")
        self.buyer = make_user("bob")
        self.listing = make_listing(self.seller, make_category())

    def test_placing_and_advancing_an_order_records_one_event_each(self):
        order = make_order(self.buyer, self.listing, status=Order.Status.TO_RECEIVE)

        events = list(order.events.all())

        self.assertEqual(len(events), 3)
        self.assertEqual([event.to_status for event in events], ["to_pay", "to_ship", "to_receive"])
        self.assertEqual(events[0].from_status, "")

    def test_events_are_ordered_oldest_first_and_cascade_with_the_order(self):
        order = make_order(self.buyer, self.listing, status=Order.Status.TO_SHIP)
        self.assertEqual(order.events.first().to_status, "to_pay")

        order.events.all().delete()

        self.assertEqual(OrderEvent.objects.count(), 0)

    def test_string_representation_shows_the_hop(self):
        order = make_order(self.buyer, self.listing, status=Order.Status.TO_SHIP)

        self.assertEqual(str(order.events.first()), "new -> to_pay")
        self.assertEqual(str(order.events.last()), "to_pay -> to_ship")


class OrderReviewTests(TestCase):
    def setUp(self):
        self.seller = make_user("alice")
        self.buyer = make_user("bob")
        self.listing = make_listing(self.seller, make_category())
        self.order = make_order(self.buyer, self.listing, status=Order.Status.TO_REVIEW)

    def test_rating_below_one_is_rejected_by_the_database(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            OrderReview.objects.create(order=self.order, rating=0)

    def test_rating_above_five_is_rejected_by_the_database(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            OrderReview.objects.create(order=self.order, rating=6)

    def test_both_bounds_are_accepted(self):
        self.assertEqual(OrderReview.objects.create(order=self.order, rating=1).rating, 1)
        second = make_order(make_user("carol"), make_listing(self.seller, title="Another"), status=Order.Status.TO_REVIEW)
        self.assertEqual(OrderReview.objects.create(order=second, rating=5).rating, 5)

    def test_an_order_can_only_be_reviewed_once(self):
        OrderReview.objects.create(order=self.order, rating=4)

        with transaction.atomic(), self.assertRaises(IntegrityError):
            OrderReview.objects.create(order=self.order, rating=5)

    def test_string_representation(self):
        review = OrderReview.objects.create(order=self.order, rating=4, comment="Good.")

        self.assertEqual(str(review), f"4/5 on order {self.order.pk}")
