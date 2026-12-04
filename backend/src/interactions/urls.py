"""Comment and favourite routes, each accepting an optional trailing slash."""

from django.urls import re_path

from .views import CommentListCreateView, FavouriteToggleView, MyFavouritesView

urlpatterns = [
    re_path(r"^listings/(?P<listing_id>[0-9]+)/comments/?$", CommentListCreateView.as_view()),
    re_path(r"^listings/(?P<listing_id>[0-9]+)/favourite/?$", FavouriteToggleView.as_view()),
    re_path(r"^me/favourites/?$", MyFavouritesView.as_view()),
]
