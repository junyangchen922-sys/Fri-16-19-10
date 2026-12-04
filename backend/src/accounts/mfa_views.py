import pyotp
from django.conf import settings
from django.contrib.auth import login, update_session_auth_hash
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import MFADevice, User
from .security import AttemptGuard, consume_code, encrypt_secret, recovery_codes
from .views import PublicAuthView, me_payload


def text(data, key):
    value = data.get(key, "") if hasattr(data, "get") else ""
    return value if isinstance(value, str) and len(value) <= 1024 else ""


def invalid_code(guard):
    return guard.fail() or Response({"detail": "Invalid or already used code. Try a new authenticator code or an unused recovery code."}, status=400)


class MFALoginView(PublicAuthView):
    @transaction.atomic
    def post(self, request):
        pending = request.session.get("mfa_pending", {})
        user = User.objects.filter(pk=pending.get("user_id"), is_active=True).first()
        guard = AttemptGuard(request, user)
        blocked = guard.blocked()
        if blocked is not None:
            return blocked
        if user:
            user = User.objects.select_for_update().get(pk=user.pk)
        expired = timezone.now().timestamp() - pending.get("created_at", 0) >= settings.MFA_CHALLENGE_SECONDS
        if not user or expired or not constant_time_compare(pending.get("auth_hash", ""), user.get_session_auth_hash()):
            request.session.pop("mfa_pending", None)
            guard.fail()
            return Response({"detail": "Verification expired. Sign in with your password again."}, status=401)
        device = MFADevice.objects.filter(user=user, enabled=True).first()
        if not device or not consume_code(device, text(request.data, "code")):
            return invalid_code(guard)
        request.session.pop("mfa_pending", None)
        guard.success()
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        request.session["mfa_verified_version"] = user.auth_version
        return Response({"user": me_payload(user, request)})


class MFASettingsView(APIView):
    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "no-store"
        return response

    def get(self, request):
        device = MFADevice.objects.filter(user=request.user).first()
        return Response({"enabled": bool(device and device.enabled), "recovery_codes_remaining": len(device.recovery_hashes) if device and device.enabled else 0})

    @transaction.atomic
    def post(self, request):
        guard = AttemptGuard(request, request.user)
        blocked = guard.blocked()
        if blocked is not None:
            return blocked
        user = User.objects.select_for_update().get(pk=request.user.pk)
        if not user.check_password(text(request.data, "password")):
            return guard.fail() or Response({"detail": "Current password is incorrect."}, status=400)
        if MFADevice.objects.filter(user=user, enabled=True).exists():
            return Response({"detail": "Two-step verification is already enabled."}, status=409)
        secret = pyotp.random_base32()
        MFADevice.objects.update_or_create(user=user, defaults={"encrypted_secret": encrypt_secret(secret), "enabled": False, "last_used_step": -1, "recovery_hashes": []})
        # Tie confirmation to this browser, this secret and a recent password.
        request.session["mfa_setup"] = {"created_at": timezone.now().timestamp(), "auth_hash": user.get_session_auth_hash()}
        request.session["mfa_setup_secret"] = encrypt_secret(secret)
        return Response({"secret": secret, "provisioning_uri": pyotp.TOTP(secret).provisioning_uri(name=user.username, issuer_name="Second Story"), "expires_in": settings.MFA_CHALLENGE_SECONDS})


class MFAConfirmView(MFASettingsView):
    http_method_names = ["post", "options"]
    @transaction.atomic
    def post(self, request):
        guard = AttemptGuard(request, request.user)
        blocked = guard.blocked()
        if blocked is not None:
            return blocked
        user = User.objects.select_for_update().get(pk=request.user.pk)
        setup = request.session.get("mfa_setup", {})
        if (timezone.now().timestamp() - setup.get("created_at", 0) >= settings.MFA_CHALLENGE_SECONDS
                or not constant_time_compare(setup.get("auth_hash", ""), user.get_session_auth_hash())):
            return Response({"detail": "Setup expired. Enter your password to start again."}, status=400)
        device = MFADevice.objects.filter(user=user, enabled=False).first()
        from .security import decrypt_secret

        encrypted = request.session.get("mfa_setup_secret")
        if not device or not encrypted or not constant_time_compare(decrypt_secret(encrypted), decrypt_secret(device.encrypted_secret)):
            return Response({"detail": "Setup changed. Start again in this browser."}, status=400)
        if not consume_code(device, text(request.data, "code"), allow_recovery=False):
            return invalid_code(guard)
        device.enabled = True
        device.save(update_fields=["enabled"])
        codes = recovery_codes(device)
        user.auth_version += 1
        user.save(update_fields=["auth_version"])
        update_session_auth_hash(request, user)
        request.session["mfa_verified_version"] = user.auth_version
        request.session.pop("mfa_setup", None)
        request.session.pop("mfa_setup_secret", None)
        guard.success()
        return Response({"enabled": True, "recovery_codes": codes})


class MFADisableView(MFASettingsView):
    http_method_names = ["post", "options"]
    @transaction.atomic
    def post(self, request):
        guard = AttemptGuard(request, request.user)
        blocked = guard.blocked()
        if blocked is not None:
            return blocked
        user = User.objects.select_for_update().get(pk=request.user.pk)
        if not user.check_password(text(request.data, "password")):
            return guard.fail() or Response({"detail": "Current password is incorrect."}, status=400)
        device = MFADevice.objects.filter(user=user, enabled=True).first()
        if not device or not consume_code(device, text(request.data, "code")):
            return invalid_code(guard)
        device.delete()
        user.auth_version += 1
        user.save(update_fields=["auth_version"])
        update_session_auth_hash(request, user)
        request.session.pop("mfa_verified_version", None)
        guard.success()
        return Response({"enabled": False})
