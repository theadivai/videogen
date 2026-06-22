from __future__ import annotations

import copy
import json
import time
import uuid
from pathlib import Path
from urllib import error, parse, request


DEFAULT_COMFYUI_URL = "http://127.0.0.1:8188"
NEGATIVE_PROMPT = "low quality, blurry, deformed, text, watermark, logo"


def check_comfyui(url: str = DEFAULT_COMFYUI_URL) -> tuple[bool, str]:
    try:
        with request.urlopen(f"{url.rstrip('/')}/system_stats", timeout=2) as response:
            if response.status == 200:
                return True, url.rstrip("/")
    except Exception as exc:  # pragma: no cover - environment dependent
        return False, str(exc)
    return False, "ComfyUI did not return OK"


def generate_project_images(
    project_dir: str | Path,
    provider: str = "storyboard",
    comfyui_url: str = DEFAULT_COMFYUI_URL,
    workflow: str | Path | None = None,
    fallback: bool = True,
    limit: int | None = None,
    missing_only: bool = False,
    start_scene: int | None = None,
) -> list[Path]:
    project_path = Path(project_dir)
    manifest = _load_manifest(project_path)
    completed = _completed_comfyui_images(project_path) if provider == "comfyui" else set()
    scenes = _select_scenes(
        manifest.get("scenes", []),
        limit=limit,
        missing_only=missing_only,
        start_scene=start_scene,
        project_path=project_path,
        completed=completed,
    )
    if not scenes:
        return []

    if provider == "storyboard":
        return _generate_storyboard(project_path, scenes, missing_only=missing_only)
    if provider == "comfyui":
        try:
            return _generate_with_comfyui(project_path, scenes, comfyui_url, workflow)
        except Exception:
            if not fallback:
                raise
            return _generate_storyboard(project_path, scenes, missing_only=missing_only)
    raise ValueError(f"Unsupported image provider: {provider}")


def generate_images(
    path: str | Path,
    provider: str = "storyboard",
    comfyui_url: str = DEFAULT_COMFYUI_URL,
    workflow: str | Path | None = None,
    fallback: bool = True,
    limit: int | None = None,
    missing_only: bool = False,
    start_scene: int | None = None,
) -> list[Path]:
    root = Path(path)
    if (root / "render_manifest.json").exists():
        return generate_project_images(root, provider, comfyui_url, workflow, fallback, limit, missing_only, start_scene)

    outputs: list[Path] = []
    projects = [p for p in sorted(root.iterdir()) if (p / "render_manifest.json").exists()]
    for project in projects[:limit] if limit is not None else projects:
        outputs.extend(generate_project_images(project, provider, comfyui_url, workflow, fallback, None, missing_only, start_scene))
    return outputs


def generate_root_images(
    root_dir: str | Path,
    provider: str = "storyboard",
    comfyui_url: str = DEFAULT_COMFYUI_URL,
    workflow: str | Path | None = None,
    fallback: bool = True,
    limit: int | None = None,
    missing_only: bool = False,
    start_scene: int | None = None,
) -> list[Path]:
    return generate_images(root_dir, provider, comfyui_url, workflow, fallback, limit, missing_only, start_scene)


def _load_manifest(project_path: Path) -> dict:
    manifest_path = project_path / "render_manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing render manifest: {manifest_path}")
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def _select_scenes(
    scenes: list[dict],
    limit: int | None,
    missing_only: bool,
    start_scene: int | None,
    project_path: Path,
    completed: set[Path],
) -> list[dict]:
    selected: list[dict] = []
    for scene in scenes:
        number = int(scene.get("number", len(selected) + 1))
        if start_scene is not None and number < start_scene:
            continue
        rel_path = Path("images") / f"scene_{number:02d}.png"
        if missing_only and rel_path in completed:
            continue
        selected.append(scene)
        if limit is not None and len(selected) >= max(0, limit):
            break
    return selected


def _generate_storyboard(project_path: Path, scenes: list[dict], missing_only: bool = False) -> list[Path]:
    images_dir = project_path / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    for scene in scenes:
        number = int(scene.get("number", len(created) + 1))
        prompt = scene.get("prompt") or scene.get("title") or f"Scene {number}"
        png_path = images_dir / f"scene_{number:02d}.png"
        if missing_only and png_path.exists():
            continue
        _write_storyboard_png(png_path, prompt, number)
        created.append(png_path)
    if created:
        _write_image_report(project_path, "storyboard", created)
    return created


def _write_storyboard_png(path: Path, prompt: str, number: int) -> None:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception as exc:  # pragma: no cover - dependency guard
        raise RuntimeError("Pillow is required for storyboard fallback image generation") from exc

    width, height = 720, 1280
    image = Image.new("RGB", (width, height), (14, 12, 18))
    draw = ImageDraw.Draw(image)
    for y in range(height):
        shade = int(18 + (y / height) * 34)
        draw.line((0, y, width, y), fill=(shade, max(8, shade - 10), max(18, shade + 6)))
    draw.rectangle((48, 56, width - 48, height - 56), outline=(168, 26, 49), width=4)
    draw.text((74, 86), f"SCENE {number:02d}", fill=(242, 216, 161))
    wrapped = _wrap_text(prompt, 36)[:14]
    y = 170
    for line in wrapped:
        draw.text((74, y), line, fill=(235, 232, 222))
        y += 42
    image.save(path)


