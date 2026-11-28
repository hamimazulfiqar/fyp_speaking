import shutil
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from speaking.models import TestSession


class Command(BaseCommand):
    help = "Delete development test sessions and their audio files for the selected user IDs."

    def add_arguments(self, parser):
        parser.add_argument("--user", dest="users", action="append", default=["dev-user"])

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("This command can only run when DEBUG is true.")
        users = options["users"]
        sessions = TestSession.objects.filter(user_id__in=users)
        for session_id in list(sessions.values_list("id", flat=True)):
            shutil.rmtree(Path(settings.AUDIO_ROOT) / str(session_id), ignore_errors=True)
        deleted, _ = sessions.delete()
        self.stdout.write(f"Deleted {deleted} rows for {', '.join(users)}.")
