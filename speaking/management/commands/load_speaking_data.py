import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from speaking.models import Book, CueCard, Part, Question, Test, Topic

DEFAULT_FILE = Path(__file__).resolve().parents[3] / "data" / "speaking_ielts.json"


def save_topic(part, order, name, questions):
    topic, _ = Topic.objects.update_or_create(
        part=part, topic_order=order, defaults={"topic_name": name}
    )
    topic.questions.all().delete()
    Question.objects.bulk_create(
        [Question(topic=topic, question_text=text, question_order=i) for i, text in enumerate(questions, start=1)]
    )


class Command(BaseCommand):
    help = "Load the Cambridge IELTS Speaking question bank from JSON (safe to re-run)."

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(DEFAULT_FILE))

    @transaction.atomic
    def handle(self, *args, **options):
        path = Path(options["file"])
        if not path.exists():
            raise CommandError(f"File not found: {path}")
        data = json.loads(path.read_text(encoding="utf-8"))

        for b in data["books"]:
            book, _ = Book.objects.get_or_create(book_name=b["book"])
            for t in b["tests"]:
                test, _ = Test.objects.get_or_create(book=book, test_number=t["test_number"])

                part1, _ = Part.objects.get_or_create(test=test, part_number=1)
                save_topic(part1, 1, t["part_1"]["topic"], t["part_1"]["questions"])

                part2, _ = Part.objects.get_or_create(test=test, part_number=2)
                c = t["part_2_cue_card"]
                CueCard.objects.update_or_create(
                    part=part2,
                    defaults={
                        "cue_card_topic": c["topic"],
                        "prompt": c["prompt"],
                        "preparation_time": c["preparation_time"],
                        "speaking_time": c["speaking_time"],
                    },
                )

                part3, _ = Part.objects.get_or_create(test=test, part_number=3)
                for order, tp in enumerate(t["part_3"]["topics"], start=1):
                    save_topic(part3, order, tp["topic"], tp["questions"])

        self.stdout.write(self.style.SUCCESS("Loaded."))
        self.stdout.write(
            f"books={Book.objects.count()} tests={Test.objects.count()} parts={Part.objects.count()} "
            f"cue_cards={CueCard.objects.count()} topics={Topic.objects.count()} questions={Question.objects.count()}"
        )

