from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Order
from .serializers import OrderCreateSerializer, OrderReviewSerializer, OrderSerializer, OrderTransitionSerializer
from .services import actor_role, apply_transition, place_order, submit_review


def order_queryset():
    """Every order route reads through this to keep the joins in one place."""

    return Order.objects.select_related(
        "listing",
        "buyer",
        "buyer__profile",
        "buyer__profile__avatar_file",
        "seller",
        "seller__profile",
        "seller__profile__avatar_file",
        "review",
    ).prefetch_related("listing__images", "listing__images__file", "events__actor__profile", "events__actor__profile__avatar_file")


class OrderListMixin:
    serializer_class = OrderSerializer

    def filter_by_status(self, qs):
        requested = self.request.query_params.get("status")
        if not requested:
            return qs
        if requested not in dict(Order.Status.choices):
            raise ValidationError({"status": f"Status must be one of: {', '.join(dict(Order.Status.choices))}."})
        return qs.filter(status=requested)


class OrderCreateView(APIView):
    """``POST /orders``: place an order and reserve the listing."""

    def post(self, request):
        serializer = OrderCreateSerializer(data=request.data, context={"user": request.user})
        serializer.is_valid(raise_exception=True)
        order = place_order(
            buyer=request.user,
            listing=serializer.validated_data["listing_id"],
            address=serializer.validated_data["address_id"],
        )
        return Response(OrderSerializer(order_queryset().get(pk=order.pk)).data, status=status.HTTP_201_CREATED)


class MyPurchasesView(OrderListMixin, generics.ListAPIView):
    def get_queryset(self):
        return self.filter_by_status(order_queryset().filter(buyer=self.request.user))


class MySalesView(OrderListMixin, generics.ListAPIView):
    def get_queryset(self):
        return self.filter_by_status(order_queryset().filter(seller=self.request.user))


class OrderParticipantMixin:
    """Resolves an order for a participant.

    An order that exists but belongs to two other people is 403, matching the
    project's rule that 403 means "signed in, not entitled"; an id that does
    not exist is 404.
    """

    def get_order(self, order_id, lock=False):
        queryset = Order.objects.all()
        if lock:
            queryset = queryset.select_for_update()
        order = get_object_or_404(queryset, pk=order_id)
        if actor_role(order, self.request.user) is None:
            raise PermissionDenied("Only the buyer or the seller can access this order.")
        return order


class OrderDetailView(OrderParticipantMixin, APIView):
    def get(self, request, order_id):
        self.get_order(order_id)
        return Response(OrderSerializer(order_queryset().get(pk=order_id)).data)


class OrderTransitionView(OrderParticipantMixin, APIView):
    """``POST /orders/{id}/transitions``: ``pay``, ``ship``, ``confirm``, ``cancel``, ``refund`` or ``approve_refund``."""

    @transaction.atomic
    def post(self, request, order_id):
        serializer = OrderTransitionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = self.get_order(order_id, lock=True)
        apply_transition(
            order=order,
            actor=request.user,
            action=serializer.validated_data["action"],
            note=serializer.validated_data.get("note", ""),
        )
        return Response(OrderSerializer(order_queryset().get(pk=order_id)).data)


class OrderReviewView(OrderParticipantMixin, APIView):
    """``POST /orders/{id}/review``: rate the seller and complete the order."""

    @transaction.atomic
    def post(self, request, order_id):
        serializer = OrderReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = self.get_order(order_id, lock=True)
        submit_review(
            order=order,
            actor=request.user,
            rating=serializer.validated_data["rating"],
            comment=serializer.validated_data.get("comment", ""),
        )
        return Response(OrderSerializer(order_queryset().get(pk=order_id)).data, status=status.HTTP_201_CREATED)
