from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import Address, User, UserProfile


def user_summary(user, request=None):
    """Compact author block reused by every serializer that names a user.

    ``avatar`` resolves an uploaded photo or an external link to one URL, while
    ``avatar_url`` stays the raw column so existing clients keep working.
    """

    profile = getattr(user, "profile", None)
    return {
        "user_id": user.user_id,
        "username": user.username,
        "display_name": profile.display_name if profile else "",
        "avatar_url": profile.avatar_url if profile else "",
        "avatar": profile.avatar(request) if profile else "",
    }


def seller_rating(user_id):
    """Average rating and review count for a seller, or ``(None, 0)``.

    Imported lazily so ``accounts`` keeps no import-time dependency on the
    ``orders`` app.
    """

    from django.db.models import Avg, Count

    from orders.models import OrderReview

    aggregate = OrderReview.objects.filter(order__seller_id=user_id).aggregate(average=Avg("rating"), total=Count("review_id"))
    average = aggregate["average"]
    return (round(float(average), 2) if average is not None else None, aggregate["total"])


class ProfileSerializer(serializers.ModelSerializer):
    """Read shape for a profile.

    ``avatar`` is the field a client renders; ``avatar_url`` and
    ``avatar_file_id`` are the two raw sources behind it.
    """

    avatar = serializers.SerializerMethodField()

    class Meta:
        model = UserProfile
        fields = ["display_name", "phone", "location", "bio", "avatar", "avatar_url", "avatar_file_id", "new_device_alerts", "password_updated_at"]
        read_only_fields = ["avatar_url", "avatar_file_id", "password_updated_at"]

    def get_avatar(self, obj):
        return obj.avatar(self.context.get("request"))


class UserSerializer(serializers.ModelSerializer):
    profile = ProfileSerializer(read_only=True)
    can_moderate = serializers.SerializerMethodField()
    seller_rating = serializers.SerializerMethodField()
    seller_review_count = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["user_id", "username", "email", "created_at", "last_login", "profile", "can_moderate", "seller_rating", "seller_review_count"]
        read_only_fields = fields

    def get_can_moderate(self, obj):
        from moderation.permissions import can_moderate
        return can_moderate(obj)

    def _rating(self, obj):
        if not hasattr(self, "_rating_cache"):
            self._rating_cache = {}
        if obj.user_id not in self._rating_cache:
            self._rating_cache[obj.user_id] = seller_rating(obj.user_id)
        return self._rating_cache[obj.user_id]

    def get_seller_rating(self, obj):
        return self._rating(obj)[0]

    def get_seller_review_count(self, obj):
        return self._rating(obj)[1]


class MeUpdateSerializer(serializers.Serializer):
    """``PATCH /auth/me``: the profile fields plus the account's email address.

    Email lives on ``User`` and the rest on ``UserProfile``, so this serializer
    validates both halves together and writes them in one call rather than
    making the client patch two endpoints.
    """

    email = serializers.EmailField(required=False)
    display_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    location = serializers.CharField(max_length=255, required=False, allow_blank=True)
    bio = serializers.CharField(max_length=500, required=False, allow_blank=True)
    avatar_url = serializers.URLField(required=False, allow_blank=True)
    new_device_alerts = serializers.BooleanField(required=False)
    avatar_file_id = serializers.IntegerField(required=False, allow_null=True)

    PROFILE_FIELDS = ["display_name", "phone", "location", "bio", "avatar_url", "avatar_file_id", "new_device_alerts"]

    def validate_avatar_file_id(self, value):
        """Only the caller's own upload may become their avatar.

        Sending ``null`` clears the uploaded avatar and falls back to whatever
        ``avatar_url`` holds.
        """

        if value is None:
            return None
        from uploads.serializers import resolve_owned_files

        resolve_owned_files(self.context["user"], [value])
        return value

    def validate_email(self, value):
        value = value.lower()
        user = self.context["user"]
        if User.objects.filter(email__iexact=value).exclude(pk=user.pk).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def save(self, **kwargs):
        user = self.context["user"]
        data = self.validated_data
        if "email" in data and data["email"] != user.email:
            user.email = data["email"]
            user.save(update_fields=["email"])
        profile, _ = UserProfile.objects.get_or_create(user=user)
        changed = [field for field in self.PROFILE_FIELDS if field in data]
        for field in changed:
            setattr(profile, field, data[field])
        if changed:
            profile.save(update_fields=changed)
        return user


class PasswordChangeSerializer(serializers.Serializer):
    """``POST /auth/password``.

    The current password is required so a hijacked session cannot lock the
    owner out, and the new password goes through the project's configured
    validators rather than a bare length check.
    """

    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, min_length=8, trim_whitespace=False)
    new_password_confirmation = serializers.CharField(write_only=True, min_length=8, trim_whitespace=False)

    def validate_current_password(self, value):
        if not self.context["user"].check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirmation"]:
            raise serializers.ValidationError({"new_password_confirmation": "Passwords do not match."})
        if attrs.get("current_password") == attrs["new_password"]:
            raise serializers.ValidationError({"new_password": "New password must differ from the current password."})
        try:
            validate_password(attrs["new_password"], self.context["user"])
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"new_password": list(exc.messages)}) from exc
        return attrs


class AddressSerializer(serializers.ModelSerializer):
    """``is_default`` is read-only: promotion goes through its own endpoint so
    the partial unique constraint is always cleared and set in one place."""

    class Meta:
        model = Address
        fields = [
            "address_id",
            "recipient_name",
            "phone",
            "line1",
            "line2",
            "city",
            "state_region",
            "postcode",
            "country",
            "is_default",
            "created_at",
        ]
        read_only_fields = ["address_id", "is_default", "created_at"]


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8, trim_whitespace=False)
    password_confirmation = serializers.CharField(write_only=True, min_length=8, trim_whitespace=False)
    display_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    location = serializers.CharField(max_length=255, required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirmation"]:
            raise serializers.ValidationError({"password_confirmation": "Passwords do not match."})
        try:
            validate_password(attrs["password"], User(username=attrs["username"], email=attrs["email"]))
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from exc
        return attrs

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("A user with this username already exists.")
        return value

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        from .security import resolve_user

        account = resolve_user(attrs["username"])
        user = authenticate(username=account.username if account else attrs["username"], password=attrs["password"])
        if user is None:
            raise serializers.ValidationError("Invalid credentials.")
        attrs["user"] = user
        return attrs
