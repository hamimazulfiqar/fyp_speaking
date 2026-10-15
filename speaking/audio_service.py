from pathlib import Path

from django.conf import settings

ALLOWED_TYPES = {
    "audio/webm": ".webm",
    "video/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/mpeg": ".mp3",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
}


class AudioRejected(ValueError):
    """The uploaded audio cannot be accepted."""


def extension_for(content_type):
    base = (content_type or "").split(";")[0].strip().lower()
    return ALLOWED_TYPES.get(base)


def validate_audio(upload):
    ext = extension_for(getattr(upload, "content_type", ""))
    if ext is None:
        raise AudioRejected("Unsupported audio format.")
    if upload.size <= 0:
        raise AudioRejected("The recording is empty.")
    if upload.size > settings.MAX_AUDIO_BYTES:
        raise AudioRejected("The recording is too large.")
    return ext


def save_audio(upload, session_id, step_index):
    ext = validate_audio(upload)
    relative = Path(str(int(session_id))) / f"step-{int(step_index)}{ext}"
    target = Path(settings.AUDIO_ROOT) / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "wb") as handle:
        for chunk in upload.chunks():
            handle.write(chunk)
    return relative.as_posix()


def delete_audio(relative_path):
    if not relative_path:
        return
    root = Path(settings.AUDIO_ROOT).resolve()
    target = (root / relative_path).resolve()
    if root not in target.parents:
        return
    try:
        target.unlink()
    except FileNotFoundError:
        pass


def absolute_audio_path(relative_path):
    root = Path(settings.AUDIO_ROOT).resolve()
    target = (root / relative_path).resolve()
    if root not in target.parents or not target.is_file():
        raise FileNotFoundError(relative_path)
    return target
