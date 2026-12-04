"""Authentication classes shared by every API view.

Django REST Framework only preserves the 401 status of ``NotAuthenticated``
when the active authenticator advertises a challenge; without one it rewrites
the response to 403. The subclass below supplies that challenge so the API
follows the contract in ``backend/docs/IMPLEMENTATION_PLAN.md`` section 5:
401 when no session is present, 403 when an authenticated user lacks
permission for the object.
"""

from rest_framework.authentication import SessionAuthentication as BaseSessionAuthentication


class SessionAuthentication(BaseSessionAuthentication):
    """Session authentication that reports missing credentials as 401.

    The challenge deliberately names a ``Session`` scheme rather than
    ``Basic``, because browsers open a native credential dialog for ``Basic``
    and this API expects the React client to redirect to its own sign-in page.
    CSRF failures are unaffected: they raise ``PermissionDenied`` and keep
    their 403, since the caller does hold a session.
    """

    def authenticate(self, request):
        result = super().authenticate(request)
        if result:
            user, _ = result
            from accounts.models import MFADevice

            if MFADevice.objects.filter(user=user, enabled=True).exists() and request.session.get("mfa_verified_version") != user.auth_version:
                request.session.flush()
                return None
        return result

    def authenticate_header(self, request):
        return 'Session realm="api"'
