from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from accounts.models import Address, User
from marketplace.models import Listing


class Order(models.Model):
    """One purchase of one listing.

    ``seller``, ``unit_price`` and ``shipping_snapshot`` are copied from the
    listing and the address at checkout so the order keeps telling the truth
    about the deal even after the listing is edited or the address is deleted.
    """

    class Status(models.TextChoices):
        TO_PAY = "to_pay", "To pay"
        TO_SHIP = "to_ship", "To ship"
        TO_RECEIVE = "to_receive", "To receive"
        TO_REVIEW = "to_review", "To review"
        COMPLETED = "completed", "Completed"
        REFUND_REQUESTED = "refund_requested", "Refund requested"
        REFUNDED = "refunded", "Refunded"
        CANCELLED = "cancelled", "Cancelled"

    #: Statuses that hold the listing off the market. A listing may have at
    #: most one order in one of these at a time.
    OPEN_STATUSES = [Status.TO_PAY, Status.TO_SHIP, Status.TO_RECEIVE, Status.TO_REVIEW, Status.REFUND_REQUESTED]

    order_id = models.BigAutoField(primary_key=True)
    listing = models.ForeignKey(Listing, on_delete=models.PROTECT, related_name="orders")
    buyer = models.ForeignKey(User, on_delete=models.PROTECT, related_name="purchases")
    seller = models.ForeignKey(User, on_delete=models.PROTECT, related_name="sales")
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.00"))])
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.TO_PAY, db_index=True)
    shipping_address = models.ForeignKey(Address, on_delete=models.SET_NULL, null=True, blank=True, related_name="orders")
    shipping_snapshot = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-order_id"]
        constraints = [
            models.CheckConstraint(check=models.Q(unit_price__gte=0), name="order_price_non_negative"),
            models.CheckConstraint(check=~models.Q(buyer=models.F("seller")), name="order_buyer_is_not_seller"),
            models.UniqueConstraint(
                fields=["listing"],
                condition=models.Q(status__in=["to_pay", "to_ship", "to_receive", "to_review", "refund_requested"]),
                name="unique_open_order_per_listing",
            ),
        ]

    def __str__(self):
        return f"Order {self.order_id} ({self.get_status_display()})"

    @property
    def is_open(self):
        return self.status in self.OPEN_STATUSES


class OrderEvent(models.Model):
    """One recorded status transition.

    An append-only event row per transition replaces the handful of nullable
    timestamp columns an order otherwise needs, and it is what the order card's
    detail line ("Delivered Aug 22") reads.
    """

    event_id = models.BigAutoField(primary_key=True)
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="events")
    from_status = models.CharField(max_length=16, blank=True)
    to_status = models.CharField(max_length=16)
    actor = models.ForeignKey(User, on_delete=models.PROTECT, related_name="order_events")
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "event_id"]

    def __str__(self):
        return f"{self.from_status or 'new'} -> {self.to_status}"


class OrderReview(models.Model):
    """The buyer's rating of the seller, one per completed order.

    The reviewer is always ``order.buyer`` and the subject is ``order.seller``,
    so a seller's public rating is the average over their orders' reviews.
    """

    review_id = models.BigAutoField(primary_key=True)
    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name="review")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-review_id"]
        constraints = [
            models.CheckConstraint(check=models.Q(rating__gte=1) & models.Q(rating__lte=5), name="review_rating_between_1_and_5")
        ]

    def __str__(self):
        return f"{self.rating}/5 on order {self.order_id}"
