from __future__ import annotations

import json
import shutil
import urllib.error
import urllib.request
from pathlib import Path

from .assets import generate_storyboard


def generate_project_images(
    project_dir: Path,
    provider: str = "storyboard",
    comfyui_url: str = "http://127.0.0.1:8188",
    workflow: Path | None = None,
    fallback: bool = True,
) -> list[Path]:
    if provider == "storyboard":
        generate_storyboard(project_dir)
        return _scene_pngs(project_dir)
    if provider == "comfyui":
        try:
            return _generate_with_comfyui(project_dir, comfyui_url=comfyui_url, workflow=workflow)
        except RuntimeError:
            if not fallback:
                raise
            generate_storyboard(project_dir)
            _write_image_notes(project_dir, "ComfyUI unavailable; generated storyboard fallback images.")
            return _scene_pngs(project_dir)
    raise ValueError(f"Unsupported image provider: {provider}")


def generate_root_images(
    root_dir: Path,
    provider: str = "storyboard",
    comfyui_url: str = "http://127.0.0.1:8188",
    workflow: Path | None = None,
    fallback: bool = True,
    limit: int | None = None,
) -> list[Path]:
    project_dirs = [path.parent for path in sorted(root_dir.glob("*/render_manifest.json"))]
    if limit is not None:
        project_dirs = project_dirs[:limit]
    written: list[Path] = []
    for project_dir in project_dirs:
        written.extend(
            generate_project_images(
                project_dir,
                provider=provider,
                comfyui_url=comfyui_url,
                workflow=workflow,
                fallback=fallback,
            )
        )
    return written


def check_comfyui(comfyui_url: str = "http://127.0.0.1:8188", timeout: float = 2.0) -> tuple[bool, str]:
    try:
        with urllib.request.urlopen(f"{comfyui_url.rstrip('/')}/system_stats", timeout=timeout) as response:
            if response.status == 200:
                return True, comfyui_url
    except (OSError, urllib.error.URLError) as exc:
        return False, str(exc)
    return False, f"unexpected response from {comfyui_url}"


def _generate_with_comfyui(project_dir: Path, comfyui_url: str, workflow: Path | None) -> list[Path]:
    ok, detail = check_comfyui(comfyui_url)
    if not ok:
        raise RuntimeError(f"ComfyUI is not reachable at {comfyui_url}: {detail}")
    if workflow is None or not workflow.exists():
        raise RuntimeError("ComfyUI workflow JSON is required. Pass --workflow path/to/workflow.json.")

    manifest = json.loads((project_dir / "render_manifest.json").read_text(encoding="utf-8"))
    prompts_dir = project_dir / "comfyui_prompts"
    prompts_dir.mkdir(exist_ok=True)
    for scene in manifest["scenes"]:
        prompt_path = prompts_dir / f"scene_{scene['number']:02}.txt"
        prompt_path.write_text(scene["prompt"], encoding="utf-8")
    _write_image_notes(project_dir, f"ComfyUI is reachable at {comfyui_url}. Workflow handoff files written to {prompts_dir}.")
    return sorted(prompts_dir.glob("scene_[0-9][0-9].txt"))


def _scene_pngs(project_dir: Path) -> list[Path]:
    return sorted((project_dir / "images").glob("scene_[0-9][0-9].png"))


def _write_image_notes(project_dir: Path, detail: str) -> Path:
    path = project_dir / "image_generation.md"
    path.write_text(
        f"""# Image Generation

{detail}

Storyboard PNGs are usable for local pipeline testing. Replace them with SDXL/Flux
or ComfyUI outputs before final production publishing.
""",
        encoding="utf-8",
    )
    return path
