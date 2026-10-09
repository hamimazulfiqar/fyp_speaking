from django.db import connection
from rest_framework.decorators import api_view
from rest_framework.response import Response


@api_view(["GET"])
def health(request):
    return Response({"service": "speaking", "status": "ok"})


@api_view(["GET"])
def health_db(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception as exc:  # report only the error type, never the message (it may contain connection details)
        return Response({"service": "speaking", "database": "error", "detail": type(exc).__name__}, status=503)
    return Response({"service": "speaking", "database": "ok"})
