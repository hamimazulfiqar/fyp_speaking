import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from speaking.transcription_service import (
    TranscriptionError,
    build_transcript,
    summarize_transcript,
    transcribe_audio,
)


class Command(BaseCommand):
    help = "Transcribe one audio file and print the result (does not touch the database)."

    def add_arguments(self, parser):
        parser.add_argument("path")
        parser.add_argument("--full", action="store_true", help="Print every word with its timing.")

    def handle(self, *args, **options):
        path = Path(options["path"])
        if not path.is_file():
            raise CommandError(f"File not found: {path}")
        try:
            words, duration = transcribe_audio(path)
        except TranscriptionError as exc:
            cause = f" ({exc.__cause__!r})" if exc.__cause__ is not None else ""
            raise CommandError(f"Transcription failed: {exc.code}{cause}")
        transcript = build_transcript(words, duration)
        result = transcript if options["full"] else summarize_transcript(transcript)
        self.stdout.write(json.dumps(result, indent=2, ensure_ascii=False))
