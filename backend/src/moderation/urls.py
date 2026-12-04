from django.urls import re_path
from .views import ManagedListingsView, ManagedCommentsView, ModerationActionView, CommentModerationActionView, ModerationHistoryView

urlpatterns = [
    re_path(r"^listings/?$", ManagedListingsView.as_view()),
    re_path(r"^comments/?$", ManagedCommentsView.as_view()),
    re_path(r"^listings/(?P<target_id>[0-9]+)/actions/?$", ModerationActionView.as_view()),
    re_path(r"^comments/(?P<target_id>[0-9]+)/actions/?$", CommentModerationActionView.as_view()),
    re_path(r"^history/?$", ModerationHistoryView.as_view()),
]
