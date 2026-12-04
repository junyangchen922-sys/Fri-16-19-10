from rest_framework import serializers

from accounts.serializers import user_summary

from .models import Comment


class CommentSerializer(serializers.ModelSerializer):
    sender = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Comment
        fields = ["comment_id", "sender", "content", "created_at"]
        read_only_fields = ["comment_id", "sender", "created_at"]

    def get_sender(self, obj):
        """Same author block every other serializer sends, avatar included."""

        return user_summary(obj.sender, self.context.get("request"))

    def validate_content(self, value):
        if not value.strip():
            raise serializers.ValidationError("Comment cannot be blank.")
        return value.strip()
