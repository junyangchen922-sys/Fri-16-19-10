from rest_framework import serializers

from interactions.models import Comment
from marketplace.serializers import ListingSerializer
from .models import ModerationEvent


class ManagedListingSerializer(ListingSerializer):
    """Uses the normal resolved images, description and seller block for review."""

    moderation_reason = serializers.CharField(read_only=True)


class ManagedCommentSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source="sender.username", read_only=True)
    listing_title = serializers.CharField(source="listing.title", read_only=True)
    listing_hidden = serializers.BooleanField(source="listing.moderation_hidden", read_only=True)

    class Meta:
        model = Comment
        fields = ["comment_id", "content", "sender_name", "listing_id", "listing_title", "listing_hidden",
                  "moderation_hidden", "moderation_reason", "created_at"]
        read_only_fields = fields


class ModerationActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["hide", "restore"])
    reason = serializers.CharField(max_length=500, allow_blank=False, trim_whitespace=True)

    def to_internal_value(self, data):
        if isinstance(data, dict) and set(data) - {"action", "reason"}:
            raise serializers.ValidationError({"non_field_errors": ["Only action and reason may be submitted."]})
        return super().to_internal_value(data)


class ModerationEventSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.username", read_only=True)

    class Meta:
        model = ModerationEvent
        fields = ["id", "actor_name", "target_type", "target_id", "target_label", "action", "reason", "created_at"]
        read_only_fields = fields
