import logging
import time
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.db import close_old_connections
from django.db.models import F
from django.utils import timezone

from .models import SessionScore, TestSession
from .scoring_service import ScoringError, generate_score

logger = logging.getLogger(__name__)
_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="speaking-score")
WAIT_FOR_TRANSCRIPTS_SECONDS = 180
STATUS = SessionScore.Status


def enqueue_scoring(session_id, force=False):
    _executor.submit(run_job, session_id, force)


def _finish(score_id, status, error="", result=None, model_name=""):
    SessionScore.objects.filter(pk=score_id).update(
        status=status,
        error=error,
        result=result,
        overall_band=(result or {}).get("overall_band"),
        model_name=model_name,
        updated_at=timezone.now(),
    )


def _collect_answers(session):
    deadline = time.monotonic() + WAIT_FOR_TRANSCRIPTS_SECONDS
    last_wait_log = 0
    while True:
        records = list(session.responses.order_by("step_index"))
        waiting = [r for r in records if r.audio_path and r.transcription_status in ("pending", "processing")]
        if not waiting or time.monotonic() >= deadline:
            break
        now = time.monotonic()
        if now - last_wait_log >= 10:
            logger.info("waiting for %s transcripts", len(waiting))
            last_wait_log = now
        time.sleep(2)
    answers = []
    for record in records:
        transcript = record.transcript if record.transcription_status == "done" else None
        answers.append(
            {
                "number": record.step_index + 1,
                "part": record.part_number,
                "prompt": record.prompt_text,
                "transcript": transcript,
                "answer_text": record.answer_text or "",
                "audio_path": record.audio_path,
            }
        )
    return answers


def _has_content(answers):
    for answer in answers:
        transcript = answer["transcript"]
        if transcript and not transcript.get("no_speech"):
            return True
        if answer["answer_text"].strip():
            return True
        if answer["audio_path"] and not transcript and settings.SCORE_PRONUNCIATION_WITH_AUDIO:
            return True  # Gemini can still listen when transcription failed
    return False


def _run(session_id, force):
    started_at = time.monotonic()
    logger.info("job started session=%s force=%s", session_id, force)
    session = TestSession.objects.filter(pk=session_id).first()
    if session is None:
        return
    score, _ = SessionScore.objects.get_or_create(session=session)
    if not force and score.status in (STATUS.DONE, STATUS.PROCESSING):
        return
    SessionScore.objects.filter(pk=score.pk).update(
        status=STATUS.PROCESSING, error="", attempts=F("attempts") + 1, updated_at=timezone.now()
    )
    if not settings.GEMINI_API_KEY:
        _finish(score.pk, STATUS.UNAVAILABLE, error="no_api_key")
        logger.error("scoring failed for session %s: no_api_key", session_id)
        return
    answers = _collect_answers(session)
    if not _has_content(answers):
        _finish(score.pk, STATUS.FAILED, error="no_content")
        logger.error("scoring failed for session %s: no_content", session_id)
        return
    try:
        use_audio = settings.SCORE_PRONUNCIATION_WITH_AUDIO
        logger.info(
            "calling model %s with %s answers, audio=%s",
            settings.GEMINI_MODEL,
            len(answers),
            use_audio,
        )
        result, _used = generate_score(answers, settings.SCORE_PRONUNCIATION_WITH_AUDIO)
    except ScoringError as exc:
        _finish(score.pk, STATUS.FAILED, error=exc.code)
        logger.error("scoring failed for session %s: %s", session_id, exc.code)
        return
    _finish(score.pk, STATUS.DONE, result=result, model_name=settings.GEMINI_MODEL)
    logger.info(
        "scored session %s in %.2f s, overall %s",
        session_id,
        time.monotonic() - started_at,
        result.get("overall_band"),
    )


def run_job(session_id, force=False):
    close_old_connections()
    try:
        _run(session_id, force)
    except Exception:
        logger.error("scoring failed for session %s: scoring_error", session_id)
        SessionScore.objects.filter(session_id=session_id).update(
            status=STATUS.FAILED, error="scoring_error", updated_at=timezone.now()
        )
    finally:
        close_old_connections()
