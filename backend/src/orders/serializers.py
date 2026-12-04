from rest_framework import serializers

from accounts.models import Address
from accounts.serializers import user_summary
from marketplace.models import Listing

from .models import Order, OrderEvent, OrderReview


def listing_summary(listing, request=None):
    """The thumbnail-and-title block an order card renders."""

    images = list(listing.images.all())
    primary = next((image for image in images if image.is_primary), images[0] if images else None)
    return {
        "listing_id": listing.listing_id,
        "title": listing.title,
        "price": str(listing.price),
        "status": listing.status,
        "image_url": primary.source_url(request) if primary else "",
    }


class OrderEventSerializer(serializers.ModelSerializer):
    actor = serializers.SerializerMethodField()

    class Meta:
        model = OrderEvent
        fields = ["event_id", "from_status", "to_status", "actor", "note", "created_at"]

    def get_actor(self, obj):
        return user_summary(obj.actor, self.context.get("request"))


class OrderReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderReview
        fields = ["review_id", "rating", "comment", "created_at"]
        read_only_fields = ["review_id", "created_at"]


class OrderSerializer(serializers.ModelSerializer):
    listing = serializers.SerializerMethodField()
    buyer = serializers.SerializerMethodField()
    seller = serializers.SerializerMethodField()
    events = OrderEventSerializer(many=True, read_only=True)
    review = OrderReviewSerializer(read_only=True)

    class Meta:
        model = Order
        fields = [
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
        ]
        read_only_fields = fields

    def get_listing(self, obj):
        return listing_summary(obj.listing, self.context.get("request"))

    def get_buyer(self, obj):
        return user_summary(obj.buyer, self.context.get("request"))

    def get_seller(self, obj):
        return user_summary(obj.seller, self.context.get("request"))


class OrderCreateSerializer(serializers.Serializer):
    """``POST /orders``.

    Both ids arrive in the body, so an unknown or foreign one is a field error
    rather than a 404; the address is looked up inside the caller's own address
    book, which keeps one buyer from shipping to another buyer's address.
    """

    listing_id = serializers.IntegerField()
    address_id = serializers.IntegerField()

    def validate_listing_id(self, value):
        try:
            return Listing.objects.select_related("seller").get(pk=value)
        except Listing.DoesNotExist:
            raise serializers.ValidationError("Unknown listing.")

    def validate_address_id(self, value):
        try:
            return Address.objects.get(pk=value, user=self.context["user"])
        except Address.DoesNotExist:
            raise serializers.ValidationError("Unknown address for this account.")


class OrderTransitionSerializer(serializers.Serializer):
    action = serializers.CharField()
    note = serializers.CharField(max_length=255, required=False, allow_blank=True)

    def validate_action(self, value):
        return value.strip().lower()
