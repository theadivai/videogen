from __future__ import annotations

import json
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .package import package_project


def create_publish_bundle(project_dir: Path, prefer_captioned: bool = True) -> Path:
    package_project(project_dir)
    manifest = json.loads((project_dir / "render_manifest.json").read_text(encoding="utf-8"))
    bundle_dir = project_dir / "publish_bundle"
    temp_bundle_dir = project_dir / f".publish_bundle_{uuid4().hex}"
    temp_bundle_dir.mkdir()

    video_path = _select_video(project_dir, prefer_captioned)
    copied = [
        _copy(video_path, temp_bundle_dir / video_path.name),
        _copy(project_dir / "thumbnail.png", temp_bundle_dir / "thumbnail.png"),
        _copy(project_dir / "upload_metadata.md", temp_bundle_dir / "upload_metadata.md"),
        _copy(project_dir / "quality_checklist.md", temp_bundle_dir / "quality_checklist.md"),
    ]
    for optional_name in ("captions.srt", "captions_burn.srt", "readiness.md"):
        optional_path = project_dir / optional_name
        if optional_path.exists():
            copied.append(_copy(optional_path, temp_bundle_dir / optional_name))

    publish_manifest = {
        "topic": manifest["topic"],
        "language": manifest["language"],
        "duration_minutes": manifest["duration_minutes"],
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_package": str(project_dir),
        "video": video_path.name,
        "thumbnail": "thumbnail.png",
        "metadata": "upload_metadata.md",
        "quality_checklist": "quality_checklist.md",
        "files": [path.name for path in copied],
    }
    (temp_bundle_dir / "publish_manifest.json").write_text(json.dumps(publish_manifest, indent=2), encoding="utf-8")

    zip_path = project_dir / "publish_bundle.zip"
    temp_zip_path = project_dir / f".publish_bundle_{uuid4().hex}.zip"
    with zipfile.ZipFile(temp_zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(temp_bundle_dir.iterdir()):
            archive.write(path, arcname=f"publish_bundle/{path.name}")
    temp_zip_path.replace(zip_path)
    if bundle_dir.exists():
        shutil.rmtree(bundle_dir)
    temp_bundle_dir.rename(bundle_dir)
    return zip_path


def create_publish_bundles(root_dir: Path, prefer_captioned: bool = True) -> list[Path]:
    bundles = []
    for manifest_path in sorted(root_dir.glob("*/render_manifest.json")):
        project_dir = manifest_path.parent
        if any((project_dir / name).exists() for name in ("final_host.mp4", "final.mp4", "final_captioned.mp4")):
            bundles.append(create_publish_bundle(project_dir, prefer_captioned=prefer_captioned))
    return bundles


def _select_video(project_dir: Path, prefer_captioned: bool) -> Path:
    candidates = (
        ["final_host.mp4", "final_captioned.mp4", "final.mp4"]
        if prefer_captioned
        else ["final.mp4", "final_host.mp4", "final_captioned.mp4"]
    )
    for name in candidates:
        path = project_dir / name
        if path.exists():
            return path
    raise FileNotFoundError(f"No rendered MP4 found in {project_dir}")


def _copy(source: Path, destination: Path) -> Path:
    if not source.exists():
        raise FileNotFoundError(f"Required publish file is missing: {source}")
    shutil.copy2(source, destination)
    return destination
