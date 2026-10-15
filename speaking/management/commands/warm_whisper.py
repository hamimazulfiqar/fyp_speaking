from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from speaking.transcription_service import TranscriptionError, get_model


class Command(BaseCommand):
    help = "Download/load the Whisper model once so the first real transcription is fast."

    def handle(self, *args, **options):
        try:
            get_model()
        except TranscriptionError as exc:
            raise CommandError(f"Could not load the model: {exc.code}")
        self.stdout.write(self.style.SUCCESS(f"Whisper model '{settings.WHISPER_MODEL}' is ready."))
