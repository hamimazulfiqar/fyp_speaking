import logging
import re
import threading

from django.conf import settings

logger = logging.getLogger(__name__)

FILLER_WORDS = {"um", "umm", "uh", "uhh", "er", "erm", "ah", "hmm", "mm", "mmm", "uhm"}
# Nudges Whisper to keep hesitation sounds instead of cleaning them out of the transcript.
FILLER_PROMPT = "Um, so, uh, I think, erm, it is, you know, hmm, well..."

_model = None
_model_lock = threading.Lock()


class TranscriptionError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def get_model():
    global _model
    with _model_lock:
        if _model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise TranscriptionError("whisper_not_installed") from exc
            try:
                _model = WhisperModel(
                    settings.WHISPER_MODEL,
                    device=settings.WHISPER_DEVICE,
                    compute_type=settings.WHISPER_COMPUTE_TYPE,
                )
            except Exception as exc:
                raise TranscriptionError("model_unavailable") from exc
        return _model


def clean_word(raw):
    return re.sub(r"[^\w']", "", (raw or "").lower())


def decode_audio_ffmpeg(path):
    """Decode any audio file to 16 kHz mono float32 with the ffmpeg program. Returns None if that is not possible."""
    import shutil
    import subprocess

    import numpy as np

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    command = [ffmpeg, "-nostdin", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"]
    try:
        result = subprocess.run(command, capture_output=True, timeout=120, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0 or not result.stdout:
        return None
    return np.frombuffer(result.stdout, dtype=np.float32).copy()


def _is_library_decode_error(exc):
    traceback = exc.__traceback__
    while traceback:
        if traceback.tb_frame.f_code.co_name == "decode_audio":
            return True
        traceback = traceback.tb_next
    return False


def transcribe_audio(path):
    """Return (words, duration_seconds). Each word: word, start, end, probability."""
    model = get_model()
    try:
        audio = decode_audio_ffmpeg(path)
    except Exception as exc:
        logger.exception("FFmpeg audio decoding failed for %s", path)
        raise TranscriptionError("audio_unreadable") from exc

    if audio is not None and len(audio) < 1600:
        return [], len(audio) / 16000

    source = audio if audio is not None else str(path)
    try:
        segments, info = model.transcribe(
            source,
            language="en",
            beam_size=5,
            word_timestamps=True,
            vad_filter=False,
            condition_on_previous_text=False,
            initial_prompt=FILLER_PROMPT,
        )
        words = []
        for segment in segments:
            for word in segment.words or []:
                words.append(
                    {
                        "word": word.word.strip(),
                        "start": round(float(word.start), 2),
                        "end": round(float(word.end), 2),
                        "probability": round(float(word.probability), 3),
                    }
                )
    except Exception as exc:
        logger.exception("Audio transcription failed for %s", path)
        code = "audio_unreadable" if audio is None and _is_library_decode_error(exc) else "transcription_error"
        raise TranscriptionError(code) from exc
    return words, float(info.duration)


def build_transcript(words, duration):
    threshold = settings.PAUSE_THRESHOLD_SECONDS
    pauses = []
    fillers = []
    for i, word in enumerate(words):
        cleaned = clean_word(word["word"])
        if cleaned in FILLER_WORDS:
            fillers.append({"word": cleaned, "at": word["start"]})
        if i > 0:
            gap = round(word["start"] - words[i - 1]["end"], 2)
            if gap >= threshold:
                pauses.append({"after_word": i - 1, "seconds": gap})
    word_count = len(words)
    speech_seconds = round(words[-1]["end"] - words[0]["start"], 2) if words else 0.0
    wpm = round(word_count / (speech_seconds / 60)) if speech_seconds > 0 else 0
    probabilities = [w["probability"] for w in words]
    return {
        "text": " ".join(w["word"] for w in words).strip(),
        "duration_seconds": round(duration, 2),
        "speech_seconds": speech_seconds,
        "word_count": word_count,
        "words": words,
        "pauses": pauses,
        "pause_count": len(pauses),
        "total_pause_seconds": round(sum(p["seconds"] for p in pauses), 2),
        "longest_pause_seconds": max((p["seconds"] for p in pauses), default=0.0),
        "fillers": fillers,
        "filler_count": len(fillers),
        "words_per_minute": wpm,
        "avg_word_confidence": round(sum(probabilities) / len(probabilities), 3) if probabilities else 0.0,
        "no_speech": word_count == 0,
    }


def summarize_transcript(transcript):
    """The transcript without the long per-word lists (used in list responses)."""
    if not transcript:
        return None
    return {k: v for k, v in transcript.items() if k not in ("words", "pauses", "fillers")}
