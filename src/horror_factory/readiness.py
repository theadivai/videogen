from __future__ import annotations

import json
import shutil
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .host import check_host_face
from .lipsync import check_lipsync_setup


REQUIRED_TOOLS = {
    "ffmpeg": "Final MP4 rendering",
    "python3": "Pipeline commands",
}

OPTIONAL_AI_TOOLS = {
    "ollama": "Local script generation with Qwen/Llama",
    "piper": "Local neural TTS voice generation",
}
OPTIONAL_CHECK_NAMES = {f"{command} optional" for command in OPTIONAL_AI_TOOLS}
OPTIONAL_CHECK_NAMES.add("comfyui optional")
OPTIONAL_CHECK_NAMES.add("host face optional")
OPTIONAL_CHECK_NAMES.add("avatar source optional")
OPTIONAL_CHECK_NAMES.add("liveportrait optional")
OPTIONAL_CHECK_NAMES.add("presenter optional")


@dataclass(frozen=True)
class CheckResult:
    name: str
    ok: bool
    detail: str


def check_project(project_dir: Path) -> list[CheckResult]:
    results: list[CheckResult] = []
    manifest_path = project_dir / "render_manifest.json"
    results.append(_file_check("render manifest", manifest_path))
    results.append(_file_check("script", project_dir / "script.md"))
    results.append(_file_check("captions", project_dir / "captions.srt"))
    results.append(_file_check("burn captions", project_dir / "captions_burn.srt"))
    results.append(_file_check("preview", project_dir / "preview.html"))

    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        scenes = manifest["scenes"]
        results.append(_count_check("narration chunks", project_dir / "narration", "scene_[0-9][0-9].txt", len(scenes)))
        results.append(_count_check("storyboard svg images", project_dir / "images", "scene_[0-9][0-9].svg", len(scenes)))
        results.append(_count_check("render png images", project_dir / "images", "scene_[0-9][0-9].png", len(scenes)))
        results.append(_count_check("voice wav files", project_dir, "scene_[0-9][0-9].wav", len(scenes)))
        results.append(_file_check("render list", project_dir / "render_list.txt"))
        results.append(_file_check("background music", project_dir / "music.wav"))
        results.append(_any_file_check("avatar portrait", [project_dir / "avatar.png", project_dir / "avatar.svg"]))
        results.append(_host_face_check(project_dir))
        results.append(_avatar_source_check(project_dir))
        results.append(_presenter_check(project_dir))
    else:
        results.append(CheckResult("scene assets", False, "render_manifest.json is missing"))

    for command, purpose in REQUIRED_TOOLS.items():
        results.append(_tool_check(command, purpose, required=True))
    for command, purpose in OPTIONAL_AI_TOOLS.items():
        results.append(_tool_check(command, purpose, required=False))
    results.append(_comfyui_check())
    results.append(_liveportrait_check())
    return results


def check_root(root_dir: Path) -> dict[Path, list[CheckResult]]:
    reports: dict[Path, list[CheckResult]] = {}
    for manifest_path in sorted(root_dir.glob("*/render_manifest.json")):
        reports[manifest_path.parent] = check_project(manifest_path.parent)
    return reports


def format_report(project_dir: Path, results: list[CheckResult]) -> str:
    lines = [f"# Readiness: {project_dir}", ""]
    for result in results:
        status = "OK" if result.ok else "MISSING"
        lines.append(f"- [{status}] {result.name}: {result.detail}")
    missing_required = [result for result in results if not result.ok and result.name in REQUIRED_TOOLS]
    missing_assets = [
        result
        for result in results
        if not result.ok and result.name not in REQUIRED_TOOLS and result.name not in OPTIONAL_CHECK_NAMES
    ]
    lines.append("")
    if missing_required or missing_assets:
        lines.append("Status: not final-render ready.")
    else:
        lines.append("Status: final-render ready.")
    return "\n".join(lines) + "\n"


def _file_check(name: str, path: Path) -> CheckResult:
    if path.exists():
        return CheckResult(name, True, str(path))
    return CheckResult(name, False, f"{path} not found")


def _any_file_check(name: str, paths: list[Path]) -> CheckResult:
    for path in paths:
        if path.exists():
            return CheckResult(name, True, str(path))
    return CheckResult(name, False, " or ".join(str(path) for path in paths) + " not found")


def _count_check(name: str, folder: Path, pattern: str, expected: int) -> CheckResult:
    actual = len(list(folder.glob(pattern))) if folder.exists() else 0
    return CheckResult(name, actual == expected, f"{actual}/{expected} matching {folder / pattern}")


def _tool_check(command: str, purpose: str, required: bool) -> CheckResult:
    path = shutil.which(command) or _local_tool(command)
    label = command if required else f"{command} optional"
    if path:
        return CheckResult(label, True, f"{purpose}: {path}")
    requirement = "required" if required else "optional"
    return CheckResult(label, False, f"{purpose}: {requirement} command not found")


def _local_tool(command: str) -> str | None:
    path = Path("bin") / command
    if path.exists():
        return str(path.resolve())
    return None


def _comfyui_check() -> CheckResult:
    url = "http://127.0.0.1:8188/system_stats"
    try:
        with urllib.request.urlopen(url, timeout=1.5) as response:
            if response.status == 200:
                return CheckResult("comfyui optional", True, "Local SDXL/Flux image generation: http://127.0.0.1:8188")
    except (OSError, urllib.error.URLError) as exc:
        return CheckResult("comfyui optional", False, f"Local SDXL/Flux image generation: optional API not reachable ({exc})")
    return CheckResult("comfyui optional", False, "Local SDXL/Flux image generation: optional API returned unexpected status")


def _host_face_check(project_dir: Path) -> CheckResult:
    ok, detail = check_host_face(project_dir)
    return CheckResult("host face optional", ok, f"LivePortrait avatar crop readiness: {detail}")


def _avatar_source_check(project_dir: Path) -> CheckResult:
    path = project_dir / "avatar_source.md"
    if path.exists():
        return CheckResult("avatar source optional", True, str(path))
    return CheckResult(
        "avatar source optional",
        False,
        "avatar_source.md not found; run host-import with a self-owned/licensed portrait before production lip-sync",
    )


def _liveportrait_check() -> CheckResult:
    lines = check_lipsync_setup()
    missing = [line for line in lines if "MISSING" in line]
    if missing:
        return CheckResult("liveportrait optional", False, "; ".join(line.lstrip("- ") for line in missing))
    return CheckResult("liveportrait optional", True, "LivePortrait executable, script, and driving file are configured")


def _presenter_check(project_dir: Path) -> CheckResult:
    required = [
        project_dir / "presenter_prompts.json",
        project_dir / "presenter_handoff.md",
        project_dir / "presenter_shotlist.csv",
    ]
    missing = [path.name for path in required if not path.exists()]
    if missing:
        return CheckResult("presenter optional", False, f"full-body presenter assets missing: {', '.join(missing)}")
    return CheckResult("presenter optional", True, "full-body presenter prompt handoff assets are present")
