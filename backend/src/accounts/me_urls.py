"""Account-centre routes that hang off ``/api/v1/me`` rather than ``/auth``.

They live in a second module because ``accounts.urls`` is mounted under
``/api/v1/auth/`` and these paths need the bare ``/api/v1/`` prefix.
"""

from django.urls import re_path

from .views import AccountSummaryView, AddressDefaultView, AddressDetailView, AddressListCreateView

urlpatterns = [
    re_path(r"^me/summary/?$", AccountSummaryView.as_view()),
    re_path(r"^me/addresses/?$", AddressListCreateView.as_view()),
    re_path(r"^me/addresses/(?P<address_id>[0-9]+)/?$", AddressDetailView.as_view()),
    re_path(r"^me/addresses/(?P<address_id>[0-9]+)/default/?$", AddressDefaultView.as_view()),
]
