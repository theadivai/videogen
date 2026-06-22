from __future__ import annotations

import re
from pathlib import Path

import yaml

from .captions import write_burn_srt, write_srt
from .host import generate_host_assets
from .models import NarratorProfile, ProductionPlan, StoryBrief
from .renderer import write_ffmpeg_notes, write_render_manifest
from .scenes import split_into_scenes
from .script import draft_script


def run_pipeline(brief: StoryBrief, config_path: Path, output_root: Path) -> ProductionPlan:
    narrator = load_narrator(config_path)
    script = draft_script(brief, narrator)
    scenes = split_into_scenes(script, brief.duration_minutes, narrator)
    output_dir = output_root / slugify(brief.topic)
    output_dir.mkdir(parents=True, exist_ok=True)

    plan = ProductionPlan(
        brief=brief,
        narrator=narrator,
        script=script,
        scenes=scenes,
        output_dir=output_dir,
    )
    write_outputs(plan)
    return plan


def load_narrator(config_path: Path) -> NarratorProfile:
    with config_path.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file)
    return NarratorProfile(
        name=data["name"],
        style=data["style"],
        language=data["language"],
        character_prompt=data["visual"]["character_prompt"],
        negative_prompt=data["visual"]["negative_prompt"],
        aspect_ratio=data["video"]["aspect_ratio"],
        fps=int(data["video"]["fps"]),
        caption_style=data["video"]["caption_style"],
    )


def write_outputs(plan: ProductionPlan) -> None:
    _clear_generated_scene_files(plan.output_dir)
    (plan.output_dir / "script.md").write_text(plan.script + "\n", encoding="utf-8")
    (plan.output_dir / "captions.srt").write_text(write_srt(plan.scenes), encoding="utf-8")
    (plan.output_dir / "captions_burn.srt").write_text(write_burn_srt(plan.scenes), encoding="utf-8")
    (plan.output_dir / "render_manifest.json").write_text(write_render_manifest(plan), encoding="utf-8")
    (plan.output_dir / "ffmpeg.md").write_text(write_ffmpeg_notes(plan.output_dir), encoding="utf-8")
    prompt_lines = []
    narration_dir = plan.output_dir / "narration"
    narration_dir.mkdir(exist_ok=True)
    for scene in plan.scenes:
        prompt_lines.append(f"## Scene {scene.number}: {scene.title}\n{scene.image_prompt}\n")
        (narration_dir / f"scene_{scene.number:02}.txt").write_text(scene.narration + "\n", encoding="utf-8")
    (plan.output_dir / "image_prompts.md").write_text("\n".join(prompt_lines), encoding="utf-8")
    generate_host_assets(plan.output_dir)


def _clear_generated_scene_files(output_dir: Path) -> None:
    narration_dir = output_dir / "narration"
    if narration_dir.exists():
        for path in narration_dir.glob("scene_*.txt"):
            path.unlink()
    for pattern in ("scene_*.wav", "scene_*.png", "host_scene_*.mp4"):
        for path in output_dir.glob(pattern):
            path.unlink()


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.lower()).strip("-")
    return slug or "horror-story"
