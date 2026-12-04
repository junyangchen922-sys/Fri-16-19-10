from django.conf import settings
from django.contrib.auth import login, logout, update_session_auth_hash
from django.db import transaction
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import generics, permissions, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Address, MFADevice, User, UserProfile
from .security import AttemptGuard, resolve_user
from .serializers import (
    AddressSerializer,
    LoginSerializer,
    MeUpdateSerializer,
    PasswordChangeSerializer,
    RegisterSerializer,
    UserSerializer,
    seller_rating,
)


def me_payload(user, request=None):
    """The ``/auth/me`` body, always read back with the profile joined.

    The request is threaded through so an uploaded avatar comes back as an
    absolute URL; the React client runs on a different port from the API and
    could not resolve a bare ``/media/...`` path.
    """

    joined = User.objects.select_related("profile", "profile__avatar_file").get(pk=user.pk)
    return UserSerializer(joined, context={"request": request}).data


class PublicAuthView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        # DRF's regular SessionAuthentication skips CSRF for anonymous users.
        SessionAuthentication().enforce_csrf(request)

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "no-store"
        return response


class RegisterView(PublicAuthView):

    @transaction.atomic
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = User.objects.create_user(data["username"], data["email"], data["password"])
        UserProfile.objects.create(
            user=user,
            display_name=data.get("display_name", ""),
            phone=data.get("phone", ""),
            location=data.get("location", ""),
            password_updated_at=timezone.now(),
        )
        return Response({"detail": "Account created successfully.", "user": me_payload(user, request)}, status=status.HTTP_201_CREATED)


class LoginView(PublicAuthView):
    @transaction.atomic
    def post(self, request):
        raw_identifier = request.data.get("username", "") if hasattr(request.data, "get") else ""
        # Match DRF CharField coercion/whitespace normalization before choosing
        # the failure bucket, so padded aliases cannot bypass account lockout.
        identifier = str(raw_identifier).strip() if isinstance(raw_identifier, (str, int, float)) else ""
        account = resolve_user(identifier)
        guard = AttemptGuard(request, account)
        blocked = guard.blocked()
        if blocked is not None:
            return blocked
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            return guard.fail() or Response(serializer.errors, status=400)
        user = User.objects.select_for_update().get(pk=serializer.validated_data["user"].pk)
        device = MFADevice.objects.filter(user=user, enabled=True).first()
        if device:
            # Discard any older login/challenge in this browser before step two.
            request.session.flush()
            request.session["mfa_pending"] = {
                "user_id": user.pk, "auth_hash": user.get_session_auth_hash(),
                "created_at": timezone.now().timestamp(),
            }
            return Response({"mfa_required": True, "expires_in": settings.MFA_CHALLENGE_SECONDS})
        guard.success()
        login(request, user)
        return Response({"user": me_payload(user, request)})


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response({"detail": "Logged out successfully."})


class MeView(APIView):
    def get(self, request):
        return Response(me_payload(request.user, request))

    def patch(self, request):
        serializer = MeUpdateSerializer(data=request.data, partial=True, context={"user": request.user})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(me_payload(request.user, request))


class PasswordChangeView(APIView):
    """``POST /auth/password``.

    Changing a password rotates Django's session hash, so the session is
    refreshed here; without that the caller would be logged out by their own
    successful request.
    """

    @transaction.atomic
    def post(self, request):
        guard = AttemptGuard(request, request.user)
        blocked = guard.blocked()
        if blocked is not None:
            return blocked
        user = User.objects.select_for_update().get(pk=request.user.pk)
        serializer = PasswordChangeSerializer(data=request.data, context={"user": user})
        if not serializer.is_valid():
            if "current_password" in serializer.errors:
                return guard.fail() or Response(serializer.errors, status=400)
            return Response(serializer.errors, status=400)
        guard.success()
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.password_updated_at = timezone.now()
        profile.save(update_fields=["password_updated_at"])
        update_session_auth_hash(request, user)
        return Response({"detail": "Password updated successfully.", "password_updated_at": profile.password_updated_at})


class AddressQuerysetMixin:
    """Scopes every address route to the caller.

    An address that belongs to somebody else answers 404 rather than 403: the
    address book is private, so confirming that an id exists would already leak
    something.
    """

    serializer_class = AddressSerializer

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)


class AddressListCreateView(AddressQuerysetMixin, generics.ListCreateAPIView):
    @transaction.atomic
    def perform_create(self, serializer):
        first_address = not Address.objects.filter(user=self.request.user).exists()
        address = serializer.save(user=self.request.user, is_default=first_address)
        return address


class AddressDetailView(AddressQuerysetMixin, generics.RetrieveUpdateDestroyAPIView):
    lookup_field = "address_id"


class AddressDefaultView(AddressQuerysetMixin, generics.GenericAPIView):
    lookup_field = "address_id"

    def post(self, request, address_id):
        address = self.get_object()
        address.make_default()
        return Response(AddressSerializer(address).data)


class AccountSummaryView(APIView):
    """``GET /me/summary``: the numbers the account sidebar and overview print.

    Cancelled orders are left out of the counts because they never happened;
    the lists still return them under ``?status=cancelled``.
    """

    def get(self, request):
        from interactions.models import Favourite
        from marketplace.models import Listing
        from orders.models import Order

        user = request.user
        profile, _ = UserProfile.objects.get_or_create(user=user)
        sales = Order.objects.filter(seller=user).exclude(status=Order.Status.CANCELLED)
        month_start = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        paid_statuses = [Order.Status.TO_SHIP, Order.Status.TO_RECEIVE, Order.Status.TO_REVIEW, Order.Status.COMPLETED]
        rating, review_count = seller_rating(user.user_id)
        return Response(
            {
                "for_sale": Listing.objects.filter(seller=user).exclude(status=Listing.Status.SOLD).count(),
                "sold": sales.count(),
                "purchased": Order.objects.filter(buyer=user).exclude(status=Order.Status.CANCELLED).count(),
                "saved": Favourite.objects.filter(user=user, listing__moderation_hidden=False).count(),
                "sold_this_month": sales.filter(status__in=paid_statuses, created_at__gte=month_start).count(),
                "profile_completeness": {
                    "percent": profile.completeness(),
                    "missing_fields": profile.missing_fields(),
                },
                "seller_rating": rating,
                "seller_review_count": review_count,
            }
        )


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({"csrfToken": get_token(request)})
