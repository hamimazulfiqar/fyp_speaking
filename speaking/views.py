from django.db import connection
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Book, Part, Question, Test, Topic
from .serializers import BookSerializer, TestDetailSerializer


def full_test_queryset():
    return Test.objects.select_related("book").prefetch_related(
        Prefetch("parts", queryset=Part.objects.order_by("part_number")),
        Prefetch("parts__topics", queryset=Topic.objects.order_by("topic_order")),
        Prefetch("parts__topics__questions", queryset=Question.objects.order_by("question_order")),
        "parts__cue_card",
    )


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def health(request):
    return Response({"service": "speaking", "status": "ok"})


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def health_db(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception as exc:  # report only the error type, never the message
        return Response({"service": "speaking", "database": "error", "detail": type(exc).__name__}, status=503)
    return Response({"service": "speaking", "database": "ok"})


@api_view(["GET"])
def book_list(request):
    books = Book.objects.prefetch_related(
        Prefetch("tests", queryset=Test.objects.order_by("test_number"))
    ).order_by("id")
    return Response(BookSerializer(books, many=True).data)


@api_view(["GET"])
def test_detail(request, test_id):
    test = get_object_or_404(full_test_queryset(), pk=test_id)
    return Response(TestDetailSerializer(test).data)


@api_view(["GET"])
def random_test(request):
    test = full_test_queryset().order_by("?").first()
    if test is None:
        return Response({"error": "No speaking tests loaded."}, status=404)
    return Response(TestDetailSerializer(test).data)


@api_view(["GET"])
def me(request):
    return Response({"user_id": request.user.id, "role": request.user.role})

