from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
import shlex

import yaml

from .host import check_host_face


@dataclass(frozen=True)
class LipSyncCommand:
    scene: int
    command: str
    avatar_image: Path
    voice_file: Path
    driving_file: Path | None
    output_file: Path
    output_dir: Path


def build_lipsync_commands(
    project_dir: str | Path,
    config_path: str | Path = Path("config/tools.yaml"),
    driving_file_override: str | Path | None = None,
) -> list[LipSyncCommand]:
    project_path = Path(project_dir).resolve()
    config = _load_config(Path(config_path))
    template = config["command"]
    avatar_image = _find_avatar(project_path)
    driving_file = _driving_file(config, driving_file_override)
    narration_dir = project_path / "narration"
    output_dir = project_path / "lipsync"
    commands: list[LipSyncCommand] = []

    for text_file in sorted(narration_dir.glob("scene_*.txt")):
        scene = int(text_file.stem.split("_")[-1])
        root_voice_file = project_path / f"scene_{scene:02d}.wav"
        narration_voice_file = narration_dir / f"scene_{scene:02d}.wav"
        voice_file = root_voice_file if root_voice_file.exists() else narration_voice_file
        output_file = output_dir / f"host_scene_{scene:02d}.mp4"
        commands.append(
            LipSyncCommand(
                scene=scene,
                avatar_image=avatar_image,
                voice_file=voice_file,
                driving_file=driving_file,
                output_file=output_file,
                output_dir=output_dir,
                command=template.format(
                    project_dir=_quote(project_path),
                    avatar_image=_quote(avatar_image),
                    voice_file=_quote(voice_file),
                    driving_file=_quote(driving_file) if driving_file else "",
                    output_file=_quote(output_file),
                    output_dir=_quote(output_dir),
                    scene=f"{scene:02d}",
                ),
            )
        )
    return commands


def run_lipsync(
    project_dir: str | Path,
    config_path: str | Path = Path("config/tools.yaml"),
    dry_run: bool = True,
    limit: int | None = None,
    timeout_seconds: int | None = None,
    validate_face: bool = False,
    missing_only: bool = False,
    start_scene: int | None = None,
    driving_file: str | Path | None = None,
    provider: str = "liveportrait",
    ffmpeg_dir: str | Path = Path("bin"),
) -> list[Path]:
    project_path = Path(project_dir).resolve()
    commands = build_lipsync_commands(project_path, config_path, driving_file)
    commands = _select_commands(commands, limit=limit, missing_only=missing_only, start_scene=start_scene)
    if dry_run:
        return [_write_dry_run(project_path, commands, config_path, driving_file)]

    outputs: list[Path] = []
    for item in commands:
        _validate_command_inputs(item)
        if validate_face:
            ok, detail = check_host_face(item.avatar_image.parent, item.avatar_image.name)
            if not ok:
                raise RuntimeError(f"Host face validation failed for scene {item.scene:02d}: {detail}")
        item.output_file.parent.mkdir(parents=True, exist_ok=True)
        if provider == "still":
            _render_still_host_video(item, Path(ffmpeg_dir))
            outputs.append(item.output_file)
            continue
        if provider != "liveportrait":
            raise ValueError(f"Unsupported lip-sync provider: {provider}")
        try:
            subprocess.run(item.command, shell=True, check=True, cwd=Path.cwd(), timeout=timeout_seconds)
        except subprocess.TimeoutExpired as exc:
            write_lipsync_status(project_path, config_path, driving_file)
            raise TimeoutError(f"Lip-sync command timed out for scene {item.scene:02d} after {timeout_seconds}s") from exc
        _normalize_output(item)
        if not item.output_file.exists():
            raise RuntimeError(f"Lip-sync command completed without output: {item.output_file}")
        outputs.append(item.output_file)
    _write_dry_run(project_path, commands, config_path, driving_file)
    _write_generation_report(project_path, provider, outputs)
    write_lipsync_status(project_path, config_path, driving_file)
    return outputs


def run_lipsync_root(
    root_dir: str | Path,
    config_path: str | Path = Path("config/tools.yaml"),
    dry_run: bool = True,
    limit: int | None = None,
    timeout_seconds: int | None = None,
    validate_face: bool = False,
    missing_only: bool = False,
    start_scene: int | None = None,
    driving_file: str | Path | None = None,
    provider: str = "liveportrait",
    ffmpeg_dir: str | Path = Path("bin"),
) -> list[Path]:
    root = Path(root_dir)
    projects = [p for p in sorted(root.iterdir()) if (p / "render_manifest.json").exists()]
    if limit is not None:
        projects = projects[: max(0, limit)]
    outputs: list[Path] = []
    for project in projects:
        outputs.extend(
            run_lipsync(
                project,
                config_path=config_path,
                dry_run=dry_run,
                timeout_seconds=timeout_seconds,
                validate_face=validate_face,
                missing_only=missing_only,
                start_scene=start_scene,
                driving_file=driving_file,
                provider=provider,
                ffmpeg_dir=ffmpeg_dir,
            )
        )
    return outputs


