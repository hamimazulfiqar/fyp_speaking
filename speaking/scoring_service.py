import base64
import json
import logging
import math
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings

from .audio_service import absolute_audio_path

logger = logging.getLogger(__name__)

API_ROOT = "https://generativelanguage.googleapis.com/v1beta"
CRITERIA = ("fluency_coherence", "lexical_resource", "grammatical_range_accuracy", "pronunciation")
FILLERS = {"um", "umm", "uh", "uhh", "er", "erm", "ah", "hmm", "mm", "mmm", "uhm"}
MAX_AUDIO_PAYLOAD_BYTES = 12 * 1024 * 1024
RETRY_DELAY_SECONDS = 6
DISCLAIMER = "AI practice estimate, not an official IELTS score."

SYSTEM_PROMPT = """You are an experienced IELTS Speaking examiner producing a PRACTICE estimate for a learner.
Score on four criteria using the public IELTS Speaking band descriptors, in half-band steps from 0 to 9:
1. fluency_coherence: speed, hesitation and self-correction, pausing, ability to develop answers, logical organisation, use of connectives.
2. lexical_resource: range and precision of vocabulary, idiomatic language, paraphrase.
3. grammatical_range_accuracy: variety of structures (including complex sentences) and accuracy.
4. pronunciation: intelligibility, word and sentence stress, rhythm, intonation, clarity of individual sounds.
Rules:
- Base every judgement ONLY on the evidence provided (transcripts, measurements and audio). Never invent quotes or events.
- Do NOT penalise a speaker's accent. Penalise only what makes speech hard to understand.
- Transcripts come from automatic speech recognition: they can contain recognition errors and may omit hesitation sounds. Do not blame the speaker for recognition errors; when audio is provided, trust the audio.
- Part 1 expects short answers, Part 2 a long turn of one to two minutes, Part 3 extended discussion. Very short, off-topic or empty answers must lower the scores.
- Be calibrated and slightly conservative. Use high bands only with clear evidence.
- Without audio, pronunciation can only be estimated from the confidence numbers: say so in the reason and stay near the middle bands.
- Write for the learner in plain English, specific and constructive. Each reason is at most 280 characters.
- Reply with JSON only."""


class ScoringError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def round_overall(bands):
    average = sum(bands) / len(bands)
    return math.floor(average * 2 + 0.5) / 2


def normalize_band(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or math.isnan(value):
        raise ScoringError("bad_reply")
    clamped = min(9.0, max(0.0, float(value)))
    return math.floor(clamped * 2 + 0.5) / 2


def extract_json(text):
    cleaned = (text or "").strip()
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, re.DOTALL | re.IGNORECASE)
    if fenced:
        cleaned = fenced.group(1)
    try:
        data = json.loads(cleaned)
    except ValueError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end <= start:
            raise ScoringError("bad_reply") from None
        try:
            data = json.loads(cleaned[start : end + 1])
        except ValueError:
            raise ScoringError("bad_reply") from None
    if not isinstance(data, dict):
        raise ScoringError("bad_reply")
    return data


def _text(value, limit):
    return value.strip()[:limit] if isinstance(value, str) else ""


def validate_result(data, answer_parts, audio_used):
    """Check the model's reply and return a clean result. answer_parts maps answer number -> part number."""
    result = {}
    for key in CRITERIA:
        section = data.get(key)
        if not isinstance(section, dict):
            raise ScoringError("bad_reply")
        result[key] = {"band": normalize_band(section.get("band")), "reason": _text(section.get("reason"), 400)}

    words = []
    raw_words = data["pronunciation"].get("words_to_practise")
    for item in (raw_words if isinstance(raw_words, list) else [])[:8]:
        if not isinstance(item, dict):
            continue
        word = _text(item.get("word"), 40)
        number = item.get("answer")
        if not word or isinstance(number, bool) or not isinstance(number, int) or number not in answer_parts:
            continue
        seconds = item.get("time_seconds")
        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or seconds < 0:
            seconds = None
        else:
            seconds = round(float(seconds), 1)
        words.append(
            {
                "answer": number,
                "part": answer_parts[number],
                "word": word,
                "time_seconds": seconds,
                "note": _text(item.get("note"), 200),
            }
        )
    result["pronunciation"]["words_to_practise"] = words
    result["pronunciation"]["basis"] = "audio" if audio_used else "confidence_only"
    for key in ("strengths", "improvements"):
        raw = data.get(key)
        entries = [_text(entry, 200) for entry in (raw if isinstance(raw, list) else [])[:3]]
        result[key] = [entry for entry in entries if entry]
    result["overall_band"] = round_overall([result[key]["band"] for key in CRITERIA])
    result["disclaimer"] = DISCLAIMER
    return result


