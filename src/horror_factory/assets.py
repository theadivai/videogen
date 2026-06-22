from __future__ import annotations

import html
import json
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def generate_storyboard(project_dir: Path) -> Path:
    manifest_path = project_dir / "render_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    images_dir = project_dir / "images"
    images_dir.mkdir(exist_ok=True)

    render_entries: list[str] = []
    for scene in manifest["scenes"]:
        image_path = images_dir / f"scene_{scene['number']:02}.svg"
        image_path.write_text(_scene_svg(scene, manifest), encoding="utf-8")
        _write_scene_png(images_dir / f"scene_{scene['number']:02}.png", scene, manifest)
        render_entries.append(f"file '{image_path}'")
        render_entries.append(f"duration {scene['duration_seconds']}")

    (project_dir / "render_list.txt").write_text("\n".join(render_entries) + "\n", encoding="utf-8")
    preview_path = project_dir / "preview.html"
    preview_path.write_text(_preview_html(manifest), encoding="utf-8")
    return preview_path


def generate_storyboards(root_dir: Path) -> list[Path]:
    preview_paths = []
    for manifest_path in sorted(root_dir.glob("*/render_manifest.json")):
        preview_paths.append(generate_storyboard(manifest_path.parent))
    return preview_paths


def _scene_svg(scene: dict, manifest: dict) -> str:
    title = html.escape(scene["title"])
    prompt = html.escape(scene["prompt"])
    sfx = html.escape(", ".join(scene["sfx"]))
    narrator = html.escape(manifest["narrator"])
    scene_no = int(scene["number"])
    hue = 230 + (scene_no * 17) % 80
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1920" viewBox="0 0 1080 1920">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="hsl({hue}, 32%, 10%)"/>
      <stop offset="55%" stop-color="hsl({hue + 20}, 42%, 15%)"/>
      <stop offset="100%" stop-color="hsl(15, 45%, 9%)"/>
    </linearGradient>
    <radialGradient id="lamp" cx="50%" cy="32%" r="44%">
      <stop offset="0%" stop-color="rgba(255,212,128,0.46)"/>
      <stop offset="100%" stop-color="rgba(255,212,128,0)"/>
    </radialGradient>
    <filter id="blur"><feGaussianBlur stdDeviation="18"/></filter>
  </defs>
  <rect width="1080" height="1920" fill="url(#bg)"/>
  <rect width="1080" height="1920" fill="url(#lamp)"/>
  <path d="M0 1450 C240 1320 420 1560 660 1420 C830 1320 960 1390 1080 1330 L1080 1920 L0 1920 Z" fill="rgba(8,8,10,0.74)"/>
  <g filter="url(#blur)" opacity="0.42">
    <circle cx="220" cy="520" r="110" fill="rgba(255,255,255,0.16)"/>
    <circle cx="780" cy="760" r="150" fill="rgba(255,255,255,0.10)"/>
    <circle cx="540" cy="1180" r="190" fill="rgba(255,255,255,0.09)"/>
  </g>
  <text x="72" y="120" fill="#f3d38a" font-family="Georgia, serif" font-size="42">Scene {scene_no:02}</text>
  <text x="72" y="210" fill="#fff7df" font-family="Georgia, serif" font-size="76" font-weight="700">{title}</text>
  <foreignObject x="72" y="310" width="936" height="420">
    <div xmlns="http://www.w3.org/1999/xhtml" style="color:#f4efe4;font-family:Arial,sans-serif;font-size:34px;line-height:1.35;">
      {prompt}
    </div>
  </foreignObject>
  <rect x="72" y="1510" width="936" height="190" rx="0" fill="rgba(0,0,0,0.46)" stroke="rgba(243,211,138,0.36)"/>
  <text x="110" y="1582" fill="#f3d38a" font-family="Arial,sans-serif" font-size="30">Narrator</text>
  <text x="110" y="1640" fill="#fff7df" font-family="Arial,sans-serif" font-size="44">{narrator}</text>
  <text x="110" y="1708" fill="#d8d1c4" font-family="Arial,sans-serif" font-size="28">SFX: {sfx}</text>
