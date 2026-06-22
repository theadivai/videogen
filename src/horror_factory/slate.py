from __future__ import annotations

from pathlib import Path

from .metrics import metric_insights, read_metrics


THREATS = [
    "ka teesra saaya",
    "ki raat bhar ki pukaar",
    "ka band darwaza",
    "ki aakhri kasam",
    "ka laal nishaan",
]

PLACES = [
    "purani haveli",
    "veeran mandir",
    "sunsaan station",
    "shamshan ke paas ka ghar",
    "rajasthani kile ka andhera raasta",
]

FALLBACK_SIGNALS = ["dayan", "haveli", "dulhan", "phone call", "band kamra", "laal dupatta", "aakhri station"]


def generate_next_slate(metrics_path: Path, output_path: Path, count: int = 10) -> list[str]:
    rows = read_metrics(metrics_path)
    insights = metric_insights(rows)
    topics = next_topics(insights, count=count)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(topics) + "\n", encoding="utf-8")
    return topics


def next_topics(insights: dict, count: int = 10) -> list[str]:
    top_topics = [row["topic"] for row in insights.get("top", []) if row.get("topic")]
    themes = [theme for theme, _ in insights.get("themes", [])]
    seeds = top_topics + themes + FALLBACK_SIGNALS

    topics: list[str] = []
    for index in range(count * 3):
        seed = seeds[index % len(seeds)].strip()
        place = PLACES[index % len(PLACES)]
        threat = THREATS[index % len(THREATS)]
        if " " in seed and index < len(top_topics):
            topic = f"{seed} {threat}"
        elif seed in place:
            topic = f"{place} {threat}"
        else:
            topic = f"{place} ki {seed} {threat}"
        topic = _clean_topic(topic)
        if topic not in topics:
            topics.append(topic)
        if len(topics) >= count:
            break
    return topics


def _clean_topic(topic: str) -> str:
    return " ".join(topic.replace("ki ki", "ki").replace("ka ka", "ka").split())
