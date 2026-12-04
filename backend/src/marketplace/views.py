from django.db import transaction
from django.db.models import Avg, Count, Exists, OuterRef, Q, Subquery
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from config.exceptions import Conflict
from interactions.models import Favourite

from .book_lookup import BookLookupUnavailable, lookup_book, normalize_isbn
from .models import Category, Listing
from .serializers import CategorySerializer, ListingSerializer


class CategoryListView(generics.ListAPIView):
    queryset = Category.objects.all().order_by("category_name")
    serializer_class = CategorySerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None


class BookLookupView(APIView):
    """Optional ISBN assistance; failed lookups never block manual publishing."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        isbn = normalize_isbn(request.query_params.get("isbn"))
        if not isbn:
            raise ValidationError({"isbn": "Enter a valid 10 or 13 character ISBN."})
        try:
            book, cached = lookup_book(isbn)
        except BookLookupUnavailable:
            return Response({"detail": "Book lookup is unavailable. You can still enter the listing manually."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        if book is None:
            return Response({"detail": "No book was found for this ISBN. You can still enter the listing manually."}, status=status.HTTP_404_NOT_FOUND)
        return Response({**book, "cached": cached})


def seller_rating_annotations():
    """Correlated subqueries for a seller's average rating and review count.

    They ride along on the listing query so a page of results costs the same
    number of queries as a single listing.
    """

    from orders.models import OrderReview

    reviews = OrderReview.objects.filter(order__seller=OuterRef("seller"))
    return {
        "_seller_rating": Subquery(reviews.values("order__seller").annotate(average=Avg("rating")).values("average")[:1]),
        "_seller_review_count": Subquery(reviews.values("order__seller").annotate(total=Count("review_id")).values("total")[:1]),
    }


class ListingQueryMixin:
    def get_queryset(self):
        qs = (
            Listing.objects.select_related("seller", "seller__profile", "seller__profile__avatar_file", "category")
            .prefetch_related("images", "images__file")
            .annotate(**seller_rating_annotations())
        )
        user = self.request.user
        if user.is_authenticated:
            qs = qs.annotate(_is_favourite=Exists(Favourite.objects.filter(user=user, listing=OuterRef("pk"))))
        return qs

    def filter_by_status(self, qs):
        """Apply ``?status=`` after checking it against the model's choices."""

        requested = self.request.query_params.get("status")
        if not requested:
            return qs
        if requested not in dict(Listing.Status.choices):
            raise ValidationError({"status": f"Status must be one of: {', '.join(dict(Listing.Status.choices))}."})
        return qs.filter(status=requested)


class ListingListCreateView(ListingQueryMixin, generics.ListCreateAPIView):
    """The public browse list, which shows ``active`` listings only.

    Drafts belong to their owner and reserved or sold items are off the market,
    so all three are excluded here; ``GET /me/listings`` is where a seller sees
    them.
    """

    serializer_class = ListingSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset().filter(status=Listing.Status.ACTIVE, moderation_hidden=False)
        query = self.request.query_params.get("q", "").strip()
        category = self.request.query_params.get("category")
        if query:
            qs = qs.filter(title__icontains=query)
        if category:
            try:
                qs = qs.filter(category_id=int(category))
            except (TypeError, ValueError):
                raise ValidationError({"category": "Category filter must be a numeric category id."})
        ordering = self.request.query_params.get("ordering", "")
        if ordering not in ("", "price"):
            raise ValidationError({"ordering": "Ordering must be 'price' or omitted."})
        if ordering == "price":
            # Sort the full filtered queryset before pagination. Break price
            # ties by primary key so page boundaries stay deterministic.
            qs = qs.order_by("price", "listing_id")
        return qs

    @transaction.atomic
    def perform_create(self, serializer):
        serializer.save(seller=self.request.user)


class ListingDetailView(ListingQueryMixin, generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ListingSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = "listing_id"

    def get_queryset(self):
        return super().get_queryset().filter(Q(seller=self.request.user) | (~Q(status=Listing.Status.DRAFT) & Q(moderation_hidden=False)))

    def perform_update(self, serializer):
        if serializer.instance.seller_id != self.request.user.user_id:
            raise PermissionDenied("Only the seller can update this listing.")
        if serializer.instance.status not in Listing.SELLER_SETTABLE_STATUSES:
            raise Conflict("A reserved or sold listing cannot be edited while its order is in progress.")
        serializer.save()

    def perform_destroy(self, instance):
        if instance.seller_id != self.request.user.user_id:
            raise PermissionDenied("Only the seller can delete this listing.")
        if instance.orders.exists():
            # Order.listing is PROTECT, so the delete would raise anyway; a 409
            # explains why instead of surfacing a database error.
            raise Conflict("This listing has orders and cannot be deleted.")
        instance.delete()


class MyListingsView(ListingQueryMixin, generics.ListAPIView):
    """The seller's own listings in every status, filterable with ``?status=``."""

    serializer_class = ListingSerializer

    def get_queryset(self):
        return self.filter_by_status(super().get_queryset().filter(seller=self.request.user))
