from __future__ import annotations

from pathlib import Path

from .assets import generate_storyboard
from .export import export_render_package
from .package import package_project
from .placeholders import generate_placeholders
from .readiness import check_project, format_report


def prepare_project(project_dir: Path) -> list[Path]:
    written: list[Path] = []
    preview = generate_storyboard(project_dir)
    written.append(preview)
    written.extend(generate_placeholders(project_dir))
    written.extend(export_render_package(project_dir))
    written.extend(package_project(project_dir))
    report = format_report(project_dir, check_project(project_dir))
    readiness_path = project_dir / "readiness.md"
    readiness_path.write_text(report, encoding="utf-8")
    written.append(readiness_path)
    return written


def prepare_batch(root_dir: Path, limit: int | None = None) -> dict[str, list[str]]:
    manifests = sorted(root_dir.glob("*/render_manifest.json"))
    if limit is not None:
        manifests = manifests[:limit]

    prepared: dict[str, list[str]] = {}
    for manifest_path in manifests:
        project_dir = manifest_path.parent
        written = prepare_project(project_dir)
        prepared[str(project_dir)] = [str(path) for path in written]
    return prepared
