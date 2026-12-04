"""Unit tests for the order state machine.

``orders.services`` holds the transition table, the role checks and the listing
side effects, so it is tested directly here; the regression suite then only has
to prove the endpoints are wired to it.
"""

from decimal import Decimal

from django.test import TestCase
from rest_framework.exceptions import PermissionDenied

from marketplace.models import Listing
from orders.models import Order, OrderReview
from orders.services import (
    REVIEW_TRANSITION,
    TRANSITIONS,
    OrderConflict,
    actor_role,
    apply_transition,
    place_order,
    submit_review,
)

from tests.factories import make_address, make_category, make_listing, make_order, make_user


class TransitionTableTests(TestCase):
    def test_the_table_covers_the_documented_actions(self):
        self.assertEqual(set(TRANSITIONS), {"pay", "cancel", "ship", "confirm", "refund", "approve_refund"})

    def test_only_the_seller_ships(self):
        self.assertEqual(TRANSITIONS["ship"].actor_role, "seller")
        self.assertEqual({TRANSITIONS[action].actor_role for action in ["pay", "cancel", "confirm", "refund"]}, {"buyer"})
        self.assertEqual(TRANSITIONS["approve_refund"].actor_role, "seller")
        self.assertEqual(REVIEW_TRANSITION.actor_role, "buyer")

    def test_listing_side_effects_are_declared_on_the_table(self):
        self.assertEqual(TRANSITIONS["confirm"].listing_status, Listing.Status.SOLD)
        self.assertEqual(TRANSITIONS["cancel"].listing_status, Listing.Status.ACTIVE)
        self.assertIsNone(TRANSITIONS["refund"].listing_status)
        self.assertEqual(TRANSITIONS["approve_refund"].listing_status, Listing.Status.ACTIVE)
        self.assertIsNone(TRANSITIONS["pay"].listing_status)
        self.assertIsNone(TRANSITIONS["ship"].listing_status)


class PlaceOrderTests(TestCase):
    def setUp(self):
        self.seller = make_user("alice")
        self.buyer = make_user("bob")
        self.category = make_category()
        self.listing = make_listing(self.seller, self.category, price="49.99")
        self.address = make_address(self.buyer, "Bob B.", is_default=True)

    def test_placing_an_order_snapshots_the_deal_and_reserves_the_listing(self):
        order = place_order(buyer=self.buyer, listing=self.listing, address=self.address)

        self.listing.refresh_from_db()
        self.assertEqual(order.status, Order.Status.TO_PAY)
        self.assertEqual(order.seller, self.seller)
        self.assertEqual(order.unit_price, Decimal("49.99"))
        self.assertEqual(order.shipping_snapshot, self.address.render())
        self.assertEqual(self.listing.status, Listing.Status.RESERVED)

    def test_the_snapshot_survives_deleting_the_address(self):
        order = place_order(buyer=self.buyer, listing=self.listing, address=self.address)
        snapshot = order.shipping_snapshot

        self.address.delete()
        order.refresh_from_db()

        self.assertIsNone(order.shipping_address_id)
        self.assertEqual(order.shipping_snapshot, snapshot)

    def test_buying_your_own_listing_is_a_conflict(self):
        with self.assertRaises(OrderConflict):
            place_order(buyer=self.seller, listing=self.listing)

    def test_buying_a_listing_that_is_not_active_is_a_conflict(self):
        draft = make_listing(self.seller, self.category, title="Draft", status=Listing.Status.DRAFT)

        with self.assertRaises(OrderConflict) as caught:
            place_order(buyer=self.buyer, listing=draft)

        self.assertEqual(caught.exception.detail["status"], Listing.Status.DRAFT)

    def test_a_second_buyer_cannot_open_a_second_order(self):
        place_order(buyer=self.buyer, listing=self.listing)
        self.listing.refresh_from_db()

        with self.assertRaises(OrderConflict):
            place_order(buyer=make_user("carol"), listing=self.listing)

    def test_the_unique_index_still_catches_a_stale_active_listing(self):
        """Simulates two buyers racing past the status check at the same time."""

        place_order(buyer=self.buyer, listing=self.listing)
        Listing.objects.filter(pk=self.listing.pk).update(status=Listing.Status.ACTIVE)
        stale = Listing.objects.get(pk=self.listing.pk)

        with self.assertRaises(OrderConflict) as caught:
            place_order(buyer=make_user("carol"), listing=stale)

        self.assertIn("already has an order", str(caught.exception.detail["detail"]))

    def test_an_order_without_an_address_records_an_empty_snapshot(self):
        order = place_order(buyer=self.buyer, listing=self.listing)

        self.assertIsNone(order.shipping_address_id)
        self.assertEqual(order.shipping_snapshot, "")


