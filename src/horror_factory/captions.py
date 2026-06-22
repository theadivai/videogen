from __future__ import annotations

import math
import re

from .models import Scene


def write_srt(scenes: list[Scene]) -> str:
    blocks: list[str] = []
    cursor = 0
    for scene in scenes:
        start = cursor
        end = cursor + scene.duration_seconds
        blocks.append(
            "\n".join(
                [
                    str(scene.number),
                    f"{_timestamp(start)} --> {_timestamp(end)}",
                    scene.narration,
                ]
            )
        )
        cursor = end
    return "\n\n".join(blocks) + "\n"


def write_burn_srt(scenes: list[Scene]) -> str:
    blocks: list[str] = []
    cursor = 0.0
    index = 1
    for scene in scenes:
        chunks = _caption_chunks(scene.narration)
        chunk_duration = scene.duration_seconds / max(1, len(chunks))
        scene_cursor = cursor
        for chunk in chunks:
            start = scene_cursor
            end = min(cursor + scene.duration_seconds, scene_cursor + chunk_duration)
            blocks.append("\n".join([str(index), f"{_timestamp(start)} --> {_timestamp(end)}", chunk]))
            index += 1
            scene_cursor = end
        cursor += float(scene.duration_seconds)
    return "\n\n".join(blocks) + "\n"


def _timestamp(seconds: float) -> str:
    total_ms = round(seconds * 1000)
    hours = total_ms // 3_600_000
    minutes = (total_ms % 3_600_000) // 60_000
    secs = (total_ms % 60_000) // 1000
    ms = total_ms % 1000
    return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"


def _caption_chunks(text: str, max_chars: int = 56) -> list[str]:
    sentences = [part.strip() for part in re.split(r"(?<=[.!?।])\s+", text) if part.strip()]
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if len(current) + len(sentence) + 1 <= max_chars:
            current = f"{current} {sentence}".strip()
        else:
            if current:
                chunks.append(current)
            if len(sentence) <= max_chars:
                current = sentence
            else:
                words = sentence.split()
                current = ""
                for word in words:
                    if len(current) + len(word) + 1 > max_chars:
                        chunks.append(current)
                        current = word
                    else:
                        current = f"{current} {word}".strip()
    if current:
        chunks.append(current)
    return chunks or [text[:max_chars]]
