"""The order state machine and its side effects.

The transition table and the rules that guard it live here rather than in the
views so they can be unit-tested directly, and so the listing side effects stay
in one place instead of being spread across six endpoints.

Payment is a mock transition. ``pay`` moves an order from ``to_pay`` to
``to_ship`` and records an event; no gateway is contacted and no money moves.
"""

from dataclasses import dataclass
from decimal import Decimal

from django.db import transaction
from django.db.utils import IntegrityError
from rest_framework.exceptions import PermissionDenied

from config.exceptions import Conflict
from marketplace.models import Listing

from .models import Order, OrderEvent, OrderReview


class OrderConflict(Conflict):
    """409 for a request that clashes with the order or listing state.

    The body repeats the current status so the client can re-render without a
    second request.
    """

    def __init__(self, detail, current_status=None):
        payload = {"detail": detail}
        if current_status is not None:
            payload["status"] = current_status
        super().__init__(payload)


@dataclass(frozen=True)
class Transition:
    """One row of the state machine."""

    action: str
    sources: tuple
    target: str
    #: ``buyer`` or ``seller``: the only party allowed to trigger the action.
    actor_role: str
    #: Status the listing is moved to, or ``None`` to leave it alone.
    listing_status: str = None


TRANSITIONS = {
    transition.action: transition
    for transition in [
        Transition("pay", (Order.Status.TO_PAY,), Order.Status.TO_SHIP, "buyer"),
        Transition("cancel", (Order.Status.TO_PAY,), Order.Status.CANCELLED, "buyer", Listing.Status.ACTIVE),
        Transition("ship", (Order.Status.TO_SHIP,), Order.Status.TO_RECEIVE, "seller"),
        Transition("confirm", (Order.Status.TO_RECEIVE,), Order.Status.TO_REVIEW, "buyer", Listing.Status.SOLD),
        Transition(
            "refund",
            (Order.Status.TO_SHIP, Order.Status.TO_RECEIVE),
            Order.Status.REFUND_REQUESTED,
            "buyer",
        ),
        Transition(
            "approve_refund",
            (Order.Status.REFUND_REQUESTED,),
            Order.Status.REFUNDED,
            "seller",
            Listing.Status.ACTIVE,
        ),
    ]
}

#: The review endpoint owns the last transition, because it also writes the
#: review row; it is listed here so the table describes the whole machine.
REVIEW_TRANSITION = Transition("review", (Order.Status.TO_REVIEW,), Order.Status.COMPLETED, "buyer")


def actor_role(order, user):
    """``buyer``, ``seller`` or ``None`` for the given user on this order."""

    if user.user_id == order.buyer_id:
        return "buyer"
    if user.user_id == order.seller_id:
        return "seller"
    return None


def _require_role(order, user, transition):
    role = actor_role(order, user)
    if role != transition.actor_role:
        raise PermissionDenied(f"Only the {transition.actor_role} can {transition.action} this order.")


def _set_listing_status(listing_id, status):
    Listing.objects.filter(pk=listing_id).update(status=status)


def _record(order, from_status, actor, note=""):
    return OrderEvent.objects.create(
        order=order,
        from_status=from_status,
        to_status=order.status,
        actor=actor,
        note=note,
    )


@transaction.atomic
def place_order(*, buyer, listing, address=None):
    """Create a ``to_pay`` order and reserve the listing.

    Refuses the buyer's own listing, a listing that is not ``active``, and a
    listing that already carries an open order, all with 409.
    """

    # Share the listing lock with moderation, so a stale checkout cannot buy hidden content.
    listing = Listing.objects.select_for_update().get(pk=listing.pk)
    if listing.moderation_hidden:
        raise OrderConflict("This listing has been removed from the marketplace.")
    if listing.seller_id == buyer.user_id:
        raise OrderConflict("You cannot buy your own listing.", listing.status)
    if listing.status != Listing.Status.ACTIVE:
        raise OrderConflict("This listing is not available for purchase.", listing.status)

    order = Order(
        listing=listing,
        buyer=buyer,
        seller_id=listing.seller_id,
        unit_price=Decimal(listing.price),
        status=Order.Status.TO_PAY,
        shipping_address=address,
        shipping_snapshot=address.render() if address is not None else "",
    )
    try:
        with transaction.atomic():
            order.save()
    except IntegrityError as exc:
        # The partial unique index on (listing) where status is open is the only
        # constraint a well-formed request can hit here, and it means another
        # buyer got in first between the status check and the insert.
        raise OrderConflict("This listing already has an order in progress.", listing.status) from exc

    _set_listing_status(listing.pk, Listing.Status.RESERVED)
    _record(order, "", buyer, "Order placed.")
    return order


@transaction.atomic
def apply_transition(*, order, actor, action, note=""):
    """Move an order along the state machine and mirror it onto the listing.

    Raises ``PermissionDenied`` when the actor holds the wrong role and
    ``OrderConflict`` when the current status does not allow the action.
    """

    transition = TRANSITIONS.get(action)
    if transition is None:
        raise OrderConflict(f"Unknown action '{action}'.", order.status)

    _require_role(order, actor, transition)
    if order.status not in transition.sources:
        raise OrderConflict(f"An order in '{order.status}' cannot be moved by '{action}'.", order.status)

    from_status = order.status
    order.status = transition.target
    order.save(update_fields=["status", "updated_at"])
    if transition.listing_status is not None:
        _set_listing_status(order.listing_id, transition.listing_status)
    _record(order, from_status, actor, note or f"Order {transition.action}.")
    return order


@transaction.atomic
def submit_review(*, order, actor, rating, comment=""):
    """Write the buyer's review and complete the order."""

    _require_role(order, actor, REVIEW_TRANSITION)
    if order.status not in REVIEW_TRANSITION.sources:
        raise OrderConflict("Only an order waiting for a review can be reviewed.", order.status)
    if OrderReview.objects.filter(order=order).exists():
        raise OrderConflict("This order already has a review.", order.status)

    review = OrderReview.objects.create(order=order, rating=rating, comment=comment)
    from_status = order.status
    order.status = REVIEW_TRANSITION.target
    order.save(update_fields=["status", "updated_at"])
    _record(order, from_status, actor, "Review submitted.")
    return review
