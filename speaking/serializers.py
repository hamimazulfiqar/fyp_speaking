from django.conf import settings
from rest_framework import serializers

from .models import Book, CueCard, Part, Question, Test, Topic


class QuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        fields = ["id", "question_text", "question_order"]


class TopicSerializer(serializers.ModelSerializer):
    questions = QuestionSerializer(many=True, read_only=True)

    class Meta:
        model = Topic
        fields = ["id", "topic_name", "topic_order", "questions"]


class CueCardSerializer(serializers.ModelSerializer):
    class Meta:
        model = CueCard
        fields = ["id", "cue_card_topic", "prompt", "preparation_time", "speaking_time"]


class PartSerializer(serializers.ModelSerializer):
    topics = TopicSerializer(many=True, read_only=True)
    cue_card = serializers.SerializerMethodField()

    class Meta:
        model = Part
        fields = ["id", "part_number", "topics", "cue_card"]

    def get_cue_card(self, obj):
        card = getattr(obj, "cue_card", None)  # only Part 2 has one
        return CueCardSerializer(card).data if card else None


class TestDetailSerializer(serializers.ModelSerializer):
    book = serializers.CharField(source="book.book_name")
    parts = PartSerializer(many=True, read_only=True)

    class Meta:
        model = Test
        fields = ["id", "book", "test_number", "parts", "status", "source"]


class TestSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Test
        fields = ["id", "test_number"]


class BookSerializer(serializers.ModelSerializer):
    tests = TestSummarySerializer(many=True, read_only=True)

    class Meta:
        model = Book
        fields = ["id", "book_name", "tests"]


class AnswerSerializer(serializers.Serializer):
    step_index = serializers.IntegerField(min_value=0)
    text = serializers.CharField(required=False, allow_blank=True, max_length=5000)
    audio = serializers.FileField(required=False, allow_empty_file=True)

    def validate(self, attrs):
        has_audio = bool(attrs.get("audio"))
        has_text = bool((attrs.get("text") or "").strip())
        if not has_audio and not (has_text and settings.SPEAKING_ALLOW_TEXT_ANSWERS):
            raise serializers.ValidationError("Please record your answer.")
        return attrs


