from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.utils.crypto import salted_hmac
from django.db import models, transaction


class UserManager(BaseUserManager):
    def create_user(self, username, email, password=None, **extra_fields):
        if not username:
            raise ValueError("Username is required.")
        if not email:
            raise ValueError("Email is required.")
        user = self.model(username=username, email=self.normalize_email(email).lower(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(username, email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    user_id = models.BigAutoField(primary_key=True)
    username = models.CharField(max_length=150, unique=True, db_index=True)
    email = models.EmailField(unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    auth_version = models.PositiveIntegerField(default=0)

    objects = UserManager()
    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = ["email"]

    def _get_session_auth_hash(self, secret=None):
        # Changing MFA settings revokes other sessions and pending challenges.
        return salted_hmac(
            "accounts.User.session", f"{self.password}:{self.auth_version}",
            secret=secret, algorithm="sha256",
        ).hexdigest()

    def __str__(self):
        return self.username


class UserProfile(models.Model):
    """Profile columns that the assignment ERD keeps off the ``USERS`` table.

    ``password_updated_at`` and ``new_device_alerts`` live here rather than on
    ``User`` so the drawn ``USERS`` table keeps exactly the columns the ERD
    shows while the account-centre security panel still has somewhere to read
    its facts from.
    """

    COMPLETENESS_FIELDS = ["display_name", "phone", "location", "bio", "avatar_url"]

    user = models.OneToOneField(User, primary_key=True, on_delete=models.PROTECT, related_name="profile")
    display_name = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    location = models.CharField(max_length=255, blank=True)
    bio = models.TextField(blank=True, max_length=500)
    avatar_url = models.URLField(blank=True)
    avatar_file = models.ForeignKey("uploads.MediaFile", on_delete=models.SET_NULL, null=True, blank=True, related_name="avatar_profiles")
    new_device_alerts = models.BooleanField(default=True)
    password_updated_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.display_name or self.user.username

    def avatar(self, request=None):
        """The avatar clients render, uploaded photo first, then an external link."""

        if self.avatar_file_id:
            from uploads.serializers import absolute_media_url

            return absolute_media_url(self.avatar_file.file, request)
        return self.avatar_url

    def missing_fields(self):
        """Names of the completeness fields that are still blank.

        ``avatar_url`` keeps its name in the list because that is the field the
        overview panel labels, but an uploaded avatar satisfies it just as well
        as a link does.
        """

        if self.avatar_file_id:
            return [name for name in self.COMPLETENESS_FIELDS if name != "avatar_url" and not (getattr(self, name) or "").strip()]
        return [name for name in self.COMPLETENESS_FIELDS if not (getattr(self, name) or "").strip()]

    def completeness(self):
        """Percentage of the completeness fields that carry a value."""

        total = len(self.COMPLETENESS_FIELDS)
        return round((total - len(self.missing_fields())) * 100 / total)


class Address(models.Model):
    """A delivery address in the signed-in user's address book.

    Exactly one row per user may carry ``is_default``; the partial unique
    constraint enforces that in the database rather than trusting the views.
    """

    address_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="addresses")
    recipient_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=32)
    line1 = models.CharField(max_length=255)
    line2 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100)
    state_region = models.CharField(max_length=100)
    postcode = models.CharField(max_length=20)
    country = models.CharField(max_length=100, default="Australia")
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_default", "-created_at", "-address_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(is_default=True),
                name="unique_default_address_per_user",
            )
        ]

    def __str__(self):
        return f"{self.recipient_name}, {self.line1}, {self.city}"

    def render(self):
        """One-line rendering stored on an order as ``shipping_snapshot``."""

        parts = [self.recipient_name, self.phone, self.line1, self.line2, self.city, self.state_region, self.postcode, self.country]
        return ", ".join(part for part in parts if part)

    @transaction.atomic
    def make_default(self):
        """Promote this address, clearing the previous default first.

        The clear happens before the set so the partial unique index never sees
        two defaults, which would abort the transaction on PostgreSQL.
        """

        Address.objects.filter(user_id=self.user_id, is_default=True).exclude(pk=self.pk).update(is_default=False)
        if not self.is_default:
            self.is_default = True
            self.save(update_fields=["is_default"])
        return self

    @transaction.atomic
    def delete(self, *args, **kwargs):
        """Delete the address, promoting the next one when it was the default."""

        was_default = self.is_default
        user_id = self.user_id
        result = super().delete(*args, **kwargs)
        if was_default:
            successor = Address.objects.filter(user_id=user_id).order_by("-created_at", "-address_id").first()
            if successor is not None:
                successor.make_default()
        return result


class AuthAttempt(models.Model):
    """Persistent, shared failure buckets; keys are HMACs, not raw IPs or names."""

    key = models.CharField(max_length=64, primary_key=True)
    failures = models.PositiveIntegerField(default=0)
    window_started_at = models.DateTimeField()
    locked_until = models.DateTimeField(null=True, blank=True)


class MFADevice(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="mfa_device")
    encrypted_secret = models.TextField()
    enabled = models.BooleanField(default=False)
    last_used_step = models.BigIntegerField(default=-1)
    recovery_hashes = models.JSONField(default=list)
