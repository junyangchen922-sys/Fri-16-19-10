"""Upload routes, each accepting an optional trailing slash."""

from django.urls import re_path

from .views import UploadCreateView, UploadDetailView

urlpatterns = [
    re_path(r"^uploads/?$", UploadCreateView.as_view()),
    re_path(r"^uploads/(?P<file_id>[0-9]+)/?$", UploadDetailView.as_view()),
]
