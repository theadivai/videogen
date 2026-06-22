from __future__ import annotations

import csv
import re
from pathlib import Path

from .pilot import METRIC_COLUMNS


def read_metrics(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def write_metrics(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=METRIC_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in METRIC_COLUMNS})


def update_metric_row(path: Path, topic: str, updates: dict[str, str]) -> bool:
    rows = read_metrics(path)
    updated = False
    for row in rows:
        if row.get("topic") == topic:
            row.update({key: value for key, value in updates.items() if key in METRIC_COLUMNS})
            updated = True
            break
    if updated:
        write_metrics(path, rows)
    return updated


def metric_summary(rows: list[dict[str, str]]) -> dict[str, str | int | float]:
    published = [row for row in rows if row.get("publish_date")]
    scored = [_score(row) for row in rows]
    best = max(scored, key=lambda item: item[0], default=(0.0, ""))
    return {
        "total": len(rows),
        "published": len(published),
        "best_score": round(best[0], 2),
        "best_topic": best[1],
    }


def metric_insights(rows: list[dict[str, str]], top_n: int = 3) -> dict:
    scored_rows = sorted(
        [(_score(row)[0], row) for row in rows if _has_signal(row)],
        key=lambda item: item[0],
        reverse=True,
    )
    top_rows = scored_rows[:top_n]
    top_topics = {row.get("topic", "") for _, row in top_rows}
    weak_rows = sorted(
        [
            (_score(row)[0], row)
            for row in rows
            if row.get("publish_date") and _has_signal(row) and row.get("topic", "") not in top_topics
        ],
        key=lambda item: item[0],
    )[:top_n]
    themes = _theme_counts([row for _, row in top_rows])
    return {
        "top": [_insight_row(score, row) for score, row in top_rows],
        "weak": [_insight_row(score, row) for score, row in weak_rows],
        "themes": themes,
        "recommendations": _recommendations(top_rows, themes),
    }


def write_insights_report(metrics_path: Path, report_path: Path | None = None) -> Path:
    rows = read_metrics(metrics_path)
    insights = metric_insights(rows)
    report_path = report_path or metrics_path.with_name("pilot_insights.md")
    report_path.write_text(format_insights_report(insights), encoding="utf-8")
    return report_path


def format_insights_report(insights: dict) -> str:
    lines = ["# Pilot Insights", ""]
    if not insights["top"]:
        lines.extend(
            [
                "No published pilot metrics are available yet.",
                "",
                "Publish at least one pilot and fill in views, CTR, average view duration, and 30s retention.",
            ]
        )
        return "\n".join(lines) + "\n"

    lines.append("## Winning Pilots")
    for row in insights["top"]:
        lines.append(
            f"- {row['topic']}: score {row['score']}, CTR {row['ctr_percent']}%, "
            f"30s retention {row['retention_30s_percent']}%, AVD {row['average_view_duration_seconds']}s"
        )
        if row["winning_notes"]:
            lines.append(f"  Notes: {row['winning_notes']}")

    if insights["themes"]:
        lines.extend(["", "## Repeating Signals"])
        for theme, count in insights["themes"]:
            lines.append(f"- {theme}: {count}")

    lines.extend(["", "## Next Production Moves"])
    for recommendation in insights["recommendations"]:
        lines.append(f"- {recommendation}")

    if insights["weak"]:
        lines.extend(["", "## Watch List"])
        for row in insights["weak"]:
            lines.append(f"- {row['topic']}: score {row['score']} needs a stronger hook, thumbnail, or retention beat.")

    return "\n".join(lines) + "\n"


def _score(row: dict[str, str]) -> tuple[float, str]:
    ctr = _float(row.get("ctr_percent", ""))
    retention = _float(row.get("retention_30s_percent", ""))
    avd = _float(row.get("average_view_duration_seconds", ""))
    score = ctr * 2 + retention + avd / 10
    return score, row.get("topic", "")


def _has_signal(row: dict[str, str]) -> bool:
    return any(
        _float(row.get(key, ""))
        for key in ("views", "ctr_percent", "average_view_duration_seconds", "retention_30s_percent")
    )


def _insight_row(score: float, row: dict[str, str]) -> dict[str, str | float]:
    return {
        "topic": row.get("topic", ""),
        "title": row.get("title", ""),
        "score": round(score, 2),
        "views": row.get("views", ""),
        "ctr_percent": row.get("ctr_percent", ""),
        "average_view_duration_seconds": row.get("average_view_duration_seconds", ""),
        "retention_30s_percent": row.get("retention_30s_percent", ""),
        "winning_notes": row.get("winning_notes", ""),
    }


def _theme_counts(rows: list[dict[str, str]]) -> list[tuple[str, int]]:
    counts: dict[str, int] = {}
    stopwords = {
        "wali",
        "wala",
        "wale",
        "ka",
        "ki",
        "ke",
        "aur",
        "the",
        "and",
        "test",
        "title",
        "strong",
        "pilot",
        "candidate",
        "near",
        "shadows",
        "topic",
        "voice",
        "working",
    }
    for row in rows:
        text = " ".join(
            [
                row.get("topic", ""),
                row.get("title", ""),
                row.get("thumbnail_concept", ""),
                row.get("winning_notes", ""),
                row.get("comments_signal", ""),
            ]
        ).lower()
        for token in re.findall(r"[a-z0-9]+", text):
            if len(token) >= 4 and token not in stopwords:
                counts[token] = counts.get(token, 0) + 1
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:8]


def _recommendations(top_rows: list[tuple[float, dict[str, str]]], themes: list[tuple[str, int]]) -> list[str]:
    if not top_rows:
        return ["Fill in pilot performance data before choosing the next batch."]

    best = top_rows[0][1]
    recommendations = [
        f"Produce one variation of `{best.get('topic', '')}` with a different opening threat and thumbnail promise.",
        "Keep the first 30 seconds focused on one clear mystery, one visual object, and one immediate danger.",
        "Use the top pilot's title/thumbnail structure as the control for the next batch.",
    ]
    if themes:
        theme_text = ", ".join(theme for theme, _ in themes[:3])
        recommendations.append(f"Seed the next topic list with these repeated signals: {theme_text}.")
    return recommendations


def _float(value: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
