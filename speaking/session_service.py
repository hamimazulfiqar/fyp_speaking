from .transcription_service import summarize_transcript
from .models import SessionScore
from .scoring_service import DISCLAIMER

STEP_LIMITS = {
    1: {"max_seconds": 60},
    2: {"prep_seconds": 60, "max_seconds": 120},
    3: {"max_seconds": 60},
}


def build_steps(test):
    """Flatten a test into an ordered list of steps: Part 1 questions, Part 2 cue card, Part 3 questions."""
    steps = []
    parts = {p.part_number: p for p in test.parts.prefetch_related("topics__questions", "cue_card")}

    def add_questions(part):
        for topic in sorted(part.topics.all(), key=lambda t: t.topic_order):
            for q in sorted(topic.questions.all(), key=lambda q: q.question_order):
                steps.append({"part": part.part_number, "kind": "question", "topic": topic.topic_name, "text": q.question_text})

    if 1 in parts:
        add_questions(parts[1])
    if 2 in parts:
        card = getattr(parts[2], "cue_card", None)
        if card:
            steps.append({
                "part": 2, "kind": "cue_card", "topic": card.cue_card_topic, "text": card.cue_card_topic,
                "prompt": card.prompt, "preparation_time": card.preparation_time, "speaking_time": card.speaking_time,
            })
    if 3 in parts:
        add_questions(parts[3])
    for i, step in enumerate(steps):
        step["index"] = i
        step.update(STEP_LIMITS.get(step["part"], {"max_seconds": 60}))
    return steps


def current_step(session):
    if session.current_index < len(session.steps):
        return session.steps[session.current_index]
    return None


def progress(session):
    return {
        "done": session.current_index >= len(session.steps),
        "current_index": session.current_index,
        "step": current_step(session),
    }


def session_summary(session):
    test = session.test
    score = getattr(session, "score", None)
    return {
        "id": session.id,
        "status": session.status,
        "test": {"id": test.id, "book": test.book.book_name, "test_number": test.test_number},
        "total_steps": len(session.steps),
        "current_index": session.current_index,
        "started_at": session.started_at,
        "finished_at": session.finished_at,
        "score": {"status": score.status, "overall_band": score.overall_band} if score is not None else None,
    }


def session_payload(session):
    data = session_summary(session)
    prog = progress(session)
    data["done"] = prog["done"]
    data["step"] = prog["step"] if session.status == "in_progress" else None
    return data


def answer_summary(record):
    return {
        "step_index": record.step_index,
        "part": record.part_number,
        "prompt": record.prompt_text,
        "has_audio": bool(record.audio_path),
        "answer_text": record.answer_text,
        "status": record.transcription_status,
        "error": record.transcription_error,
        "transcript": summarize_transcript(record.transcript),
    }


def score_payload(session):
    score = SessionScore.objects.filter(session=session).first()
    if score is None:
        return {"status": "not_started", "error": "", "overall_band": None, "result": None, "model_name": "", "disclaimer": DISCLAIMER}
    return {
        "status": score.status,
        "error": score.error,
        "overall_band": score.overall_band,
        "result": score.result if score.status == "done" else None,
        "model_name": score.model_name,
        "disclaimer": DISCLAIMER,
    }

