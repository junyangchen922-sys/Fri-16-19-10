"""Order routes, each accepting an optional trailing slash."""

from django.urls import re_path

from .views import MyPurchasesView, MySalesView, OrderCreateView, OrderDetailView, OrderReviewView, OrderTransitionView

urlpatterns = [
    re_path(r"^orders/?$", OrderCreateView.as_view()),
    re_path(r"^orders/(?P<order_id>[0-9]+)/?$", OrderDetailView.as_view()),
    re_path(r"^orders/(?P<order_id>[0-9]+)/transitions/?$", OrderTransitionView.as_view()),
    re_path(r"^orders/(?P<order_id>[0-9]+)/review/?$", OrderReviewView.as_view()),
    re_path(r"^me/purchases/?$", MyPurchasesView.as_view()),
    re_path(r"^me/sales/?$", MySalesView.as_view()),
]
