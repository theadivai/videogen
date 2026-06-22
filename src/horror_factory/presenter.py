from __future__ import annotations

import json
from pathlib import Path


SHOT_TYPES = [
    ("intro", "full-body host steps into moonlit haveli corridor, slow push-in"),
    ("warning", "host raises one hand slightly, body angled toward a dark doorway"),
    ("walkthrough", "host walks past cracked walls and hanging fabric, lantern in hand"),
    ("reveal", "host turns back toward camera, fearful expression, shadow behind her"),
    ("outro", "host stands still in blue moonlight, direct warning gaze to camera"),
]


def generate_presenter_assets(project_dir: str | Path) -> list[Path]:
    project_path = Path(project_dir)
    manifest = json.loads((project_path / "render_manifest.json").read_text(encoding="utf-8"))
    identity = _load_host_identity(project_path, manifest)
    prompts = _presenter_prompts(identity, manifest)
    written = [
        _write_presenter_json(project_path, prompts),
        _write_presenter_markdown(project_path, prompts),
        _write_presenter_shotlist(project_path, prompts),
    ]
    return written


def generate_presenter_assets_for_root(root_dir: str | Path, limit: int | None = None) -> list[Path]:
    root = Path(root_dir)
    projects = [path.parent for path in sorted(root.glob("*/render_manifest.json"))]
    if limit is not None:
        projects = projects[: max(0, limit)]
    written: list[Path] = []
    for project in projects:
        written.extend(generate_presenter_assets(project))
    return written


def _load_host_identity(project_path: Path, manifest: dict) -> dict:
    identity_path = project_path / "host_identity.json"
    if identity_path.exists():
        return json.loads(identity_path.read_text(encoding="utf-8"))
    return {
        "name": manifest.get("narrator", "Aisha Raaz"),
        "role": "self-owned Hindi/Hinglish female horror narrator",
        "face": "realistic Indian female host with expressive dark eyes",
        "hair": "long black wavy hair",
        "wardrobe": "deep maroon-black traditional kurta with subtle silver jewelry",
        "lighting": "cinematic candlelit low key lighting with moonlit blue shadows",
        "negative_prompt": "different person, cartoon, distorted body, extra limbs, bad hands, watermark, text",
    }


def _presenter_prompts(identity: dict, manifest: dict) -> list[dict]:
    base = (
        f"{identity['name']}, {identity['role']}, {identity['face']}, {identity['hair']}, "
        f"{identity['wardrobe']}, full-body presenter, realistic anatomy, cinematic Indian horror set, "
        f"{identity.get('lighting', 'low key horror lighting')}, vertical 9:16"
    )
    negative = identity.get(
        "negative_prompt",
        "different person, cartoon, distorted body, extra limbs, bad hands, watermark, text",
    )
    prompts: list[dict] = []
    scenes = manifest.get("scenes", [])
    for index, scene in enumerate(scenes):
        shot_name, shot_action = SHOT_TYPES[index % len(SHOT_TYPES)]
        prompts.append(
            {
                "scene": scene.get("number", index + 1),
                "title": scene.get("title", f"Scene {index + 1}"),
                "shot_type": shot_name,
                "prompt": f"{base}, {shot_action}, scene mood: {scene.get('prompt', '')}",
                "negative_prompt": negative,
                "motion_note": "Use after talking-head validation; keep face, wardrobe, and jewelry identical across shots.",
            }
        )
    return prompts


def _write_presenter_json(project_path: Path, prompts: list[dict]) -> Path:
    path = project_path / "presenter_prompts.json"
    path.write_text(json.dumps(prompts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _write_presenter_markdown(project_path: Path, prompts: list[dict]) -> Path:
    path = project_path / "presenter_handoff.md"
    lines = [
        "# Full-Body Presenter Handoff",
        "",
        "Use this after the story format, voice, and talking-head host are validated.",
        "Keep identity, wardrobe, jewelry, and face consistent with `host_identity.json` and `avatar.png`.",
        "",
    ]
    for item in prompts:
        lines.extend(
            [
                f"## Scene {item['scene']:02d}: {item['title']}",
                "",
                f"Shot: {item['shot_type']}",
                "",
                "Prompt:",
                item["prompt"],
                "",
                "Negative prompt:",
                item["negative_prompt"],
                "",
                f"Motion note: {item['motion_note']}",
                "",
            ]
        )
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _write_presenter_shotlist(project_path: Path, prompts: list[dict]) -> Path:
    path = project_path / "presenter_shotlist.csv"
    lines = ["scene,title,shot_type,motion_note"]
    for item in prompts:
        lines.append(
            ",".join(
                [
                    str(item["scene"]),
                    _csv(item["title"]),
                    _csv(item["shot_type"]),
                    _csv(item["motion_note"]),
                ]
            )
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _csv(value: str) -> str:
    return '"' + str(value).replace('"', '""') + '"'
