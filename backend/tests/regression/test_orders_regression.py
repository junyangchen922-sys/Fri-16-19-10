"""Regression tests for the order endpoints.

These walk the purchase path end to end through the API and pin down the status
contract from ``docs/ACCOUNT_CENTER_PLAN.md`` section 4: who may trigger each
transition, which tab a given order shows up in, and what an order does to the
listing it was placed against.

Payment is a mock: ``pay`` records an event and moves the order to ``to_ship``
without contacting a gateway.
"""

from django.test import TestCase
from rest_framework.test import APIClient

from marketplace.models import Listing
from orders.models import Order

from tests.factories import make_address, make_category, make_listing, make_order, make_user

ORDERS_URL = "/api/v1/orders"
PURCHASES_URL = "/api/v1/me/purchases"
SALES_URL = "/api/v1/me/sales"
LISTINGS_URL = "/api/v1/listings"
MY_LISTINGS_URL = "/api/v1/me/listings"


def transitions_url(order_id):
    return f"{ORDERS_URL}/{order_id}/transitions"


def review_url(order_id):
    return f"{ORDERS_URL}/{order_id}/review"


class OrderScenario(TestCase):
    """Two people, one listing and a client for each of them."""

    def setUp(self):
        self.category = make_category()
        self.buyer = make_user("alice", display_name="Alice A.")
        self.seller = make_user("bob", display_name="Bob B.")
        self.address = make_address(self.buyer, "Alice A.", is_default=True)
        self.listing = make_listing(self.seller, self.category, title="Django Book", price="42.00")
        self.buyer_client = APIClient()
        self.buyer_client.force_authenticate(self.buyer)
        self.seller_client = APIClient()
        self.seller_client.force_authenticate(self.seller)

    def place(self, listing=None, address=None):
        return self.buyer_client.post(
            ORDERS_URL,
            {"listing_id": (listing or self.listing).listing_id, "address_id": (address or self.address).address_id},
            format="json",
        )

    def listing_status(self, listing=None):
        return Listing.objects.get(pk=(listing or self.listing).pk).status


class PurchaseFlowRegressionTests(OrderScenario):
    def test_placing_an_order_reserves_the_listing(self):
        response = self.place()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], Order.Status.TO_PAY)
        self.assertEqual(response.data["unit_price"], "42.00")
        self.assertEqual(response.data["buyer"]["username"], "alice")
        self.assertEqual(response.data["seller"]["username"], "bob")
        self.assertEqual(self.listing_status(), Listing.Status.RESERVED)

    def test_the_order_keeps_a_snapshot_of_the_shipping_address(self):
        response = self.place()

        self.assertEqual(response.data["shipping_address"], self.address.address_id)
        self.assertEqual(response.data["shipping_snapshot"], self.address.render())
        self.assertIn("1 Test Street", response.data["shipping_snapshot"])

    def test_the_full_path_walks_the_listing_from_active_to_sold(self):
        order_id = self.place().data["order_id"]

        paid = self.buyer_client.post(transitions_url(order_id), {"action": "pay"}, format="json")
        shipped = self.seller_client.post(transitions_url(order_id), {"action": "ship"}, format="json")
        confirmed = self.buyer_client.post(transitions_url(order_id), {"action": "confirm"}, format="json")
        reviewed = self.buyer_client.post(review_url(order_id), {"rating": 5, "comment": "Fast post."}, format="json")

        self.assertEqual(paid.data["status"], Order.Status.TO_SHIP)
        self.assertEqual(shipped.data["status"], Order.Status.TO_RECEIVE)
        self.assertEqual(confirmed.data["status"], Order.Status.TO_REVIEW)
        self.assertEqual(confirmed.data["listing"]["status"], Listing.Status.SOLD)
        self.assertEqual(reviewed.status_code, 201)
        self.assertEqual(reviewed.data["status"], Order.Status.COMPLETED)
        self.assertEqual(self.listing_status(), Listing.Status.SOLD)

    def test_every_transition_leaves_an_event_behind(self):
        order_id = self.place().data["order_id"]
        self.buyer_client.post(transitions_url(order_id), {"action": "pay"}, format="json")
        self.seller_client.post(transitions_url(order_id), {"action": "ship"}, format="json")

        events = self.buyer_client.get(f"{ORDERS_URL}/{order_id}").data["events"]

        self.assertEqual([event["to_status"] for event in events], ["to_pay", "to_ship", "to_receive"])
        self.assertEqual(events[0]["from_status"], "")
        self.assertEqual(events[-1]["actor"]["username"], "bob")

    def test_a_note_on_a_transition_is_kept(self):
        order_id = self.place().data["order_id"]
        self.buyer_client.post(transitions_url(order_id), {"action": "pay", "note": "Paid by card."}, format="json")

        events = self.buyer_client.get(f"{ORDERS_URL}/{order_id}").data["events"]

        self.assertEqual(events[-1]["note"], "Paid by card.")

    def test_the_review_shows_up_on_the_order_and_in_the_sellers_rating(self):
        order = make_order(self.buyer, self.listing, self.address, status=Order.Status.TO_REVIEW)

        self.buyer_client.post(review_url(order.order_id), {"rating": 4, "comment": "Good."}, format="json")

        detail = self.buyer_client.get(f"{ORDERS_URL}/{order.order_id}").data
        self.assertEqual(detail["review"]["rating"], 4)
        self.assertEqual(detail["review"]["comment"], "Good.")
        self.assertEqual(self.seller_client.get("/api/v1/me/summary").data["seller_rating"], 4.0)

    def test_cancelling_before_payment_puts_the_listing_back_on_the_market(self):
        order_id = self.place().data["order_id"]

        cancelled = self.buyer_client.post(transitions_url(order_id), {"action": "cancel"}, format="json")

        self.assertEqual(cancelled.data["status"], Order.Status.CANCELLED)
        self.assertEqual(self.listing_status(), Listing.Status.ACTIVE)

    def test_a_refund_after_payment_puts_the_listing_back_on_the_market(self):
        order_id = self.place().data["order_id"]
        self.buyer_client.post(transitions_url(order_id), {"action": "pay"}, format="json")

        requested = self.buyer_client.post(transitions_url(order_id), {"action": "refund"}, format="json")
        self.assertEqual(requested.data["status"], Order.Status.REFUND_REQUESTED)
        self.assertEqual(self.listing_status(), Listing.Status.RESERVED)

        refused = self.buyer_client.post(transitions_url(order_id), {"action": "approve_refund"}, format="json")
        self.assertEqual(refused.status_code, 403)
        refunded = self.seller_client.post(transitions_url(order_id), {"action": "approve_refund"}, format="json")
        self.assertEqual(refunded.data["status"], Order.Status.REFUNDED)
        self.assertEqual(self.listing_status(), Listing.Status.ACTIVE)

    def test_a_released_listing_can_be_bought_again(self):
        first = self.place().data["order_id"]
        self.buyer_client.post(transitions_url(first), {"action": "cancel"}, format="json")

        second = self.place()

        self.assertEqual(second.status_code, 201)
        self.assertNotEqual(second.data["order_id"], first)


