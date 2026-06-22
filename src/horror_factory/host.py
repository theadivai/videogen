from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


EXPRESSIONS = [
    ("neutral", "calm direct gaze, controlled fear, lips gently closed"),
    ("whisper", "leaning toward camera, worried eyes, soft whispering mouth shape"),
    ("fear", "wide anxious eyes, tense brows, parted lips, candlelit face"),
    ("sadness", "heavy eyelids, restrained grief, moist eyes, muted expression"),
    ("warning", "intense eye contact, raised brow, one hand slightly lifted"),
    ("shock", "frozen expression, widened eyes, shallow breath, dramatic shadow"),
]


def generate_host_assets(project_dir: str | Path) -> list[Path]:
    project_path = Path(project_dir)
    manifest = json.loads((project_path / "render_manifest.json").read_text(encoding="utf-8"))
    identity = _identity_from_manifest(manifest)
    written = [
        _write_identity_json(project_path, identity),
        _write_identity_markdown(project_path, identity),
        _write_expression_prompts(project_path, identity),
        _write_avatar_png(project_path, identity),
    ]
    return written


def generate_host_assets_for_root(root_dir: str | Path, limit: int | None = None) -> list[Path]:
    root = Path(root_dir)
    projects = [p for p in sorted(root.iterdir()) if (p / "render_manifest.json").exists()]
    if limit is not None:
        projects = projects[: max(0, limit)]
    written: list[Path] = []
    for project in projects:
        written.extend(generate_host_assets(project))
    return written


