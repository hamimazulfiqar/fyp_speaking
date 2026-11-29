from django.conf import settings
from rest_framework.permissions import BasePermission


class IsAdminRole(BasePermission):
    message = "Only administrators can do this."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and getattr(user, "is_authenticated", False)
            and getattr(user, "role", "") in settings.SPEAKING_ADMIN_ROLES
        )