def _generate_with_comfyui(
    project_path: Path,
    scenes: list[dict],
    comfyui_url: str,
    workflow: str | Path | None,
) -> list[Path]:
    ok, detail = check_comfyui(comfyui_url)
    if not ok:
        raise RuntimeError(f"ComfyUI is not reachable: {detail}")
    if workflow is None:
        raise RuntimeError("ComfyUI provider requires a workflow JSON file")

    workflow_path = Path(workflow)
    if not workflow_path.exists():
        raise FileNotFoundError(f"Missing ComfyUI workflow: {workflow_path}")

    template = json.loads(workflow_path.read_text(encoding="utf-8"))
    images_dir = project_path / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    client_id = str(uuid.uuid4())

    for scene in scenes:
        number = int(scene.get("number", len(created) + 1))
        prompt = scene.get("prompt") or scene.get("title") or f"Scene {number}"
        filename_prefix = f"horror_factory_{project_path.name}_scene_{number:02d}"
        prompt_workflow = _prepare_workflow(template, prompt, number, filename_prefix)
        prompt_id = _queue_prompt(comfyui_url, prompt_workflow, client_id)
        history = _wait_for_history(comfyui_url, prompt_id)
        source = _download_first_image(comfyui_url, history, images_dir / f"scene_{number:02d}.png")
        created.append(source)

    _write_image_report(project_path, "comfyui", created)
    return created


def _prepare_workflow(template: dict, prompt: str, scene_number: int, filename_prefix: str) -> dict:
    workflow = copy.deepcopy(template)
    positive_set = False
    for node in workflow.values():
        inputs = node.get("inputs", {})
        class_type = node.get("class_type", "")
        if class_type == "CLIPTextEncode" and not positive_set:
            inputs["text"] = prompt
            positive_set = True
        elif class_type == "CLIPTextEncode" and inputs.get("text") in {"", "{negative_prompt}"}:
            inputs["text"] = NEGATIVE_PROMPT
        elif class_type == "KSampler":
            inputs["seed"] = 41000 + scene_number
        elif class_type == "SaveImage":
            inputs["filename_prefix"] = filename_prefix
    if not positive_set:
        raise RuntimeError("Workflow does not contain a CLIPTextEncode node for the prompt")
    return workflow


def _queue_prompt(comfyui_url: str, workflow: dict, client_id: str) -> str:
    payload = json.dumps({"prompt": workflow, "client_id": client_id}).encode("utf-8")
    req = request.Request(
        f"{comfyui_url.rstrip('/')}/prompt",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"ComfyUI rejected workflow: {detail}") from exc
    return data["prompt_id"]


def _wait_for_history(comfyui_url: str, prompt_id: str, timeout_seconds: int = 1800) -> dict:
    deadline = time.time() + timeout_seconds
    url = f"{comfyui_url.rstrip('/')}/history/{prompt_id}"
    while time.time() < deadline:
        with request.urlopen(url, timeout=10) as response:
            history = json.loads(response.read().decode("utf-8"))
        if prompt_id in history:
            record = history[prompt_id]
            if record.get("status", {}).get("status_str") == "error":
                raise RuntimeError(json.dumps(record.get("status"), indent=2))
            outputs = record.get("outputs") or {}
            if any(output.get("images") for output in outputs.values()):
                return record
        time.sleep(2)
    raise TimeoutError(f"Timed out waiting for ComfyUI prompt {prompt_id}")


def _download_first_image(comfyui_url: str, history_record: dict, destination: Path) -> Path:
    for output in (history_record.get("outputs") or {}).values():
        for image in output.get("images") or []:
            query = parse.urlencode(
                {
                    "filename": image["filename"],
                    "subfolder": image.get("subfolder", ""),
                    "type": image.get("type", "output"),
                }
            )
            with request.urlopen(f"{comfyui_url.rstrip('/')}/view?{query}", timeout=120) as response:
                destination.write_bytes(response.read())
            return destination
    raise RuntimeError("ComfyUI finished without an image output")


def _write_image_report(project_path: Path, provider: str, images: list[Path]) -> None:
    existing = _read_report_files(project_path / "image_generation.md") if provider == "comfyui" else []
    all_images = sorted({*existing, *(path.relative_to(project_path) for path in images)})
    lines = [f"# Image generation", "", f"Provider: {provider}", "", "Files:"]
    lines.extend(f"- {path}" for path in all_images)
    (project_path / "image_generation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _read_report_files(path: Path) -> list[Path]:
    if not path.exists():
        return []
    files: list[Path] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("- "):
            files.append(Path(line[2:].strip()))
    return files


def _completed_comfyui_images(project_path: Path) -> set[Path]:
    report = project_path / "image_generation.md"
    if not report.exists():
        return set()
    text = report.read_text(encoding="utf-8")
    if "Provider: comfyui" not in text:
        return set()
    return set(_read_report_files(report))


def _wrap_text(text: str, width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current: list[str] = []
    for word in words:
        test = " ".join([*current, word])
        if current and len(test) > width:
            lines.append(" ".join(current))
            current = [word]
        else:
            current.append(word)
    if current:
        lines.append(" ".join(current))
    return lines
