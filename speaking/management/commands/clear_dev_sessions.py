import shutil
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from speaking.models import TestSession


class Command(BaseCommand):
    help = "Delete the test sessions (and their audio files) created by the development no-login mode (user_id 'dev-user' only)."

    def handle(self, *args, **options):
        sessions = TestSession.objects.filter(user_id="dev-user")
        for session_id in list(sessions.values_list("id", flat=True)):
            shutil.rmtree(Path(settings.AUDIO_ROOT) / str(session_id), ignore_errors=True)
        deleted, _ = sessions.delete()
        self.stdout.write(f"Deleted {deleted} rows for dev-user.")
