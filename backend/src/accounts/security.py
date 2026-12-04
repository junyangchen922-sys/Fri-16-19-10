"""Server-side failure limits and encrypted, replay-resistant TOTP credentials."""

import base64
import hashlib
import math
import secrets
import time
from datetime import timedelta

import pyotp
from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone
from django.utils.crypto import salted_hmac
from rest_framework.response import Response

from .models import AuthAttempt, User


def resolve_user(identifier):
    return (User.objects.filter(username__iexact=identifier).first()
            or User.objects.filter(email__iexact=identifier).first())


class AttemptGuard:
    """Construct inside transaction.atomic; keep locks until the outcome is saved.

    REMOTE_ADDR is intentional: never trust a caller's X-Forwarded-For. A trusted
    reverse proxy must configure the actual client address before Django.
    """

    def __init__(self, request, user=None):
        now = timezone.now()
        keys = [("ip:" + request.META.get("REMOTE_ADDR", "unknown"), settings.AUTH_IP_FAILURE_LIMIT, False)]
        if user:
            keys.append((f"account:{user.pk}", settings.AUTH_FAILURE_LIMIT, True))
        self.buckets = []
        for value, limit, reset_on_success in sorted(keys):
            key = salted_hmac("accounts.attempts", value, algorithm="sha256").hexdigest()
            AuthAttempt.objects.get_or_create(key=key, defaults={"window_started_at": now})
            bucket = AuthAttempt.objects.select_for_update().get(key=key)
            if (bucket.locked_until and bucket.locked_until <= now) or (
                not bucket.locked_until and (now - bucket.window_started_at).total_seconds() >= settings.AUTH_LOCK_SECONDS
            ):
                bucket.failures, bucket.locked_until, bucket.window_started_at = 0, None, now
                bucket.save()
            self.buckets.append((bucket, limit, reset_on_success))

    def blocked(self):
        waits = [math.ceil((b.locked_until - timezone.now()).total_seconds()) for b, _, _ in self.buckets if b.locked_until]
        if waits:
            wait = max(1, max(waits))
            return Response(
                {"detail": f"Too many failed attempts. Try again in {wait} seconds.", "retry_after": wait},
                status=429, headers={"Retry-After": str(wait)},
            )
        return None

    def fail(self):
        for bucket, limit, reset_on_success in self.buckets:
            bucket.failures += 1
            if bucket.failures >= limit:
                bucket.locked_until = timezone.now() + timedelta(seconds=settings.AUTH_LOCK_SECONDS)
            bucket.save()
        return self.blocked()

    def success(self):
        # A successful account login must not reset the source IP's failures:
        # attackers could otherwise use an account they own to reset the limit.
        for bucket, limit, reset_on_success in self.buckets:
            if reset_on_success:
                bucket.failures, bucket.locked_until = 0, None
                bucket.window_started_at = timezone.now()
                bucket.save()


def secret_cipher():
    key = settings.MFA_ENCRYPTION_KEY or base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode()).digest())
    return Fernet(key)


def encrypt_secret(secret):
    return secret_cipher().encrypt(secret.encode()).decode()


def decrypt_secret(encrypted):
    return secret_cipher().decrypt(encrypted.encode()).decode()


def consume_code(device, value, allow_recovery=True):
    """Caller holds the user's row lock; consume a time step or recovery code once."""
    value = value.strip().replace(" ", "")
    if len(value) == 6 and value.isascii() and value.isdigit():
        totp = pyotp.TOTP(decrypt_secret(device.encrypted_secret))
        step = int(time.time()) // totp.interval
        for candidate in (step - 1, step, step + 1):
            if candidate > device.last_used_step and secrets.compare_digest(totp.at(candidate * totp.interval), value):
                device.last_used_step = candidate
                device.save(update_fields=["last_used_step"])
                return True
    if allow_recovery:
        for index, hashed in enumerate(device.recovery_hashes):
            if check_password(value, hashed):
                device.recovery_hashes.pop(index)
                device.save(update_fields=["recovery_hashes"])
                return True
    return False


def recovery_codes(device):
    codes = [secrets.token_hex(8) for _ in range(8)]
    device.recovery_hashes = [make_password(code) for code in codes]
    device.save(update_fields=["recovery_hashes"])
    return codes
