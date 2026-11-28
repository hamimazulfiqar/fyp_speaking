from datetime import timedelta

from django.db import connection, transaction
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .audio_service import AudioRejected, delete_audio, save_audio, validate_audio
from .catalog_service import catalog_item, catalog_queryset
from .models import Book, Part, Question, ResponseRecord, SessionScore, Test, TestSession, Topic
from .progress_service import CRITERIA, progress_summary
from .serializers import AnswerSerializer, BookSerializer, TestDetailSerializer
from .scoring_jobs import enqueue_scoring
from .session_service import answer_summary, build_steps, progress, score_payload, session_payload, session_summary
from .transcription_jobs import enqueue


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


def _user_id(request):
    return str(request.user.id)


def _own_sessions(request):
    return TestSession.objects.filter(user_id=_user_id(request))


@api_view(["GET", "POST"])
def sessions_collection(request):
    if request.method == "GET":
        sessions = _own_sessions(request).select_related("test__book", "score")
        wanted = request.query_params.get("status")
        if wanted in {choice.value for choice in TestSession.Status}:
            sessions = sessions.filter(status=wanted)
        try:
            limit = max(1, min(100, int(request.query_params.get("limit", 20))))
        except ValueError:
            limit = 20
        return Response([session_summary(s) for s in sessions[:limit]])

    test_id = request.data.get("test_id") if hasattr(request.data, "get") else None
    if test_id is not None:
        try:
            test_id = int(test_id)
        except (TypeError, ValueError):
            return Response({"detail": "test_id must be a number.", "code": "invalid_test_id"}, status=400)
        test = Test.objects.select_related("book").filter(pk=test_id).first()
    else:
        test = Test.objects.select_related("book").order_by("?").first()
    if test is None:
        return Response({"detail": "Speaking test not found.", "code": "test_not_found"}, status=404)

    steps = build_steps(test)
    if not steps:
        return Response({"detail": "This test has no content.", "code": "test_empty"}, status=404)

    with transaction.atomic():
        _own_sessions(request).filter(status=TestSession.Status.IN_PROGRESS).update(
            status=TestSession.Status.ABANDONED, finished_at=timezone.now()
        )
        session = TestSession.objects.create(user_id=_user_id(request), test=test, steps=steps)
    return Response(session_payload(session), status=201)


@api_view(["GET"])
def session_detail(request, session_id):
    session = get_object_or_404(_own_sessions(request).select_related("test__book"), pk=session_id)
    return Response(session_payload(session))


@api_view(["GET", "POST"])
def submit_answer(request, session_id):
    if request.method == "GET":
        return _answers_list(request, session_id)

    serializer = AnswerSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    audio = data.get("audio")
    if audio:
        try:
            validate_audio(audio)
        except AudioRejected as exc:
            return Response({"detail": str(exc), "code": "invalid_audio"}, status=400)

    saved_path = ""
    try:
        with transaction.atomic():
            session = get_object_or_404(_own_sessions(request).select_for_update(), pk=session_id)
            if session.status != TestSession.Status.IN_PROGRESS:
                return Response({"detail": "This session is not active.", "code": "session_not_active"}, status=409)
            if data["step_index"] != session.current_index or session.current_index >= len(session.steps):
                return Response(
                    {"detail": "That is not the current step.", "code": "wrong_step", "current_index": session.current_index},
                    status=409,
                )
            step = session.steps[session.current_index]
            record = ResponseRecord.objects.create(
                session=session,
                step_index=session.current_index,
                part_number=step["part"],
                prompt_text=step["text"],
                answer_text=data.get("text", ""),
            )
            if audio:
                saved_path = save_audio(audio, session.id, session.current_index)
                record.audio_path = saved_path
                record.transcription_status = ResponseRecord.TranscriptionStatus.PENDING
                record.save(update_fields=["audio_path", "transcription_status"])
                transaction.on_commit(lambda rid=record.id: enqueue(rid))
            session.current_index += 1
            session.save(update_fields=["current_index"])
    except Exception:
        delete_audio(saved_path)
        raise
    return Response({"saved": True, **progress(session)}, status=201)


