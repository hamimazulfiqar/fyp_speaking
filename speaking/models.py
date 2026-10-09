from django.db import models


class Book(models.Model):
    book_name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.book_name


class Test(models.Model):
    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name="tests")
    test_number = models.IntegerField()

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