def write_lipsync_status(
    project_dir: str | Path,
    config_path: str | Path = Path("config/tools.yaml"),
    driving_file: str | Path | None = None,
) -> Path:
    project_path = Path(project_dir).resolve()
    commands = build_lipsync_commands(project_path, config_path, driving_file)
    report = project_path / "lipsync_status.md"
    lines = ["# Lip-sync status", "", "Files:"]
    for item in commands:
        status = "OK" if item.output_file.exists() else "MISSING"
        lines.append(f"- [{status}] scene_{item.scene:02d}: {item.output_file.relative_to(project_path)}")
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def check_lipsync_setup(config_path: str | Path = Path("config/tools.yaml")) -> list[str]:
    config = _load_config(Path(config_path))
    command = config["command"]
    parts = shlex.split(command)
    executable = Path(parts[0]) if parts else None
    script = next((Path(part) for part in parts if part.endswith(".py")), None)
    driving_file = Path(config["driving_file"]) if config.get("driving_file") else None
    lines = ["# Lip-sync diagnostics", ""]
    lines.append(f"- provider: {config.get('provider', 'unknown')}")
    lines.append(f"- command: {command}")
    if executable is not None and executable.exists():
        lines.append(f"- executable: OK - {executable}")
    elif executable is not None:
        lines.append(f"- executable: MISSING - {executable}")
    if script is not None and not script.exists() and executable and executable.name == "liveportrait":
        liveportrait_script = Path("external/LivePortrait") / script
        if liveportrait_script.exists():
            lines.append(f"- script: OK - {liveportrait_script}")
        else:
            lines.append(f"- script: MISSING - {liveportrait_script}")
    elif script is None and executable is not None:
        lines.append("- script: OK - handled by executable/launcher")
    elif script is None:
        lines.append("- script: MISSING - no Python script path found in command")
    elif script.exists():
        lines.append(f"- script: OK - {script}")
    else:
        lines.append(f"- script: MISSING - {script}")
    if driving_file is not None and driving_file.exists():
        lines.append(f"- driving file: OK - {driving_file}")
    elif driving_file is not None:
        lines.append(f"- driving file: MISSING - {driving_file}")
    return lines


def _load_config(config_path: Path) -> dict:
    data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    config = data.get("lipsync", {})
    if "command" not in config:
        raise RuntimeError(f"Missing lipsync.command in {config_path}")
    return config


def _driving_file(config: dict, override: str | Path | None) -> Path | None:
    if override:
        return Path(override).resolve()
    return Path(config["driving_file"]).resolve() if config.get("driving_file") else None


def _find_avatar(project_path: Path) -> Path:
    for name in ["avatar.png", "avatar.jpg", "avatar.jpeg", "avatar.webp", "avatar.svg"]:
        candidate = project_path / name
        if candidate.exists():
            return candidate
    return project_path / "avatar.png"


def _write_dry_run(
    project_path: Path,
    commands: list[LipSyncCommand],
    config_path: str | Path = Path("config/tools.yaml"),
    driving_file: str | Path | None = None,
) -> Path:
    report = project_path / "lipsync_commands.md"
    lines = ["# Lip-sync commands", ""]
    for item in commands:
        lines.extend([f"## Scene {item.scene:02d}", "", "```bash", item.command, "```", ""])
    report.write_text("\n".join(lines), encoding="utf-8")
    write_lipsync_status(project_path, config_path, driving_file)
    return report


def _select_commands(
    commands: list[LipSyncCommand],
    limit: int | None,
    missing_only: bool,
    start_scene: int | None,
) -> list[LipSyncCommand]:
    selected: list[LipSyncCommand] = []
    for item in commands:
        if start_scene is not None and item.scene < start_scene:
            continue
        if missing_only and item.output_file.exists():
            continue
        selected.append(item)
        if limit is not None and len(selected) >= max(0, limit):
            break
    return selected


def _validate_command_inputs(item: LipSyncCommand) -> None:
    required = [item.avatar_image]
    if "{voice_file}" in item.command or str(item.voice_file) in item.command:
        required.append(item.voice_file)
    if item.driving_file is not None and str(item.driving_file) in item.command:
        required.append(item.driving_file)
    missing = [path for path in required if not path.exists()]
    if missing:
        names = ", ".join(str(path) for path in missing)
        raise FileNotFoundError(f"Missing lip-sync input for scene {item.scene:02d}: {names}")


def _normalize_output(item: LipSyncCommand) -> None:
    if item.output_file.exists():
        return
    if not item.output_dir.exists():
        return
    candidates = sorted(item.output_dir.glob("*.mp4"), key=lambda path: path.stat().st_mtime, reverse=True)
    if candidates:
        candidates[0].replace(item.output_file)


def _quote(path: Path) -> str:
    return shlex.quote(str(path))


def _render_still_host_video(item: LipSyncCommand, ffmpeg_dir: Path) -> None:
    ffmpeg = ffmpeg_dir / "ffmpeg"
    if not ffmpeg.exists():
        ffmpeg = Path("ffmpeg")
    command = [
        str(ffmpeg),
        "-y",
        "-loop",
        "1",
        "-i",
        str(item.avatar_image),
        "-i",
        str(item.voice_file),
        "-vf",
        "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,format=yuv420p",
        "-shortest",
        "-r",
        "24",
        "-c:v",
        "libx264",
        "-c:a",
        "aac",
        str(item.output_file),
    ]
    subprocess.run(command, check=True)


def _write_generation_report(project_path: Path, provider: str, outputs: list[Path]) -> Path:
    report = project_path / "lipsync_generation.md"
    existing = _read_generation_files(report) if provider == "still" else []
    generated = [path.relative_to(project_path) for path in outputs]
    discovered = [path.relative_to(project_path) for path in sorted((project_path / "lipsync").glob("host_scene_*.mp4"))]
    files = sorted({*existing, *generated, *discovered})
    lines = ["# Lip-sync generation", "", f"Provider: {provider}", "", "Files:"]
    lines.extend(f"- {path}" for path in files)
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def _read_generation_files(path: Path) -> list[Path]:
    if not path.exists():
        return []
    files: list[Path] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("- "):
            files.append(Path(line[2:].strip()))
    return files
