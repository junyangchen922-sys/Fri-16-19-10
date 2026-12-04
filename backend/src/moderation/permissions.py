from rest_framework.permissions import BasePermission


def can_moderate(user):
    return bool(user.is_authenticated and user.is_active and user.has_perm("moderation.moderate_content"))


class IsContentModerator(BasePermission):
    message = "Content moderation permission is required."

    def has_permission(self, request, view):
        return can_moderate(request.user)
