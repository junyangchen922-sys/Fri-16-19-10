"""Authentication routes.

Every route is registered with an optional trailing slash so ``/auth/me`` and
``/auth/me/`` reach the same view; the React client sends the shorter form.
"""

from django.urls import re_path

from .views import CsrfView, LoginView, LogoutView, MeView, PasswordChangeView, RegisterView

from .mfa_views import MFAConfirmView, MFADisableView, MFALoginView, MFASettingsView

urlpatterns = [
    re_path(r"^mfa/?$", MFASettingsView.as_view()),
    re_path(r"^mfa/confirm/?$", MFAConfirmView.as_view()),
    re_path(r"^mfa/disable/?$", MFADisableView.as_view()),
    re_path(r"^login/mfa/?$", MFALoginView.as_view()),
    re_path(r"^csrf/?$", CsrfView.as_view()),
    re_path(r"^register/?$", RegisterView.as_view()),
    re_path(r"^login/?$", LoginView.as_view()),
    re_path(r"^logout/?$", LogoutView.as_view()),
    re_path(r"^me/?$", MeView.as_view()),
    re_path(r"^password/?$", PasswordChangeView.as_view()),
]
