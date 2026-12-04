from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from accounts.models import User


class Category(models.Model):
    category_id = models.BigAutoField(primary_key=True)
    category_name = models.CharField(max_length=100, unique=True, db_index=True)

    def __str__(self):
        return self.category_name


class BookLookupCache(models.Model):
    """Locally retained Open Library metadata for a seller's ISBN lookup."""

    isbn = models.CharField(max_length=13, primary_key=True)
    metadata = models.JSONField()
    fetched_at = models.DateTimeField(auto_now=True)


class Listing(models.Model):
    class Condition(models.TextChoices):
        NEW = "new", "New"
        LIKE_NEW = "like_new", "Like new"
        GOOD = "good", "Good"
        FAIR = "fair", "Fair"
        POOR = "poor", "Poor"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        RESERVED = "reserved", "Reserved"
        SOLD = "sold", "Sold"
        DRAFT = "draft", "Draft"

    #: Statuses a seller may choose. ``reserved`` and ``sold`` belong to the
    #: order state machine, so a client that sends them is rejected.
    SELLER_SETTABLE_STATUSES = [Status.ACTIVE, Status.DRAFT]

    listing_id = models.BigAutoField(primary_key=True)
    seller = models.ForeignKey(User, on_delete=models.PROTECT, related_name="listings")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="listings")
    title = models.CharField(max_length=200, db_index=True)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.00"))])
    item_condition = models.CharField(max_length=20, choices=Condition.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    moderation_hidden = models.BooleanField(default=False, db_index=True)
    moderation_reason = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-listing_id"]
        constraints = [models.CheckConstraint(check=models.Q(price__gte=0), name="listing_price_non_negative")]

    def __str__(self):
        return self.title


class ListingImage(models.Model):
    """One photo shown on a listing, either an upload or an external link.

    The row stays a join row that orders images within a listing; the bytes of
    an uploaded photo live in ``uploads.MediaFile``, which the seller can create
    before the listing itself exists.
    """

    image_id = models.BigAutoField(primary_key=True)
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="images")
    file = models.ForeignKey("uploads.MediaFile", on_delete=models.PROTECT, null=True, blank=True, related_name="listing_images")
    image_url = models.URLField(max_length=1000, blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ["display_order", "image_id"]
        constraints = [
            models.UniqueConstraint(fields=["listing", "display_order"], name="unique_listing_image_order"),
            # Exactly one source, so a row can never be both an upload and a
            # link, or neither. PROTECT above plus this constraint are what let
            # ``DELETE /uploads/{id}`` answer 409 rather than leave a listing
            # pointing at bytes that are gone.
            models.CheckConstraint(
                check=models.Q(file__isnull=False, image_url="") | models.Q(file__isnull=True) & ~models.Q(image_url=""),
                name="listing_image_has_one_source",
            ),
        ]

    def __str__(self):
        return f"Image {self.image_id} of listing {self.listing_id}"

    def source_url(self, request=None):
        """The URL clients render, whichever source the row carries."""

        if self.file_id:
            from uploads.serializers import absolute_media_url

            return absolute_media_url(self.file.file, request)
        return self.image_url
