from django.db.models import Count, IntegerField, OuterRef, Subquery, Value
from django.db.models.functions import Coalesce

from .models import CueCard, Question, Test


def catalog_queryset():
    card_topic = CueCard.objects.filter(part__test=OuterRef("pk")).values("cue_card_topic")[:1]
    question_total = (
        Question.objects.filter(topic__part__test=OuterRef("pk"))
        .order_by()
        .values("topic__part__test")
        .annotate(total=Count("pk"))
        .values("total")
    )
    return (
        Test.objects.select_related("book")
        .annotate(
            cue_card_topic=Subquery(card_topic),
            question_count=Coalesce(Subquery(question_total, output_field=IntegerField()), Value(0)),
        )
        .order_by("book_id", "test_number")
    )


def catalog_item(test):
    questions = test.question_count or 0
    has_card = bool(test.cue_card_topic)
    return {
        "id": test.id,
        "book_id": test.book_id,
        "book": test.book.book_name,
        "test_number": test.test_number,
        "cue_card_topic": test.cue_card_topic or "",
        "question_count": questions,
        "step_count": questions + (1 if has_card else 0),
        "ready": questions > 0 and has_card,
        "status": test.status,
        "source": test.source,
        "created_at": test.created_at.isoformat() if test.created_at else None,
        "generation_error": test.generation_error,
    }
