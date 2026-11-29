import logging
import random
import time
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.db import close_old_connections, transaction
from django.db.models import Max

from .generation_service import GenerationError, build_index, generate_content, strip_hint
from .models import Book, CueCard, Part, Question, Test, Topic

logger = logging.getLogger(__name__)
_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="speaking-generate")
STALE_MINUTES = 10


def enqueue_generation(test_id, theme=""):
    _executor.submit(run_generation, test_id, theme)


def create_generating_test(created_by):
    """Reserve the next test number in the generated book and return the new Test (status generating)."""
    with transaction.atomic():
        book, _ = Book.objects.get_or_create(book_name=settings.SPEAKING_GENERATED_BOOK)
        Book.objects.select_for_update().get(pk=book.pk)
        last = Test.objects.filter(book=book).aggregate(top=Max("test_number"))["top"] or 0
        return Test.objects.create(
            book=book,
            test_number=last + 1,
            status=Test.Status.GENERATING,
            source=Test.Source.GENERATED,
            created_by=str(created_by),
        )


def test_as_example(test):
    parts = {part.part_number: part for part in test.parts.all()}
    if not all(number in parts for number in (1, 2, 3)):
        return None
    card = getattr(parts[2], "cue_card", None)
    if card is None:
        return None

    def topic_list(part):
        result = []
        for topic in sorted(part.topics.all(), key=lambda t: t.topic_order):
            questions = [strip_hint(q.question_text) for q in sorted(topic.questions.all(), key=lambda q: q.question_order)]
            result.append({"topic": topic.topic_name, "questions": questions})
        return result

    part1 = topic_list(parts[1])
    if not part1:
        return None
    return {
        "part_1": part1[0],
        "part_2_cue_card": {
            "topic": card.cue_card_topic,
            "prompt": card.prompt,
            "preparation_time": card.preparation_time,
            "speaking_time": card.speaking_time,
        },
        "part_3": {"topics": topic_list(parts[3])},
    }


def load_examples(count):
    ids = list(
        Test.objects.filter(source=Test.Source.CAMBRIDGE, status=Test.Status.PUBLISHED).values_list("id", flat=True)
    )
    picked = random.sample(ids, min(count, len(ids)))
    examples = []
    queryset = Test.objects.filter(id__in=picked).prefetch_related("parts__topics__questions", "parts__cue_card")
    for test in queryset:
        example = test_as_example(test)
        if example:
            examples.append(example)
    return picked, examples


def load_reference():
    questions = [strip_hint(q) for q in Question.objects.values_list("question_text", flat=True)]
    cards = list(CueCard.objects.values_list("cue_card_topic", flat=True))
    topics = list(set(Topic.objects.values_list("topic_name", flat=True)))
    avoid = cards + random.sample(topics, min(90, len(topics)))
    return questions, cards, avoid


def save_content(test, content):
    part1 = Part.objects.create(test=test, part_number=1)
    topic = Topic.objects.create(part=part1, topic_name=content["part_1"]["topic"], topic_order=1)
    Question.objects.bulk_create(
        [Question(topic=topic, question_text=text, question_order=i) for i, text in enumerate(content["part_1"]["questions"], 1)]
    )
    part2 = Part.objects.create(test=test, part_number=2)
    card = content["part_2_cue_card"]
    CueCard.objects.create(
        part=part2,
        cue_card_topic=card["topic"],
        prompt=card["prompt"],
        preparation_time=card["preparation_time"],
        speaking_time=card["speaking_time"],
    )
    part3 = Part.objects.create(test=test, part_number=3)
    for order, item in enumerate(content["part_3"]["topics"], 1):
        topic = Topic.objects.create(part=part3, topic_name=item["topic"], topic_order=order)
        Question.objects.bulk_create(
            [Question(topic=topic, question_text=text, question_order=i) for i, text in enumerate(item["questions"], 1)]
        )


def _fail(test_id, code):
    Test.objects.filter(pk=test_id).update(status=Test.Status.FAILED, generation_error=code)


def _run(test_id, theme):
    started = time.monotonic()
    if not Test.objects.filter(pk=test_id, status=Test.Status.GENERATING).exists():
        return
    if not settings.GEMINI_API_KEY:
        _fail(test_id, "no_api_key")
        return
    picked, examples = load_examples(settings.GENERATION_EXAMPLE_COUNT)
    if not examples:
        _fail(test_id, "no_examples")
        return
    questions, cards, avoid = load_reference()
    logger.info("generating test %s with %s examples, theme given: %s", test_id, len(examples), bool(theme))
    try:
        content, attempts = generate_content(examples, avoid, theme, build_index(questions), build_index(cards))
    except GenerationError as exc:
        logger.warning("generation failed for test %s: %s", test_id, exc.code)
        _fail(test_id, exc.code)
        return
    with transaction.atomic():
        locked = Test.objects.select_for_update().get(pk=test_id)
        if locked.status != Test.Status.GENERATING:
            return
        save_content(locked, content)
        # Until admin review is available, publish generated tests so their requester can attempt them.
        locked.status = Test.Status.PUBLISHED
        locked.generation_model = settings.GEMINI_MODEL
        locked.generation_error = ""
        locked.generation_meta = {"examples": picked, "attempts": attempts, "theme": theme}
        locked.save(update_fields=["status", "generation_model", "generation_error", "generation_meta"])
    logger.info("generated test %s in %.0f s (%s attempt(s))", test_id, time.monotonic() - started, attempts)


def run_generation(test_id, theme=""):
    close_old_connections()
    try:
        _run(test_id, theme)
    except Exception:
        logger.error("generation crashed for test %s", test_id)
        Test.objects.filter(pk=test_id, status=Test.Status.GENERATING).update(
            status=Test.Status.FAILED, generation_error="generation_error"
        )
    finally:
        close_old_connections()
