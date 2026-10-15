from django.http import HttpResponse


class DevCorsMiddleware:
    """DEVELOPMENT ONLY. Active only when SPEAKING_DEV_AUTH_BYPASS is on (see config/settings.py).
    Lets the local Vite app (port 5173) call this service directly."""

    ALLOWED_ORIGINS = {"http://localhost:5173", "http://127.0.0.1:5173"}

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.headers.get("Origin", "")
        if request.method == "OPTIONS" and origin in self.ALLOWED_ORIGINS:
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)
        if origin in self.ALLOWED_ORIGINS:
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            response["Access-Control-Allow-Headers"] = "content-type, x-csrftoken"
            response["Access-Control-Max-Age"] = "600"
            response["Vary"] = "Origin"
        return response