class ApplyTransitionTests(TestCase):
    def setUp(self):
        self.seller = make_user("alice")
        self.buyer = make_user("bob")
        self.stranger = make_user("carol")
        self.category = make_category()

    def fresh(self, status=Order.Status.TO_PAY, title="Item"):
        listing = make_listing(self.seller, self.category, title=title)
        return make_order(self.buyer, listing, status=status)

    def test_actor_role_identifies_the_two_participants(self):
        order = self.fresh()

        self.assertEqual(actor_role(order, self.buyer), "buyer")
        self.assertEqual(actor_role(order, self.seller), "seller")
        self.assertIsNone(actor_role(order, self.stranger))

    def test_paying_moves_to_to_ship_without_touching_the_listing(self):
        order = self.fresh()

        apply_transition(order=order, actor=self.buyer, action="pay")

        order.listing.refresh_from_db()
        self.assertEqual(order.status, Order.Status.TO_SHIP)
        self.assertEqual(order.listing.status, Listing.Status.RESERVED)

    def test_confirming_delivery_marks_the_listing_sold(self):
        order = self.fresh(Order.Status.TO_RECEIVE)

        apply_transition(order=order, actor=self.buyer, action="confirm")

        order.listing.refresh_from_db()
        self.assertEqual(order.status, Order.Status.TO_REVIEW)
        self.assertEqual(order.listing.status, Listing.Status.SOLD)

    def test_cancelling_returns_the_listing_to_the_market(self):
        order = self.fresh()

        apply_transition(order=order, actor=self.buyer, action="cancel")

        order.listing.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(order.listing.status, Listing.Status.ACTIVE)

    def test_refunding_is_allowed_from_both_shipping_statuses(self):
        before_shipping = self.fresh(Order.Status.TO_SHIP, title="One")
        after_shipping = self.fresh(Order.Status.TO_RECEIVE, title="Two")

        apply_transition(order=before_shipping, actor=self.buyer, action="refund")
        apply_transition(order=after_shipping, actor=self.buyer, action="refund")

        self.assertEqual(before_shipping.status, Order.Status.REFUND_REQUESTED)
        self.assertEqual(after_shipping.status, Order.Status.REFUND_REQUESTED)
        self.assertEqual(Listing.objects.filter(status=Listing.Status.ACTIVE).count(), 0)
        with self.assertRaises(PermissionDenied):
            apply_transition(order=before_shipping, actor=self.buyer, action="approve_refund")
        apply_transition(order=before_shipping, actor=self.seller, action="approve_refund")
        apply_transition(order=after_shipping, actor=self.seller, action="approve_refund")
        self.assertEqual(before_shipping.status, Order.Status.REFUNDED)
        self.assertEqual(after_shipping.status, Order.Status.REFUNDED)
        self.assertEqual(Listing.objects.filter(status=Listing.Status.ACTIVE).count(), 2)

    def test_the_wrong_role_is_denied_before_the_status_is_considered(self):
        order = self.fresh()

        with self.assertRaises(PermissionDenied):
            apply_transition(order=order, actor=self.seller, action="pay")
        self.assertEqual(order.status, Order.Status.TO_PAY)

    def test_a_stranger_cannot_move_an_order(self):
        order = self.fresh()

        with self.assertRaises(PermissionDenied):
            apply_transition(order=order, actor=self.stranger, action="cancel")

    def test_a_transition_the_status_forbids_is_a_conflict_carrying_the_status(self):
        order = self.fresh(Order.Status.TO_RECEIVE)

        with self.assertRaises(OrderConflict) as caught:
            apply_transition(order=order, actor=self.buyer, action="pay")

        self.assertEqual(caught.exception.detail["status"], Order.Status.TO_RECEIVE)

    def test_an_unknown_action_is_a_conflict(self):
        order = self.fresh()

        with self.assertRaises(OrderConflict):
            apply_transition(order=order, actor=self.buyer, action="teleport")

    def test_a_terminal_order_accepts_no_further_transitions(self):
        order = self.fresh(Order.Status.CANCELLED)

        for action in TRANSITIONS:
            with self.subTest(action=action):
                with self.assertRaises((OrderConflict, PermissionDenied)):
                    apply_transition(order=order, actor=self.buyer, action=action)

    def test_a_custom_note_is_kept_on_the_event(self):
        order = self.fresh()

        apply_transition(order=order, actor=self.buyer, action="pay", note="Paid by card.")

        self.assertEqual(order.events.last().note, "Paid by card.")


class SubmitReviewTests(TestCase):
    def setUp(self):
        self.seller = make_user("alice")
        self.buyer = make_user("bob")
        self.listing = make_listing(self.seller, make_category())
        self.order = make_order(self.buyer, self.listing, status=Order.Status.TO_REVIEW)

    def test_reviewing_completes_the_order_and_records_an_event(self):
        review = submit_review(order=self.order, actor=self.buyer, rating=5, comment="Great.")

        self.assertEqual(review.rating, 5)
        self.assertEqual(self.order.status, Order.Status.COMPLETED)
        self.assertEqual(self.order.events.last().to_status, Order.Status.COMPLETED)

    def test_only_the_buyer_may_review(self):
        with self.assertRaises(PermissionDenied):
            submit_review(order=self.order, actor=self.seller, rating=5)

    def test_an_order_that_is_not_awaiting_a_review_is_a_conflict(self):
        other = make_order(self.buyer, make_listing(self.seller, title="Other"), status=Order.Status.TO_SHIP)

        with self.assertRaises(OrderConflict):
            submit_review(order=other, actor=self.buyer, rating=5)

    def test_a_second_review_is_a_conflict(self):
        submit_review(order=self.order, actor=self.buyer, rating=4)
        self.order.status = Order.Status.TO_REVIEW
        self.order.save(update_fields=["status"])

        with self.assertRaises(OrderConflict):
            submit_review(order=self.order, actor=self.buyer, rating=2)
        self.assertEqual(OrderReview.objects.count(), 1)