def import_host_avatar(
    project_dir: str | Path,
    source_image: str | Path,
    validate: bool = True,
    preserve_existing: bool = True,
) -> list[Path]:
    project_path = Path(project_dir)
    source_path = Path(source_image)
    if not source_path.exists():
        raise FileNotFoundError(f"Missing host portrait source: {source_path}")
    if not (project_path / "render_manifest.json").exists():
        raise FileNotFoundError(f"Missing render manifest in package: {project_path}")

    avatar_path = project_path / "avatar.png"
    written: list[Path] = []
    if preserve_existing and avatar_path.exists():
        backup_path = project_path / "avatar_placeholder.png"
        if backup_path.resolve() != avatar_path.resolve():
            shutil.copy2(avatar_path, backup_path)
            written.append(backup_path)

    _copy_as_png(source_path, avatar_path)
    written.append(avatar_path)

    ok, detail = check_host_face(project_path)
    if validate and not ok:
        raise RuntimeError(f"Imported avatar failed face validation: {detail}")

    source_note = project_path / "avatar_source.md"
    status = "passed" if ok else "not passed"
    source_note.write_text(
        "\n".join(
            [
                "# Avatar Source",
                "",
                f"Source image: {source_path}",
                f"Package avatar: {avatar_path}",
                f"Face validation: {status}",
                f"Validation detail: {detail}",
                "",
                "Use a self-owned or properly licensed portrait for production.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    written.append(source_note)
    return written


def check_host_face(project_dir: str | Path, avatar_name: str = "avatar.png") -> tuple[bool, str]:
    project_path = Path(project_dir)
    avatar_path = project_path / avatar_name
    if not avatar_path.exists():
        return False, f"missing avatar: {avatar_path}"
    try:
        import cv2
    except Exception as exc:  # pragma: no cover - dependency guard
        return _check_host_face_with_liveportrait_venv(avatar_path, exc)

    image = cv2.imread(str(avatar_path))
    if image is None:
        return False, f"avatar is not a readable raster image: {avatar_path}"
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    cascade_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
    detector = cv2.CascadeClassifier(str(cascade_path))
    faces = detector.detectMultiScale(gray, scaleFactor=1.08, minNeighbors=4, minSize=(80, 80))
    if len(faces) == 0:
        return False, f"no face detected in {avatar_path}"
    areas = [int(w * h) for (_, _, w, h) in faces]
    return True, f"{len(faces)} face(s) detected in {avatar_path}; largest area {max(areas)} px"


def _check_host_face_with_liveportrait_venv(avatar_path: Path, import_error: Exception) -> tuple[bool, str]:
    python = Path("external/LivePortrait/.venv/bin/python")
    if not python.exists():
        return False, f"OpenCV unavailable: {import_error}"
    code = r"""
import sys
from pathlib import Path
import cv2

avatar_path = Path(sys.argv[1])
image = cv2.imread(str(avatar_path))
if image is None:
    print(f"FAIL avatar is not a readable raster image: {avatar_path}")
    raise SystemExit(0)
gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
cascade_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
detector = cv2.CascadeClassifier(str(cascade_path))
faces = detector.detectMultiScale(gray, scaleFactor=1.08, minNeighbors=4, minSize=(80, 80))
if len(faces) == 0:
    print(f"FAIL no face detected in {avatar_path}")
else:
    areas = [int(w * h) for (_, _, w, h) in faces]
    print(f"OK {len(faces)} face(s) detected in {avatar_path}; largest area {max(areas)} px")
"""
    result = subprocess.run(
        [str(python), "-c", code, str(avatar_path.resolve())],
        capture_output=True,
        text=True,
        check=False,
    )
    output = (result.stdout or result.stderr).strip()
    if output.startswith("OK "):
        return True, output[3:]
    if output.startswith("FAIL "):
        return False, output[5:]
    return False, output or f"OpenCV unavailable: {import_error}"


def format_host_face_check(project_dir: str | Path, avatar_name: str = "avatar.png") -> str:
    ok, detail = check_host_face(project_dir, avatar_name)
    status = "OK" if ok else "MISSING"
    return f"# Host face diagnostics\n\n- avatar face: {status} - {detail}"


def _copy_as_png(source_path: Path, avatar_path: Path) -> None:
    avatar_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source_path) as image:
        image.convert("RGB").save(avatar_path)


def _identity_from_manifest(manifest: dict) -> dict:
    narrator = manifest.get("narrator", "Aisha Raaz")
    return {
        "name": narrator,
        "role": "self-owned Hindi/Hinglish female horror narrator",
        "age_range": "late 20s to early 30s",
        "face": "oval Indian face, expressive dark brown eyes, defined brows, natural skin texture",
        "hair": "long black wavy hair, center parted, controlled flyaways",
        "wardrobe": "deep maroon-black traditional kurta, oxidized silver jhumka earrings, subtle nose pin",
        "lighting": "cinematic candlelit low key lighting, soft rim light, moonlit blue shadows",
        "camera": "vertical 9:16, close-up to half-body, 50mm portrait feel, shallow depth of field",
        "do_not_change": [
            "same face shape",
            "same eye color",
            "same hairstyle",
            "same jewelry",
            "same maroon-black wardrobe",
        ],
        "negative_prompt": (
            "different person, child, elderly, cartoon, plastic skin, extra fingers, "
            "distorted face, asymmetrical eyes, heavy glam makeup, watermark, text"
        ),
    }


def _base_prompt(identity: dict) -> str:
    return (
        f"{identity['name']}, {identity['role']}, {identity['age_range']}, "
        f"{identity['face']}, {identity['hair']}, {identity['wardrobe']}, "
        f"{identity['lighting']}, {identity['camera']}, realistic cinematic portrait"
    )


def _write_identity_json(project_path: Path, identity: dict) -> Path:
    path = project_path / "host_identity.json"
    path.write_text(json.dumps(identity, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _write_identity_markdown(project_path: Path, identity: dict) -> Path:
    path = project_path / "host_identity.md"
    lines = [
        "# Host Identity",
        "",
        f"Name: {identity['name']}",
        f"Role: {identity['role']}",
        "",
        "Base prompt:",
        "",
        _base_prompt(identity),
        "",
        "Negative prompt:",
        "",
        identity["negative_prompt"],
        "",
        "Continuity anchors:",
    ]
    lines.extend(f"- {item}" for item in identity["do_not_change"])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _write_expression_prompts(project_path: Path, identity: dict) -> Path:
    path = project_path / "host_expression_prompts.json"
    base = _base_prompt(identity)
    prompts = [
        {
            "expression": name,
            "prompt": f"{base}, expression: {description}",
            "negative_prompt": identity["negative_prompt"],
        }
        for name, description in EXPRESSIONS
    ]
    path.write_text(json.dumps(prompts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _write_avatar_png(project_path: Path, identity: dict) -> Path:
    path = project_path / "avatar.png"
    width, height = 768, 1024
    image = Image.new("RGB", (width, height), (15, 13, 18))
    draw = ImageDraw.Draw(image, "RGBA")
    for y in range(height):
        amount = y / height
        draw.line((0, y, width, y), fill=(round(18 + 16 * amount), round(13 + 8 * amount), round(20 + 12 * amount)))
    draw.ellipse((110, 80, 658, 670), fill=(57, 35, 48, 255))
    draw.ellipse((258, 190, 510, 500), fill=(139, 99, 89, 255))
    draw.pieslice((214, 120, 554, 460), 180, 360, fill=(20, 16, 20, 255))
    draw.rectangle((198, 540, 570, 910), fill=(28, 19, 28, 255))
    draw.polygon([(198, 540), (570, 540), (500, 910), (268, 910)], fill=(43, 18, 29, 255))
    draw.ellipse((318, 318, 344, 344), fill=(18, 12, 14, 255))
    draw.ellipse((424, 318, 450, 344), fill=(18, 12, 14, 255))
    draw.arc((326, 402, 448, 466), 15, 165, fill=(58, 28, 32, 255), width=5)
    draw.ellipse((205, 360, 235, 410), outline=(185, 158, 118, 255), width=5)
    draw.ellipse((533, 360, 563, 410), outline=(185, 158, 118, 255), width=5)
    font = _font(42)
    small = _font(24)
    draw.text((width / 2, 900), identity["name"], anchor="mm", font=font, fill=(245, 218, 159, 255))
    draw.text((width / 2, 946), "consistent host placeholder", anchor="mm", font=small, fill=(216, 209, 195, 255))
    image.save(path)
    return path


def _font(size: int):
    for path in (
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()
