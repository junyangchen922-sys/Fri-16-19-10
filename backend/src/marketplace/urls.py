"""Marketplace routes, each accepting an optional trailing slash."""

from django.urls import re_path

from .views import BookLookupView, CategoryListView, ListingDetailView, ListingListCreateView, MyListingsView

urlpatterns = [
    re_path(r"^categories/?$", CategoryListView.as_view()),
    re_path(r"^books/lookup/?$", BookLookupView.as_view()),
    re_path(r"^listings/?$", ListingListCreateView.as_view()),
    re_path(r"^listings/(?P<listing_id>[0-9]+)/?$", ListingDetailView.as_view()),
    re_path(r"^me/listings/?$", MyListingsView.as_view()),
]
