import logging

from django.conf import settings
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def api_exception_handler(exc, context):
    """Known API errors keep their normal JSON; anything unexpected becomes a safe JSON 500 instead of crashing."""
    response = exception_handler(exc, context)
    if response is not None:
        return response
    logger.exception("Unhandled error in %s", context["view"].__class__.__name__)
    detail = "Something went wrong. Please try again."
    if settings.DEBUG:
        detail = f"{type(exc).__name__}: {exc}"
    return Response({"detail": detail, "code": "server_error"}, status=500)

