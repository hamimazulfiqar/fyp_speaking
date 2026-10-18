from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from speaking.models import SessionScore, TestSession
from speaking.scoring_jobs import run_job


class Command(BaseCommand):
    help = "Score one finished session now, in this terminal (needs the database and the Gemini key)."

    def add_arguments(self, parser):
        parser.add_argument("session_id", type=int)
        parser.add_argument("--no-audio", action="store_true", help="Do not send the recordings to Gemini.")

    def handle(self, *args, **options):
        session = TestSession.objects.filter(pk=options["session_id"]).first()
        if session is None:
            raise CommandError("Session not found.")
        if options["no_audio"]:
            settings.SCORE_PRONUNCIATION_WITH_AUDIO = False
        SessionScore.objects.get_or_create(session=session)
        run_job(session.id, force=True)
        score = SessionScore.objects.get(session=session)
        self.stdout.write(f"Status: {score.status} {score.error}".strip())
        if score.status == "done":
            result = score.result
            self.stdout.write(f"Overall band: {result['overall_band']}")
            for key in ("fluency_coherence", "lexical_resource", "grammatical_range_accuracy", "pronunciation"):
                self.stdout.write(f"  {key}: {result[key]['band']}  {result[key]['reason']}")
