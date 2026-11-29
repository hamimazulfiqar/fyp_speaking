from django.db import models
from django.utils import timezone


class Book(models.Model):
    book_name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.book_name


class Test(models.Model):
    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name="tests")
    test_number = models.IntegerField()

    class Status(models.TextChoices):
        GENERATING = "generating", "Generating"
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        FAILED = "failed", "Failed"

    class Source(models.TextChoices):
        CAMBRIDGE = "cambridge", "Cambridge book"
        GENERATED = "generated", "AI-generated"

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PUBLISHED, db_index=True)
    source = models.CharField(max_length=20, choices=Source.choices, default=Source.CAMBRIDGE)
    created_by = models.CharField(max_length=64, blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now)
    generation_model = models.CharField(max_length=100, blank=True, default="")
    generation_error = models.CharField(max_length=60, blank=True, default="")
    generation_meta = models.JSONField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["book", "test_number"], name="uq_speaking_test_book_number"),
        ]

    def __str__(self):
        return f"{self.book} - Test {self.test_number}"


class Part(models.Model):
    test = models.ForeignKey(Test, on_delete=models.CASCADE, related_name="parts")
    part_number = models.IntegerField()  # 1, 2 or 3

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["test", "part_number"], name="uq_speaking_part_test_number"),
            models.CheckConstraint(condition=models.Q(part_number__in=[1, 2, 3]), name="ck_speaking_part_number"),
        ]

    def __str__(self):
        return f"{self.test} - Part {self.part_number}"


class CueCard(models.Model):
    part = models.OneToOneField(Part, on_delete=models.CASCADE, related_name="cue_card")
    cue_card_topic = models.TextField()
    prompt = models.TextField()
    preparation_time = models.CharField(max_length=50)
    speaking_time = models.CharField(max_length=50)

    def __str__(self):
        return self.cue_card_topic[:60]


class Topic(models.Model):
    part = models.ForeignKey(Part, on_delete=models.CASCADE, related_name="topics")
    topic_name = models.TextField()
    topic_order = models.IntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["part", "topic_order"], name="uq_speaking_topic_part_order"),
        ]

    def __str__(self):
        return self.topic_name


class Question(models.Model):
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="questions")
    question_text = models.TextField()
    question_order = models.IntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["topic", "question_order"], name="uq_speaking_question_topic_order"),
        ]

    def __str__(self):
        return self.question_text[:60]


class TestSession(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"
        ABANDONED = "abandoned", "Abandoned"

    user_id = models.CharField(max_length=64, db_index=True)
    test = models.ForeignKey(Test, on_delete=models.PROTECT, related_name="sessions")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.IN_PROGRESS)
    steps = models.JSONField(default=list)
    current_index = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]
        indexes = [models.Index(fields=["user_id", "status"], name="ix_speaking_sess_user_status")]

    def __str__(self):
        return f"Session {self.pk} ({self.status})"


class ResponseRecord(models.Model):
    session = models.ForeignKey(TestSession, on_delete=models.CASCADE, related_name="responses")
    step_index = models.PositiveIntegerField()
    part_number = models.PositiveSmallIntegerField()
    prompt_text = models.TextField()
    answer_text = models.TextField(blank=True, default="")
    audio_path = models.CharField(max_length=500, blank=True, default="")  # filled in Phase 4
    created_at = models.DateTimeField(auto_now_add=True)

    class TranscriptionStatus(models.TextChoices):
        NONE = "none", "No audio"
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        DONE = "done", "Done"
        FAILED = "failed", "Failed"

    transcript = models.JSONField(null=True, blank=True)
    transcription_status = models.CharField(
        max_length=20, choices=TranscriptionStatus.choices, default=TranscriptionStatus.NONE
    )
    transcription_error = models.CharField(max_length=60, blank=True, default="")
    transcribed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["step_index"]
        constraints = [
            models.UniqueConstraint(fields=["session", "step_index"], name="uq_speaking_response_session_step"),
        ]


class SessionScore(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        DONE = "done", "Done"
        FAILED = "failed", "Failed"
        UNAVAILABLE = "unavailable", "Unavailable"

    session = models.OneToOneField(TestSession, on_delete=models.CASCADE, related_name="score")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    error = models.CharField(max_length=60, blank=True, default="")
    result = models.JSONField(null=True, blank=True)
    overall_band = models.FloatField(null=True, blank=True)
    model_name = models.CharField(max_length=100, blank=True, default="")
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

