import logging
from concurrent.futures import ThreadPoolExecutor

from django.db import close_old_connections
from django.utils import timezone

from .audio_service import absolute_audio_path
from .models import ResponseRecord
from .transcription_service import TranscriptionError, build_transcript, transcribe_audio

logger = logging.getLogger(__name__)
_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="speaking-transcribe")


def enqueue(record_id):
    _executor.submit(run_job, record_id)


def _fail(record_id, code):
    ResponseRecord.objects.filter(pk=record_id).update(
        transcription_status=ResponseRecord.TranscriptionStatus.FAILED, transcription_error=code
    )


def run_job(record_id):
    close_old_connections()
    try:
        record = ResponseRecord.objects.filter(pk=record_id).first()
        if record is None or not record.audio_path:
            return
        ResponseRecord.objects.filter(pk=record_id).update(
            transcription_status=ResponseRecord.TranscriptionStatus.PROCESSING, transcription_error=""
        )
        try:
            path = absolute_audio_path(record.audio_path)
            words, duration = transcribe_audio(path)
            transcript = build_transcript(words, duration)
        except FileNotFoundError:
            _fail(record_id, "audio_missing")
            return
        except TranscriptionError as exc:
            logger.warning("Transcription failed for record %s: %s", record_id, exc.code, exc_info=exc.__cause__ or exc)
            _fail(record_id, exc.code)
            return
        except Exception:
            logger.exception("Transcription failed for record %s", record_id)
            _fail(record_id, "transcription_error")
            return
        ResponseRecord.objects.filter(pk=record_id).update(
            transcript=transcript,
            transcription_status=ResponseRecord.TranscriptionStatus.DONE,
            transcription_error="",
            transcribed_at=timezone.now(),
        )
    finally:
        close_old_connections()
