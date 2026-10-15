import re
import threading

from django.conf import settings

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


def transcribe_audio(path):
    """Return (words, duration_seconds). Each word: word, start, end, probability."""
    model = get_model()
    try:
        segments, info = model.transcribe(
            str(path),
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
    except TranscriptionError:
        raise
    except Exception as exc:
        raise TranscriptionError("audio_unreadable") from exc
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
