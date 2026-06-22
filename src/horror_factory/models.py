from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class StoryBrief:
    topic: str
    language: str
    duration_minutes: int
    narrator_style: str


@dataclass(frozen=True)
class NarratorProfile:
    name: str
    style: str
    language: str
    character_prompt: str
    negative_prompt: str
    aspect_ratio: str
    fps: int
    caption_style: str


@dataclass(frozen=True)
class Scene:
    number: int
    title: str
    narration: str
    image_prompt: str
    duration_seconds: int
    sfx: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ProductionPlan:
    brief: StoryBrief
    narrator: NarratorProfile
    script: str
    scenes: list[Scene]
    output_dir: Path