@api_view(["POST"])
def finish_session(request, session_id):
    just_completed = False
    with transaction.atomic():
        session = get_object_or_404(_own_sessions(request).select_for_update(), pk=session_id)
        if session.status == TestSession.Status.ABANDONED:
            return Response({"detail": "This session was abandoned.", "code": "session_abandoned"}, status=409)
        if session.status == TestSession.Status.IN_PROGRESS:
            session.status = TestSession.Status.COMPLETED
            session.finished_at = timezone.now()
            session.save(update_fields=["status", "finished_at"])
            just_completed = True
    if just_completed:
        SessionScore.objects.get_or_create(session=session)
        enqueue_scoring(session.id)
    session = TestSession.objects.select_related("test__book").get(pk=session.pk)
    return Response(session_payload(session))


@api_view(["GET"])
def session_score(request, session_id):
    session = get_object_or_404(_own_sessions(request), pk=session_id)
    score = SessionScore.objects.filter(session=session).first()
    if (
        score
        and score.status in (SessionScore.Status.PENDING, SessionScore.Status.PROCESSING)
        and timezone.now() - score.updated_at > timedelta(minutes=8)
    ):
        SessionScore.objects.filter(pk=score.pk).update(status=SessionScore.Status.FAILED, error="stalled")
    return Response(score_payload(session))


@api_view(["POST"])
def retry_score(request, session_id):
    session = get_object_or_404(_own_sessions(request), pk=session_id)
    if session.status != TestSession.Status.COMPLETED:
        return Response({"detail": "Finish the test before scoring it.", "code": "session_not_completed"}, status=409)
    score, created = SessionScore.objects.get_or_create(session=session)
    stale = timezone.now() - score.updated_at > timedelta(minutes=10)
    busy = (not created) and score.status in (SessionScore.Status.PENDING, SessionScore.Status.PROCESSING) and not stale
    if score.status == SessionScore.Status.DONE or busy:
        return Response(score_payload(session))
    SessionScore.objects.filter(pk=score.pk).update(
        status=SessionScore.Status.PENDING, error="", updated_at=timezone.now()
    )
    enqueue_scoring(session.id, force=True)
    return Response(score_payload(session), status=202)


def _answers_list(request, session_id):
    session = get_object_or_404(_own_sessions(request), pk=session_id)
    return Response([answer_summary(r) for r in session.responses.all()])


@api_view(["GET"])
def answer_detail(request, session_id, step_index):
    session = get_object_or_404(_own_sessions(request), pk=session_id)
    record = get_object_or_404(session.responses.all(), step_index=step_index)
    data = answer_summary(record)
    data["transcript"] = record.transcript  # the full JSON, including every word
    return Response(data)


@api_view(["GET"])
def test_catalog(request):
    items = [catalog_item(test) for test in catalog_queryset()]
    return Response([item for item in items if item["ready"]])


@api_view(["GET"])
def my_progress(request):
    sessions = (
        _own_sessions(request)
        .filter(status=TestSession.Status.COMPLETED)
        .select_related("test__book", "score")
        .order_by("finished_at", "id")[:500]
    )
    attempts = []
    for s in sessions:
        score = getattr(s, "score", None)
        done = score is not None and score.status == "done" and isinstance(score.result, dict)
        bands = None
        if done:
            bands = {
                key: score.result[key]["band"]
                for key in CRITERIA
                if isinstance(score.result.get(key), dict) and "band" in score.result[key]
            }
        attempts.append(
            {
                "session_id": s.id,
                "finished_at": s.finished_at.isoformat() if s.finished_at else None,
                "book": s.test.book.book_name,
                "test_number": s.test.test_number,
                "overall_band": score.overall_band if done else None,
                "bands": bands,
            }
        )
    return Response(progress_summary(attempts))


