CRITERIA = ("fluency_coherence", "lexical_resource", "grammatical_range_accuracy", "pronunciation")


def _average(values):
    return round(sum(values) / len(values), 2) if values else None


def progress_summary(attempts):
    """attempts: completed attempts, oldest first. Each: session_id, finished_at, book, test_number, overall_band, bands (dict or None)."""
    scored = [a for a in attempts if a.get("overall_band") is not None]
    overall = [a["overall_band"] for a in scored]
    criteria_average = {}
    for key in CRITERIA:
        values = [a["bands"][key] for a in scored if a.get("bands") and key in a["bands"]]
        criteria_average[key] = _average(values)
    return {
        "attempts_completed": len(attempts),
        "attempts_scored": len(scored),
        "best_band": max(overall) if overall else None,
        "latest_band": overall[-1] if overall else None,
        "average_band": _average(overall),
        "criteria_average": criteria_average,
        "trend": [
            {
                "session_id": a["session_id"],
                "finished_at": a["finished_at"],
                "overall_band": a["overall_band"],
                "label": f"{a['book']} - Test {a['test_number']}",
            }
            for a in scored[-20:]
        ],
    }
