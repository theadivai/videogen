from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .assets import generate_storyboard
from .export import export_render_package
from .placeholders import generate_placeholders


@dataclass(frozen=True)
class RenderResult:
    project_dir: Path
    ok: bool
    detail: str


def render_project(
    project_dir: Path,
    ffmpeg_dir: Path | None = None,
    dry_run: bool = False,
    captions: bool = False,
    host: bool = False,
) -> RenderResult:
    project_dir = project_dir.resolve()
    if ffmpeg_dir is not None:
        ffmpeg_dir = ffmpeg_dir.resolve()
    if not (project_dir / "render_manifest.json").exists():
        return RenderResult(project_dir, False, "render_manifest.json not found")
    generate_placeholders(project_dir)
    generate_storyboard(project_dir)
    export_render_package(project_dir)
    if host:
        script_name = "render_host.sh"
        output_name = "final_host.mp4"
    else:
        script_name = "render_captioned.sh" if captions else "render_final.sh"
        output_name = "final_captioned.mp4" if captions else "final.mp4"
    script = project_dir / script_name
    if dry_run:
        return RenderResult(project_dir, True, f"would run {script}")

    env = os.environ.copy()
    if ffmpeg_dir is not None:
        env["PATH"] = f"{ffmpeg_dir}:{env.get('PATH', '')}"
    completed = subprocess.run(
        [f"./{script_name}"],
        cwd=project_dir,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    log_path = project_dir / "render.log"
    log_path.write_text(completed.stdout, encoding="utf-8")
    if completed.returncode != 0:
        return RenderResult(project_dir, False, f"render failed, see {log_path}")
    final_path = project_dir / output_name
    if not final_path.exists():
        return RenderResult(project_dir, False, "render completed but final.mp4 was not created")
    return RenderResult(project_dir, True, str(final_path))


def render_root(
    root_dir: Path,
    ffmpeg_dir: Path | None = None,
    dry_run: bool = False,
    limit: int | None = None,
    captions: bool = False,
    host: bool = False,
) -> list[RenderResult]:
    project_dirs = [path.parent for path in sorted(root_dir.glob("*/render_manifest.json"))]
    if limit is not None:
        project_dirs = project_dirs[:limit]
    return [
        render_project(project_dir, ffmpeg_dir=ffmpeg_dir, dry_run=dry_run, captions=captions, host=host)
        for project_dir in project_dirs
    ]