</svg>
"""


def _write_scene_png(path: Path, scene: dict, manifest: dict) -> None:
    width, height = 1080, 1920
    scene_no = int(scene["number"])
    base = Image.new("RGB", (width, height), _scene_color(scene_no, 0))
    draw = ImageDraw.Draw(base, "RGBA")

    for y in range(height):
        blend = y / height
        color = _blend(_scene_color(scene_no, 0), _scene_color(scene_no, 1), blend)
        draw.line((0, y, width, y), fill=color)

    draw.ellipse((-120, 260, 1200, 1280), fill=(255, 196, 108, 36))
    draw.ellipse((120, 340, 360, 580), fill=(255, 255, 255, 24))
    draw.ellipse((690, 640, 990, 940), fill=(255, 255, 255, 18))
    draw.polygon([(0, 1460), (240, 1330), (430, 1510), (650, 1415), (870, 1325), (1080, 1380), (1080, 1920), (0, 1920)], fill=(8, 8, 12, 210))

    title_font = _font(68)
    label_font = _font(42)
    body_font = _font(32)
    small_font = _font(28)

    draw.text((72, 116), f"Scene {scene_no:02}", font=label_font, fill=(243, 211, 138, 255))
    draw.multiline_text((72, 210), _wrap(scene["title"], 21), font=title_font, fill=(255, 247, 223, 255), spacing=10)
    draw.multiline_text((72, 370), _wrap(scene["prompt"], 46), font=body_font, fill=(244, 239, 228, 236), spacing=10)

    draw.rectangle((72, 1510, 1008, 1700), fill=(0, 0, 0, 118), outline=(243, 211, 138, 92), width=2)
    draw.text((110, 1580), "Narrator", font=small_font, fill=(243, 211, 138, 255))
    draw.text((110, 1636), manifest["narrator"], font=label_font, fill=(255, 247, 223, 255))
    draw.text((110, 1708), "SFX: " + ", ".join(scene["sfx"]), font=small_font, fill=(216, 209, 196, 255))
    base.save(path)


def _font(size: int):
    for path in (
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Supplemental/Georgia.ttf",
        "/System/Library/Fonts/SFNS.ttf",
    ):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _wrap(text: str, width: int) -> str:
    return "\n".join(textwrap.wrap(text, width=width, max_lines=8, placeholder="..."))


def _scene_color(scene_no: int, stop: int) -> tuple[int, int, int]:
    palettes = [
        ((18, 17, 28), (54, 31, 39)),
        ((12, 24, 25), (51, 38, 30)),
        ((27, 18, 22), (56, 44, 26)),
        ((15, 20, 35), (49, 28, 45)),
    ]
    return palettes[scene_no % len(palettes)][stop]


def _blend(a: tuple[int, int, int], b: tuple[int, int, int], amount: float) -> tuple[int, int, int]:
    return tuple(round(left + (right - left) * amount) for left, right in zip(a, b))


def _preview_html(manifest: dict) -> str:
    cards = []
    for scene in manifest["scenes"]:
        image = f"images/scene_{scene['number']:02}.svg"
        cards.append(
            f"""<article class="scene">
  <img src="{image}" alt="Scene {scene['number']} storyboard">
  <div>
    <h2>Scene {scene['number']:02}: {html.escape(scene['title'])}</h2>
    <p><strong>Duration:</strong> {scene['duration_seconds']}s</p>
    <p><strong>SFX:</strong> {html.escape(", ".join(scene['sfx']))}</p>
    <p>{html.escape(scene['prompt'])}</p>
  </div>
</article>"""
        )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(manifest['topic'])} Preview</title>
  <style>
    body {{ margin: 0; background: #101014; color: #f7f1e8; font-family: Arial, sans-serif; }}
    header {{ padding: 32px; border-bottom: 1px solid #34323a; }}
    h1 {{ margin: 0 0 8px; font-size: 32px; }}
    main {{ display: grid; gap: 20px; padding: 24px; }}
    .scene {{ display: grid; grid-template-columns: 180px 1fr; gap: 18px; align-items: start; border-bottom: 1px solid #34323a; padding-bottom: 20px; }}
    img {{ width: 180px; aspect-ratio: 9 / 16; object-fit: cover; background: #000; }}
    h2 {{ margin: 0 0 10px; font-size: 22px; }}
    p {{ margin: 6px 0; color: #d9d2c8; line-height: 1.45; }}
    @media (max-width: 680px) {{ .scene {{ grid-template-columns: 1fr; }} img {{ width: 100%; max-width: 260px; }} }}
  </style>
</head>
<body>
  <header>
    <h1>{html.escape(manifest['topic'])}</h1>
    <p>{manifest['duration_minutes']} minute {html.escape(manifest['language'])} storyboard preview · {len(manifest['scenes'])} scenes</p>
  </header>
  <main>
    {''.join(cards)}
  </main>
</body>
</html>
"""
