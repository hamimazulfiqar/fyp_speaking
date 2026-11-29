import hmac

from django.conf import settings
from rest_framework import exceptions
from rest_framework.authentication import BaseAuthentication


class GatewayUser:
    """The user as described by fyp_root. Trusted only because the internal token matched."""

    is_authenticated = True
    is_anonymous = False

    def __init__(self, user_id, role):
        self.id = user_id
        self.pk = user_id
        self.role = role

    def __str__(self):
        return f"user:{self.id}"


class ServiceNotConfigured(exceptions.APIException):
    status_code = 503
    default_detail = "Speaking service is not configured."
    default_code = "service_not_configured"


class GatewayAuthentication(BaseAuthentication):
    """Accept only requests forwarded by fyp_root with the shared internal token."""

    def authenticate(self, request):
        if settings.SPEAKING_DEV_AUTH_BYPASS:
            return GatewayUser("dev-user", getattr(settings, "SPEAKING_DEV_ROLE", "student")), None

        expected = settings.INTERNAL_SERVICE_TOKEN
        if not expected:
            raise ServiceNotConfigured()  # fail closed: never accept requests when no token is set

        supplied = request.headers.get("X-Internal-Token", "")
        if not hmac.compare_digest(supplied.encode(), expected.encode()):
            raise exceptions.AuthenticationFailed("Invalid or missing internal token.")

        user_id = request.headers.get("X-User-Id", "").strip()
        if not user_id or len(user_id) > 64:
            raise exceptions.AuthenticationFailed("Missing user identity.")

        role = request.headers.get("X-User-Role", "").strip()[:32]
        return GatewayUser(user_id, role), None

    def authenticate_header(self, request):
        return "Internal"  # makes DRF answer 401 instead of 403

