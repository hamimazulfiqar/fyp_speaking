from django.core.management.base import BaseCommand

from speaking.generation_jobs import create_generating_test, run_generation
from speaking.models import Test


class Command(BaseCommand):
    help = "Generate one new test now, in this terminal, as the user 'cli' (needs the database and the Gemini key)."

    def add_arguments(self, parser):
        parser.add_argument("--theme", default="")

    def handle(self, *args, **options):
        test = create_generating_test("cli")
        run_generation(test.id, options["theme"])
        test = Test.objects.get(pk=test.id)
        self.stdout.write(f"Test {test.id} ({test.book.book_name} - Test {test.test_number}): {test.status} {test.generation_error}".strip())
