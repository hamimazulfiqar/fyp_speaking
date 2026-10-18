from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from speaking.scoring_service import ScoringError, call_gemini, list_models


class Command(BaseCommand):
    help = "Check the Gemini setup. Never prints the API key. Use --list to see the models your key can call."

    def add_arguments(self, parser):
        parser.add_argument("--list", action="store_true")

    def handle(self, *args, **options):
        if not settings.GEMINI_API_KEY:
            raise CommandError("GEMINI_API_KEY is empty. Add it to speaking\\.env (never paste it anywhere else).")
        self.stdout.write(f"API key: set | model: {settings.GEMINI_MODEL}")
        if options["list"]:
            try:
                names = list_models()
            except ScoringError as exc:
                raise CommandError(f"Could not list models: {exc.code}")
            for name in names:
                if "flash" in name:
                    self.stdout.write(name)
            self.stdout.write(f"({len(names)} models can generate content; only flash models are shown)")
            return
        try:
            call_gemini([{"text": 'Reply with exactly this JSON: {"ok": true}'}], system=None)
        except ScoringError as exc:
            raise CommandError(f"Gemini call failed: {exc.code}")
        self.stdout.write(self.style.SUCCESS("Gemini answered. Scoring is ready."))
