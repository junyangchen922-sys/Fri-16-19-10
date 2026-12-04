from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from marketplace.models import Listing
from marketplace.serializers import ListingSerializer
from .models import Comment, Favourite
from .serializers import CommentSerializer


class CommentListCreateView(generics.ListCreateAPIView):
    serializer_class = CommentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        get_object_or_404(Listing.objects.filter(Q(moderation_hidden=False) | Q(seller=self.request.user)), pk=self.kwargs["listing_id"])
        return Comment.objects.filter(listing_id=self.kwargs["listing_id"], moderation_hidden=False).select_related("sender", "sender__profile", "sender__profile__avatar_file")

    def perform_create(self, serializer):
        listing = get_object_or_404(Listing, listing_id=self.kwargs["listing_id"], moderation_hidden=False)
        serializer.save(listing=listing, sender=self.request.user)




class FavouriteToggleView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, listing_id):
        listing = get_object_or_404(Listing, listing_id=listing_id, moderation_hidden=False)
        favourite, _ = Favourite.objects.get_or_create(user=request.user, listing=listing)
        return Response({"favourited": True, "favourite_id": favourite.favourite_id})

    def delete(self, request, listing_id):
        Favourite.objects.filter(user=request.user, listing_id=listing_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyFavouritesView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ListingSerializer

    def get_queryset(self):
        user = self.request.user
        return (
            Listing.objects.filter(favourited_by__user=user, moderation_hidden=False)
            .select_related("seller", "seller__profile", "seller__profile__avatar_file", "category")
            .prefetch_related("images", "images__file")
            .annotate(_is_favourite=Exists(Favourite.objects.filter(user=user, listing=OuterRef("pk"))))
        )
