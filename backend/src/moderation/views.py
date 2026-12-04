from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from config.exceptions import Conflict
from interactions.models import Comment
from marketplace.models import Listing
from marketplace.views import ListingQueryMixin
from .models import ModerationEvent
from .permissions import IsContentModerator
from .serializers import ManagedCommentSerializer, ManagedListingSerializer, ModerationActionSerializer, ModerationEventSerializer


def filter_visibility(qs, params):
    visibility = params.get("visibility", "all")
    if visibility not in ("all", "visible", "hidden"):
        raise ValidationError({"visibility": "Choose all, visible or hidden."})
    return qs if visibility == "all" else qs.filter(moderation_hidden=visibility == "hidden")


class ManagedListingsView(ListingQueryMixin, generics.ListAPIView):
    permission_classes = [IsContentModerator]
    serializer_class = ManagedListingSerializer

    def get_queryset(self):
        qs = self.filter_by_status(filter_visibility(super().get_queryset(), self.request.query_params))
        term = self.request.query_params.get("q", "").strip()
        if term:
            qs = qs.filter(Q(title__icontains=term) | Q(seller__username__icontains=term))
        return qs


class ManagedCommentsView(generics.ListAPIView):
    permission_classes = [IsContentModerator]
    serializer_class = ManagedCommentSerializer

    def get_queryset(self):
        qs = filter_visibility(Comment.objects.select_related("sender", "listing"), self.request.query_params)
        term = self.request.query_params.get("q", "").strip()
        if term:
            qs = qs.filter(Q(content__icontains=term) | Q(sender__username__icontains=term) | Q(listing__title__icontains=term))
        return qs.order_by("-created_at", "-comment_id")


class ModerationActionView(APIView):
    permission_classes = [IsContentModerator]
    model = Listing
    target_type = "listing"

    @transaction.atomic
    def post(self, request, target_id):
        serializer = ModerationActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target = get_object_or_404(self.model.objects.select_for_update(), pk=target_id)
        action = serializer.validated_data["action"]
        hidden = action == "hide"
        if target.moderation_hidden == hidden:
            raise Conflict("This content has already been hidden." if hidden else "This content has already been restored.")
        target.moderation_hidden = hidden
        target.moderation_reason = serializer.validated_data["reason"]
        target.save(update_fields=["moderation_hidden", "moderation_reason"])
        event = ModerationEvent.objects.create(
            actor=request.user, target_type=self.target_type, target_id=target.pk,
            target_label=(target.title if self.target_type == "listing" else target.content)[:200],
            action=action, reason=target.moderation_reason,
        )
        return Response(ModerationEventSerializer(event).data)


class CommentModerationActionView(ModerationActionView):
    model = Comment
    target_type = "comment"


class ModerationHistoryView(generics.ListAPIView):
    permission_classes = [IsContentModerator]
    serializer_class = ModerationEventSerializer
    queryset = ModerationEvent.objects.select_related("actor")
