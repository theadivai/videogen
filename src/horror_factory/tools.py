from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class ToolCommand:
    stage: str
    provider: str
    command: str


def load_tool_commands(config_path: Path, project_dir: Path) -> list[ToolCommand]:
    with config_path.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file)

    commands: list[ToolCommand] = []
    commands.extend(_voice_commands(data["voice"], project_dir))
    commands.extend(_image_commands(data["image"], project_dir))
    commands.extend(_lipsync_commands(data["lipsync"], project_dir))
    commands.append(_render_command(data["render"], project_dir))
    return commands


def _voice_commands(config: dict, project_dir: Path) -> list[ToolCommand]:
    narration_dir = project_dir / "narration"
    commands = []
    for text_file in sorted(narration_dir.glob("scene_*.txt")):
        output_file = project_dir / f"{text_file.stem}.wav"
        commands.append(
            ToolCommand(
                stage="voice",
                provider=config["provider"],
                command=config["command"].format(
                    text_file=text_file,
                    output_file=output_file,
                    piper_model=config.get("piper_model", ""),
                    reference_audio=config.get("reference_audio", ""),
                ),
            )
        )
    return commands


def _image_commands(config: dict, project_dir: Path) -> list[ToolCommand]:
    prompt_file = project_dir / "image_prompts.md"
    return [
        ToolCommand(
            stage="image",
            provider=config["provider"],
            command=config["command"].format(
                prompt_file=prompt_file,
                output_file=project_dir / "images",
                project_dir=project_dir,
            ),
        )
    ]


def _lipsync_commands(config: dict, project_dir: Path) -> list[ToolCommand]:
    return [
        ToolCommand(
            stage="lipsync",
            provider=config["provider"],
            command=config["command"].format(
                avatar_image=project_dir / "avatar.png",
                voice_file=project_dir / "narration" / "scene_01.wav",
                output_file=project_dir / "lipsync" / "host_scene_01.mp4",
            ),
        )
    ]


def _render_command(config: dict, project_dir: Path) -> ToolCommand:
    return ToolCommand(
        stage="render",
        provider=config["provider"],
        command=config["command"].format(
            render_list=project_dir / "render_list.txt",
            music_file=project_dir / "music.wav",
            output_file=project_dir / "final.mp4",
        ),
    )
