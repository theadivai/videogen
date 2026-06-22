from __future__ import annotations

import csv
from pathlib import Path

from .models import StoryBrief
from .pipeline import run_pipeline


METRIC_COLUMNS = [
    "topic",
    "project_dir",
    "title",
    "thumbnail_concept",
    "publish_date",
    "views",
    "ctr_percent",
    "average_view_duration_seconds",
    "retention_30s_percent",
    "retention_50_percent_timestamp",
    "comments_signal",
    "winning_notes",
]


def read_topics(path: Path) -> list[str]:
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def create_pilot_batch(
    topics_path: Path,
    config_path: Path,
    output_root: Path,
    language: str,
    duration_minutes: int,
    narrator_style: str,
    limit: int | None = None,
) -> list[Path]:
    project_dirs: list[Path] = []
    topics = read_topics(topics_path)
    if limit is not None:
        topics = topics[:limit]
    for topic in topics:
        brief = StoryBrief(
            topic=topic,
            language=language,
            duration_minutes=duration_minutes,
            narrator_style=narrator_style,
        )
        plan = run_pipeline(brief, config_path, output_root)
        project_dirs.append(plan.output_dir)
    write_metrics_template(output_root / "pilot_metrics.csv", topics, project_dirs)
    return project_dirs


def write_metrics_template(path: Path, topics: Path | list[str], project_dirs: list[Path]) -> None:
    topic_list = read_topics(topics) if isinstance(topics, Path) else topics
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=METRIC_COLUMNS)
        writer.writeheader()
        for topic, project_dir in zip(topic_list, project_dirs):
            writer.writerow(
                {
                    "topic": topic,
                    "project_dir": str(project_dir),
                    "title": "",
                    "thumbnail_concept": "",
                    "publish_date": "",
                    "views": "",
                    "ctr_percent": "",
                    "average_view_duration_seconds": "",
                    "retention_30s_percent": "",
                    "retention_50_percent_timestamp": "",
                    "comments_signal": "",
                    "winning_notes": "",
                }
            )
