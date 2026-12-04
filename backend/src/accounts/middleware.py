"""Keep Django admin's alternate password entry point under the same controls."""
from django.contrib.auth import logout
from django.db import transaction
from django.http import HttpResponseForbidden, JsonResponse
from django.urls import reverse

from .models import MFADevice
from .security import AttemptGuard, resolve_user


class AdminAuthSecurityMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    @staticmethod
    def mfa_required(request):
        return (request.user.is_authenticated
                and MFADevice.objects.filter(user=request.user, enabled=True).exists()
                and request.session.get("mfa_verified_version") != request.user.auth_version)

    @staticmethod
    def require_app_login(request):
        logout(request)
        return HttpResponseForbidden("Two-step verification required. Sign in through Second Story with your authenticator or recovery code, then reopen the admin page.")

    @staticmethod
    def blocked_response(response):
        return JsonResponse(response.data, status=response.status_code, headers={"Retry-After": response["Retry-After"]})

    def __call__(self, request):
        admin_root = reverse("admin:index")
        if not request.path.startswith(admin_root):
            return self.get_response(request)
        if self.mfa_required(request):
            return self.require_app_login(request)
        if request.path == reverse("admin:login") and request.method == "POST":
            with transaction.atomic():
                guard = AttemptGuard(request, resolve_user(request.POST.get("username", "").strip()))
                blocked = guard.blocked()
                if blocked is not None:
                    return self.blocked_response(blocked)
                response = self.get_response(request)
                if self.mfa_required(request):
                    return self.require_app_login(request)
                if request.user.is_authenticated and response.status_code == 302:
                    guard.success()
                elif response.status_code == 200:
                    blocked = guard.fail()
                    if blocked is not None:
                        return self.blocked_response(blocked)
                return response
        return self.get_response(request)
