from django.db import transaction
from rest_framework import serializers

from accounts.serializers import user_summary
from uploads.serializers import resolve_owned_files

from .models import Category, Listing, ListingImage

#: Most photos one listing may carry. The client's picker enforces the same
#: number, but the server is the control rather than the courtesy.
MAX_LISTING_IMAGES = 8


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["category_id", "category_name"]


class ListingImageSerializer(serializers.ModelSerializer):
    """Read shape for one image.

    ``url`` resolves whichever source the row carries, so a client renders one
    field and never has to know whether the photo was uploaded or linked.
    ``image_url`` is kept beside it, empty for uploads, because it is the raw
    column and existing clients already read it first.
    """

    url = serializers.SerializerMethodField()

    class Meta:
        model = ListingImage
        fields = ["image_id", "file_id", "url", "image_url", "display_order", "is_primary"]
        read_only_fields = ["image_id", "file_id", "image_url", "display_order", "is_primary"]

    def get_url(self, obj):
        return obj.source_url(self.context.get("request"))


class ListingImageWriteSerializer(serializers.Serializer):
    """One entry of the ``images`` array accepted on write."""

    file_id = serializers.IntegerField(required=False, allow_null=True)
    image_url = serializers.URLField(required=False, allow_blank=True, max_length=1000)
    is_primary = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        has_file = attrs.get("file_id") is not None
        has_url = bool((attrs.get("image_url") or "").strip())
        if has_file == has_url:
            raise serializers.ValidationError("Each image needs exactly one of file_id or image_url.")
        return attrs


class ListingSerializer(serializers.ModelSerializer):
    seller = serializers.SerializerMethodField(read_only=True)
    category = CategorySerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(source="category", queryset=Category.objects.all(), write_only=True)
    images = ListingImageSerializer(many=True, read_only=True)
    is_favourite = serializers.SerializerMethodField()
    moderation_reason = serializers.SerializerMethodField()

    #: Sentinel telling ``create``/``update`` that the caller did not mention
    #: ``images`` at all, which is different from sending an empty array.
    UNSET_IMAGES = object()

    class Meta:
        model = Listing
        fields = ["listing_id", "seller", "category", "category_id", "title", "description", "price", "item_condition", "status", "created_at", "updated_at", "images", "is_favourite", "moderation_hidden", "moderation_reason"]
        read_only_fields = ["listing_id", "seller", "category", "created_at", "updated_at", "images", "is_favourite", "moderation_hidden", "moderation_reason"]

    def to_internal_value(self, data):
        """Accept ``images`` alongside the model fields.

        ``images`` is declared read-only above so the read and write shapes can
        differ, which means the write side has to be picked up by hand here.
        """

        attrs = super().to_internal_value(data)
        if isinstance(data, dict) and "images" in data:
            attrs["images"] = self._validate_image_set(data["images"])
        return attrs

    def _validate_image_set(self, raw):
        """Validate the ordered image array and resolve the files it names.

        The array replaces the whole set, which is idempotent and saves the
        client from having to diff. An empty array clears the images, since a
        listing without a photo is allowed.
        """

        if not isinstance(raw, list):
            raise serializers.ValidationError({"images": "Expected a list of images."})
        if len(raw) > MAX_LISTING_IMAGES:
            raise serializers.ValidationError({"images": f"A listing may have at most {MAX_LISTING_IMAGES} images."})

        entries = []
        errors = {}
        for index, item in enumerate(raw):
            entry = ListingImageWriteSerializer(data=item if isinstance(item, dict) else {})
            if entry.is_valid():
                entries.append(entry.validated_data)
            else:
                errors[str(index)] = entry.errors
        if errors:
            raise serializers.ValidationError({"images": errors})
        if sum(1 for entry in entries if entry["is_primary"]) > 1:
            raise serializers.ValidationError({"images": "Only one image can be the cover image."})

        file_ids = [entry["file_id"] for entry in entries if entry.get("file_id") is not None]
        if file_ids:
            try:
                resolve_owned_files(self.context["request"].user, file_ids)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({"images": exc.detail}) from exc
        return entries

    @transaction.atomic
    def create(self, validated_data):
        images = validated_data.pop("images", self.UNSET_IMAGES)
        listing = super().create(validated_data)
        if images is not self.UNSET_IMAGES:
            self._replace_images(listing, images)
        return listing

    @transaction.atomic
    def update(self, instance, validated_data):
        images = validated_data.pop("images", self.UNSET_IMAGES)
        # Lock and refresh so a concurrent seller edit cannot undo a moderation decision.
        instance = Listing.objects.select_for_update().get(pk=instance.pk)
        listing = super().update(instance, validated_data)
        if images is not self.UNSET_IMAGES:
            self._replace_images(listing, images)
        return listing

    def _replace_images(self, listing, entries):
        """Swap the listing's images for ``entries``, in the order given.

        ``display_order`` follows the array index so the seller's drag order is
        the stored order, and the first entry is the cover unless another entry
        claimed it. The delete and the inserts share one transaction because
        ``unique_listing_image_order`` is checked per statement on PostgreSQL.
        """

        listing.images.all().delete()
        chosen = next((index for index, entry in enumerate(entries) if entry["is_primary"]), 0)
        for index, entry in enumerate(entries):
            ListingImage.objects.create(
                listing=listing,
                file_id=entry.get("file_id"),
                image_url=(entry.get("image_url") or "").strip(),
                display_order=index,
                is_primary=index == chosen,
            )
        # ``prefetch_related`` cached the old set on the instance the response
        # will serialise, so it has to be dropped for the new rows to show up.
        if hasattr(listing, "_prefetched_objects_cache"):
            listing._prefetched_objects_cache.pop("images", None)

    def get_seller(self, obj):
        """Public seller block, including the rating the detail page prints.

        The rating and count are read from the annotations added by
        ``ListingQueryMixin`` so a page of listings stays one query.
        """

        summary = user_summary(obj.seller, self.context.get("request"))
        average = getattr(obj, "_seller_rating", None)
        summary["rating"] = round(float(average), 2) if average is not None else None
        summary["review_count"] = getattr(obj, "_seller_review_count", None) or 0
        return summary

    def get_moderation_reason(self, obj):
        return obj.moderation_reason if obj.seller_id == self.context["request"].user.pk else ""

    def get_is_favourite(self, obj):
        user = self.context["request"].user
        return bool(user.is_authenticated and getattr(obj, "_is_favourite", False))

    def validate_description(self, value):
        if not value.strip():
            raise serializers.ValidationError("Description cannot be blank.")
        return value

    def validate_status(self, value):
        """Only the seller-settable statuses may be written.

        ``reserved`` and ``sold`` belong to the order state machine, and an
        item that the machine currently owns cannot be relisted by hand.
        """

        if value not in Listing.SELLER_SETTABLE_STATUSES:
            raise serializers.ValidationError(f"Status must be one of: {', '.join(Listing.SELLER_SETTABLE_STATUSES)}.")
        if self.instance is not None and self.instance.status not in Listing.SELLER_SETTABLE_STATUSES:
            raise serializers.ValidationError(f"A '{self.instance.status}' listing is managed by its orders and cannot be changed here.")
        return value