def low_confidence_words(transcript, threshold, limit=5):
    picked = []
    for word in (transcript or {}).get("words", []):
        cleaned = re.sub(r"[^\w']", "", (word.get("word") or "").lower())
        probability = word.get("probability")
        if len(cleaned) < 3 or cleaned in FILLERS or not isinstance(probability, (int, float)):
            continue
        if probability < threshold:
            picked.append({"word": cleaned, "time_seconds": word.get("start"), "confidence": probability})
    picked.sort(key=lambda item: item["confidence"])
    return picked[:limit]


def audio_to_mp3(path):
    """Convert a recording to a small mono MP3 with ffmpeg. Returns bytes or None."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    command = [ffmpeg, "-nostdin", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "32k", "-f", "mp3", "-"]
    try:
        result = subprocess.run(command, capture_output=True, timeout=120, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0 or not result.stdout:
        return None
    return result.stdout


def build_parts(answers, use_audio):
    blobs = {}
    if use_audio:
        total = 0
        for answer in answers:
            if not answer["audio_path"]:
                continue
            try:
                data = audio_to_mp3(absolute_audio_path(answer["audio_path"]))
            except FileNotFoundError:
                data = None
            if data:
                blobs[answer["number"]] = data
                total += len(data)
        if total > MAX_AUDIO_PAYLOAD_BYTES:
            blobs = {}
    audio_used = bool(blobs)

    parts = []
    for answer in answers:
        transcript = answer["transcript"]
        lines = [f"=== Answer {answer['number']} | Part {answer['part']} ===", f"Question or task: {answer['prompt'][:400]}"]
        if transcript:
            if transcript.get("no_speech"):
                lines.append("Transcript: [no speech detected]")
            else:
                lines.append(f"Transcript (speech recognition): {str(transcript.get('text', ''))[:3000]}")
            lines.append(
                "Measurements: "
                f"{transcript.get('word_count', 0)} words | speaking time {transcript.get('speech_seconds', 0)} s | "
                f"{transcript.get('words_per_minute', 0)} words per minute | {transcript.get('filler_count', 0)} filler sounds | "
                f"{transcript.get('pause_count', 0)} pauses of {settings.PAUSE_THRESHOLD_SECONDS}+ s "
                f"(longest {transcript.get('longest_pause_seconds', 0)} s) | "
                f"average word confidence {transcript.get('avg_word_confidence', 0)}"
            )
            low = low_confidence_words(transcript, settings.LOW_CONFIDENCE_THRESHOLD)
            if low:
                listed = "; ".join(f"\"{w['word']}\" at {w['time_seconds']} s (confidence {w['confidence']})" for w in low)
                lines.append(f"Low-confidence words (seconds from the start of this answer's audio): {listed}")
        elif answer["answer_text"]:
            lines.append(f"Typed text (development test, no audio): {answer['answer_text'][:3000]}")
        else:
            lines.append("Transcript: [not available]")
        parts.append({"text": "\n".join(lines)})
        blob = blobs.get(answer["number"])
        if blob:
            parts.append({"text": f"Audio of Answer {answer['number']}:"})
            parts.append({"inlineData": {"mimeType": "audio/mp3", "data": base64.b64encode(blob).decode("ascii")}})
    return parts, audio_used


def instruction_text(audio_used):
    if audio_used:
        basis = (
            "The audio of each answer follows its transcript. Listen to it for pronunciation, stress, rhythm and "
            "intonation, and check the low-confidence words by ear. Set \"basis\" to \"audio\"."
        )
    else:
        basis = (
            "No audio is attached. Pronunciation can only be estimated from the confidence numbers; say so in the "
            "reason, stay near the middle bands, and set \"basis\" to \"confidence_only\"."
        )
    shape = {
        "fluency_coherence": {"band": 6.0, "reason": "..."},
        "lexical_resource": {"band": 6.0, "reason": "..."},
        "grammatical_range_accuracy": {"band": 6.0, "reason": "..."},
        "pronunciation": {
            "band": 6.0,
            "reason": "...",
            "basis": "audio",
            "words_to_practise": [{"answer": 1, "word": "...", "time_seconds": 3.2, "note": "..."}],
        },
        "strengths": ["..."],
        "improvements": ["..."],
    }
    return (
        f"{basis}\n\nReturn ONLY a JSON object with exactly this shape (bands are numbers from 0 to 9 in steps of 0.5; "
        f"\"answer\" is the answer number used above; at most 8 words_to_practise, at most 3 strengths and 3 improvements):\n"
        f"{json.dumps(shape)}"
    )


def map_http_error(status):
    if status in (401, 403):
        return "auth_error"
    if status == 404:
        return "model_not_found"
    if status == 429:
        return "quota_exceeded"
    if status in (500, 502, 503, 504):
        return "service_unavailable"
    if status in (400, 413):
        return "bad_request"
    return "scoring_error"


def _headers():
    return {"Content-Type": "application/json", "x-goog-api-key": settings.GEMINI_API_KEY}


def _post_json(url, headers, body, timeout):
    request = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _get_json(url, headers, timeout):
    request = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _guard(call):
    """Run a network call and turn every failure into a ScoringError without leaking URLs or keys."""
    try:
        return call()
    except urllib.error.HTTPError as exc:
        logger.warning("Gemini request failed with HTTP %s", exc.code)
        raise ScoringError(map_http_error(exc.code)) from None
    except TimeoutError:
        raise ScoringError("timeout") from None
    except urllib.error.URLError as exc:
        raise ScoringError("timeout" if isinstance(exc.reason, TimeoutError) else "network_error") from None
    except (ValueError, OSError):
        raise ScoringError("scoring_error") from None


def call_gemini(parts, system=SYSTEM_PROMPT, temperature=0.2, timeout=None):
    model = urllib.parse.quote(settings.GEMINI_MODEL, safe="")
    url = f"{API_ROOT}/models/{model}:generateContent"
    body = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"temperature": temperature, "maxOutputTokens": 8192, "responseMimeType": "application/json"},
    }
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    request_timeout = settings.GEMINI_TIMEOUT_SECONDS if timeout is None else timeout
    payload = _guard(lambda: _post_json(url, _headers(), body, request_timeout))
    try:
        text = "".join(part.get("text", "") for part in payload["candidates"][0]["content"]["parts"])
    except (KeyError, IndexError, TypeError, AttributeError):
        raise ScoringError("bad_reply") from None
    if not text.strip():
        raise ScoringError("bad_reply")
    return text


def list_models():
    payload = _guard(lambda: _get_json(f"{API_ROOT}/models?pageSize=200", _headers(), 30))
    names = []
    for model in payload.get("models", []):
        if "generateContent" in (model.get("supportedGenerationMethods") or []):
            names.append(str(model.get("name", "")).replace("models/", "", 1))
    return sorted(names)


def _score_once(answers, use_audio):
    parts, audio_used = build_parts(answers, use_audio)
    parts.append({"text": instruction_text(audio_used)})
    answer_parts = {answer["number"]: answer["part"] for answer in answers}
    for attempt in range(2):
        try:
            data = extract_json(call_gemini(parts))
            return validate_result(data, answer_parts, audio_used), audio_used
        except ScoringError as exc:
            retryable = exc.code in ("bad_reply", "service_unavailable", "timeout", "network_error")
            if attempt == 0 and retryable:
                time.sleep(RETRY_DELAY_SECONDS)
                continue
            raise
    raise ScoringError("scoring_error")


def generate_score(answers, use_audio):
    """answers: list of dicts (number, part, prompt, transcript, answer_text, audio_path). Returns (result, audio_used)."""
    try:
        return _score_once(answers, use_audio)
    except ScoringError as exc:
        if use_audio and exc.code == "bad_request":
            return _score_once(answers, False)  # the audio may have been rejected: try again without it
        raise
