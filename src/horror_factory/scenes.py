from __future__ import annotations

import math
import re

from .models import NarratorProfile, Scene


def split_into_scenes(script: str, duration_minutes: int, narrator: NarratorProfile) -> list[Scene]:
    paragraphs = [part.strip() for part in script.split("\n\n") if part.strip()]
    scene_count = min(max(6, duration_minutes * 2), len(paragraphs))
    chunk_size = math.ceil(len(paragraphs) / scene_count)
    duration_seconds = max(12, round(duration_minutes * 60 / scene_count))
    scenes: list[Scene] = []

    for index in range(0, len(paragraphs), chunk_size):
        number = len(scenes) + 1
        narration = " ".join(paragraphs[index : index + chunk_size])
        title = _title_from_text(narration, number)
        prompt = build_image_prompt(title, narration, narrator)
        scenes.append(
            Scene(
                number=number,
                title=title,
                narration=narration,
                image_prompt=prompt,
                duration_seconds=duration_seconds,
                sfx=_sfx_for_scene(narration),
            )
        )
    return scenes


def build_image_prompt(title: str, narration: str, narrator: NarratorProfile) -> str:
    mood = "cinematic horror, moonlit Rajasthan, volumetric fog, dramatic shadows"
    if "haveli" in narration.lower():
        subject = "abandoned Rajasthani haveli corridor, cracked walls, old oil lamp"
    elif "payal" in narration.lower() or "chudi" in narration.lower():
        subject = "silver anklet and red bangles on dusty stone floor"
    elif "registan" in narration.lower() or "ret" in narration.lower():
        subject = "lonely desert road at night, storm wind, distant village lights"
    else:
        subject = narrator.character_prompt
    return f"{subject}, {mood}, scene title: {title}, vertical {narrator.aspect_ratio}, ultra realistic"


def _title_from_text(text: str, number: int) -> str:
    clean = re.sub(r"[^A-Za-z0-9\u0900-\u097F ]+", "", text)
    words = clean.split()[:5]
    return " ".join(words) if words else f"Scene {number}"


def _sfx_for_scene(text: str) -> list[str]:
    lowered = text.lower()
    sfx = ["low drone"]
    if "hawa" in lowered or "ret" in lowered:
        sfx.append("desert wind")
    if "darwaza" in lowered:
        sfx.append("wooden door creak")
    if "payal" in lowered:
        sfx.append("distant anklet chime")
    if "andher" in lowered:
        sfx.append("heartbeat riser")
    return sfx