class TransitionRoleRegressionTests(OrderScenario):
    """The role matrix: each action belongs to exactly one side of the deal."""

    def order_at(self, status):
        return make_order(self.buyer, self.listing, self.address, status=status)

    def test_only_the_buyer_can_pay(self):
        order = self.order_at(Order.Status.TO_PAY)

        response = self.seller_client.post(transitions_url(order.order_id), {"action": "pay"}, format="json")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Order.objects.get(pk=order.pk).status, Order.Status.TO_PAY)

    def test_only_the_buyer_can_cancel(self):
        order = self.order_at(Order.Status.TO_PAY)

        self.assertEqual(self.seller_client.post(transitions_url(order.order_id), {"action": "cancel"}, format="json").status_code, 403)

    def test_only_the_seller_can_ship(self):
        order = self.order_at(Order.Status.TO_SHIP)

        forbidden = self.buyer_client.post(transitions_url(order.order_id), {"action": "ship"}, format="json")
        allowed = self.seller_client.post(transitions_url(order.order_id), {"action": "ship"}, format="json")

        self.assertEqual(forbidden.status_code, 403)
        self.assertEqual(allowed.status_code, 200)

    def test_only_the_buyer_can_confirm(self):
        order = self.order_at(Order.Status.TO_RECEIVE)

        self.assertEqual(self.seller_client.post(transitions_url(order.order_id), {"action": "confirm"}, format="json").status_code, 403)

    def test_only_the_buyer_can_refund(self):
        order = self.order_at(Order.Status.TO_RECEIVE)

        self.assertEqual(self.seller_client.post(transitions_url(order.order_id), {"action": "refund"}, format="json").status_code, 403)

    def test_seller_cannot_approve_before_buyer_requests(self):
        order = self.order_at(Order.Status.TO_SHIP)
        response = self.seller_client.post(transitions_url(order.order_id), {"action": "approve_refund"}, format="json")
        self.assertEqual(response.status_code, 409)

    def test_only_the_buyer_can_review(self):
        order = self.order_at(Order.Status.TO_REVIEW)

        response = self.seller_client.post(review_url(order.order_id), {"rating": 5}, format="json")

        self.assertEqual(response.status_code, 403)

    def test_a_signed_in_stranger_gets_403_on_the_order_and_its_sub_routes(self):
        order = self.order_at(Order.Status.TO_PAY)
        stranger = APIClient()
        stranger.force_authenticate(make_user("carol"))

        self.assertEqual(stranger.get(f"{ORDERS_URL}/{order.order_id}").status_code, 403)
        self.assertEqual(stranger.post(transitions_url(order.order_id), {"action": "pay"}, format="json").status_code, 403)
        self.assertEqual(stranger.post(review_url(order.order_id), {"rating": 5}, format="json").status_code, 403)

    def test_an_unknown_order_is_a_404(self):
        self.assertEqual(self.buyer_client.get(f"{ORDERS_URL}/99999").status_code, 404)
        self.assertEqual(self.buyer_client.post(transitions_url(99999), {"action": "pay"}, format="json").status_code, 404)
        self.assertEqual(self.buyer_client.post(review_url(99999), {"rating": 5}, format="json").status_code, 404)

    def test_the_order_routes_need_a_session(self):
        order = self.order_at(Order.Status.TO_PAY)
        anonymous = APIClient()

        self.assertEqual(anonymous.post(ORDERS_URL, {"listing_id": 1, "address_id": 1}, format="json").status_code, 401)
        self.assertEqual(anonymous.get(f"{ORDERS_URL}/{order.order_id}").status_code, 401)
        self.assertEqual(anonymous.post(transitions_url(order.order_id), {"action": "pay"}, format="json").status_code, 401)
        self.assertEqual(anonymous.post(review_url(order.order_id), {"rating": 5}, format="json").status_code, 401)
        self.assertEqual(anonymous.get(PURCHASES_URL).status_code, 401)
        self.assertEqual(anonymous.get(SALES_URL).status_code, 401)

    def test_a_transition_the_status_does_not_allow_is_a_409(self):
        order = self.order_at(Order.Status.TO_PAY)

        response = self.seller_client.post(transitions_url(order.order_id), {"action": "ship"}, format="json")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["status"], Order.Status.TO_PAY)
        self.assertIn("to_pay", response.data["detail"])

    def test_an_unknown_action_is_a_409_that_reports_the_current_status(self):
        order = self.order_at(Order.Status.TO_PAY)

        response = self.buyer_client.post(transitions_url(order.order_id), {"action": "teleport"}, format="json")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["status"], Order.Status.TO_PAY)
        self.assertIn("teleport", response.data["detail"])

    def test_a_missing_action_is_a_field_error(self):
        order = self.order_at(Order.Status.TO_PAY)

        response = self.buyer_client.post(transitions_url(order.order_id), {}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("action", response.data)

    def test_a_finished_order_cannot_be_moved_again(self):
        order = self.order_at(Order.Status.CANCELLED)

        response = self.buyer_client.post(transitions_url(order.order_id), {"action": "pay"}, format="json")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["status"], Order.Status.CANCELLED)

    def test_an_order_can_only_be_reviewed_once(self):
        order = self.order_at(Order.Status.TO_REVIEW)
        self.buyer_client.post(review_url(order.order_id), {"rating": 5}, format="json")

        second = self.buyer_client.post(review_url(order.order_id), {"rating": 1}, format="json")

        self.assertEqual(second.status_code, 409)
        self.assertEqual(second.data["status"], Order.Status.COMPLETED)

    def test_a_rating_outside_one_to_five_is_a_field_error(self):
        order = self.order_at(Order.Status.TO_REVIEW)

        response = self.buyer_client.post(review_url(order.order_id), {"rating": 6}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("rating", response.data)


class OrderCreationContractRegressionTests(OrderScenario):
    def test_you_cannot_buy_your_own_listing(self):
        own = make_listing(self.buyer, self.category, title="Mine")

        response = self.place(listing=own)

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["status"], Listing.Status.ACTIVE)
        self.assertIn("own listing", response.data["detail"])

    def test_a_draft_listing_cannot_be_bought(self):
        draft = make_listing(self.seller, self.category, title="Draft", status=Listing.Status.DRAFT)

        response = self.place(listing=draft)

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["status"], Listing.Status.DRAFT)

    def test_a_sold_listing_cannot_be_bought(self):
        sold = make_listing(self.seller, self.category, title="Sold", status=Listing.Status.SOLD)

        self.assertEqual(self.place(listing=sold).status_code, 409)

    def test_a_second_buyer_cannot_open_a_competing_order(self):
        self.place()
        rival = APIClient()
        other = make_user("dave")
        rival.force_authenticate(other)

        response = rival.post(
            ORDERS_URL,
            {"listing_id": self.listing.listing_id, "address_id": make_address(other, "Dave D.").address_id},
            format="json",
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(Order.objects.filter(listing=self.listing).count(), 1)

    def test_the_same_buyer_cannot_place_the_order_twice(self):
        self.place()

        self.assertEqual(self.place().status_code, 409)

    def test_an_unknown_listing_is_a_field_error(self):
        response = self.buyer_client.post(
            ORDERS_URL, {"listing_id": 99999, "address_id": self.address.address_id}, format="json"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("listing_id", response.data)

    def test_another_users_address_is_a_field_error(self):
        foreign = make_address(self.seller, "Bob B.")

        response = self.buyer_client.post(
            ORDERS_URL, {"listing_id": self.listing.listing_id, "address_id": foreign.address_id}, format="json"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("address_id", response.data)
        self.assertFalse(Order.objects.exists())

    def test_both_ids_are_required(self):
        response = self.buyer_client.post(ORDERS_URL, {}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("listing_id", response.data)
        self.assertIn("address_id", response.data)


class OrderTabRegressionTests(OrderScenario):
    """The purchased, sold and for-sale tabs and their ``?status=`` filters."""

    def setUp(self):
        super().setUp()
        self.shipping = make_order(
            self.buyer, make_listing(self.seller, self.category, title="Shipping"), self.address, status=Order.Status.TO_SHIP
        )
        self.done = make_order(
            self.buyer, make_listing(self.seller, self.category, title="Done"), self.address, status=Order.Status.COMPLETED, rating=5
        )
        self.cancelled = make_order(
            self.buyer, make_listing(self.seller, self.category, title="Dropped"), self.address, status=Order.Status.CANCELLED
        )

    def test_the_purchases_tab_lists_every_order_the_user_bought(self):
        response = self.buyer_client.get(PURCHASES_URL)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 3)

    def test_the_purchases_tab_can_be_narrowed_to_one_status(self):
        response = self.buyer_client.get(f"{PURCHASES_URL}?status=completed")

        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["order_id"], self.done.order_id)

    def test_cancelled_orders_are_still_reachable_under_their_own_tab(self):
        response = self.buyer_client.get(f"{PURCHASES_URL}?status=cancelled")

        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["order_id"], self.cancelled.order_id)

    def test_the_sales_tab_shows_the_same_orders_from_the_sellers_side(self):
        sales = self.seller_client.get(SALES_URL)

        self.assertEqual(sales.data["count"], 3)
        self.assertEqual(self.seller_client.get(f"{SALES_URL}?status=to_ship").data["count"], 1)

    def test_a_buyer_has_no_sales_and_a_seller_no_purchases(self):
        self.assertEqual(self.buyer_client.get(SALES_URL).data["count"], 0)
        self.assertEqual(self.seller_client.get(PURCHASES_URL).data["count"], 0)

    def test_an_unknown_status_filter_is_a_field_error(self):
        self.assertEqual(self.buyer_client.get(f"{PURCHASES_URL}?status=posted").status_code, 400)
        self.assertEqual(self.seller_client.get(f"{SALES_URL}?status=posted").status_code, 400)

    def test_the_sellers_listing_tab_can_be_filtered_by_status(self):
        make_listing(self.seller, self.category, title="Draft", status=Listing.Status.DRAFT)

        all_listings = self.seller_client.get(MY_LISTINGS_URL)
        drafts = self.seller_client.get(f"{MY_LISTINGS_URL}?status=draft")
        sold = self.seller_client.get(f"{MY_LISTINGS_URL}?status=sold")

        self.assertEqual(all_listings.data["count"], 5)
        self.assertEqual(drafts.data["count"], 1)
        self.assertEqual(sold.data["count"], 1)

    def test_the_public_browse_list_only_shows_active_listings(self):
        titles = [row["title"] for row in self.buyer_client.get(LISTINGS_URL).data["results"]]

        self.assertNotIn("Shipping", titles, "a reserved listing is off the market")
        self.assertNotIn("Done", titles, "a sold listing is off the market")
        self.assertIn("Dropped", titles, "the cancelled order released its listing")
        self.assertIn("Django Book", titles)

    def test_a_listing_with_orders_cannot_be_deleted(self):
        response = self.seller_client.delete(f"{LISTINGS_URL}/{self.done.listing_id}")

        self.assertEqual(response.status_code, 409)
        self.assertTrue(Listing.objects.filter(pk=self.done.listing_id).exists())

    def test_a_listing_without_orders_can_still_be_deleted(self):
        spare = make_listing(self.seller, self.category, title="Spare")

        self.assertEqual(self.seller_client.delete(f"{LISTINGS_URL}/{spare.listing_id}").status_code, 204)
