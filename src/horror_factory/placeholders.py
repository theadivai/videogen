from __future__ import annotations

import json
import math
import wave
from pathlib import Path


SAMPLE_RATE = 22050


def generate_placeholders(project_dir: Path) -> list[Path]:
    manifest = json.loads((project_dir / "render_manifest.json").read_text(encoding="utf-8"))
    written: list[Path] = []
    for scene in manifest["scenes"]:
        voice_path = project_dir / f"scene_{scene['number']:02}.wav"
        _write_tone_wav(voice_path, scene["duration_seconds"], frequency=150 + scene["number"] * 7, amplitude=0.012)
        written.append(voice_path)

    total_duration = sum(scene["duration_seconds"] for scene in manifest["scenes"])
    music_path = project_dir / "music.wav"
    _write_tone_wav(music_path, total_duration, frequency=56, amplitude=0.018)
    written.append(music_path)

    avatar_path = project_dir / "avatar.svg"
    avatar_path.write_text(_avatar_svg(manifest["narrator"]), encoding="utf-8")
    written.append(avatar_path)

    notes_path = project_dir / "placeholder_assets.md"
    notes_path.write_text(_placeholder_notes(manifest), encoding="utf-8")
    written.append(notes_path)
    return written


def generate_placeholders_for_root(root_dir: Path) -> list[Path]:
    written: list[Path] = []
    for manifest_path in sorted(root_dir.glob("*/render_manifest.json")):
        written.extend(generate_placeholders(manifest_path.parent))
    return written


def _write_tone_wav(path: Path, duration_seconds: int, frequency: float, amplitude: float) -> None:
    frame_count = max(1, int(duration_seconds * SAMPLE_RATE))
    one_second = _tone_frames(min(frame_count, SAMPLE_RATE), frequency, amplitude)
    full_seconds, remainder = divmod(frame_count, SAMPLE_RATE)
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(SAMPLE_RATE)
        for _ in range(full_seconds):
            file.writeframes(one_second)
        if remainder:
            file.writeframes(one_second[: remainder * 2])


def _tone_frames(frame_count: int, frequency: float, amplitude: float) -> bytes:
    frames = bytearray()
    for index in range(frame_count):
        envelope = min(1.0, index / (SAMPLE_RATE * 0.08), (frame_count - index) / (SAMPLE_RATE * 0.08))
        wobble = math.sin(2 * math.pi * 0.7 * index / SAMPLE_RATE) * 0.25 + 0.75
        value = math.sin(2 * math.pi * frequency * index / SAMPLE_RATE) * amplitude * envelope * wobble
        frames.extend(int(value * 32767).to_bytes(2, byteorder="little", signed=True))
    return bytes(frames)


def _avatar_svg(narrator: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1920" viewBox="0 0 1080 1920">
  <defs>
    <radialGradient id="glow" cx="50%" cy="38%" r="45%">
      <stop offset="0%" stop-color="#584152"/>
      <stop offset="100%" stop-color="#111016"/>
    </radialGradient>
  </defs>
  <rect width="1080" height="1920" fill="#0f0e13"/>
  <circle cx="540" cy="620" r="360" fill="url(#glow)"/>
  <ellipse cx="540" cy="700" rx="210" ry="270" fill="#2a2027"/>
  <circle cx="540" cy="560" r="180" fill="#8f6b65"/>
  <path d="M350 530 C390 250 690 250 730 530 C690 430 390 430 350 530 Z" fill="#171217"/>
  <circle cx="480" cy="555" r="18" fill="#1b1113"/>
  <circle cx="600" cy="555" r="18" fill="#1b1113"/>
  <path d="M480 665 C525 700 575 700 620 665" fill="none" stroke="#3a2023" stroke-width="10" stroke-linecap="round"/>
  <path d="M330 940 C420 820 660 820 750 940 L850 1540 L230 1540 Z" fill="#171217"/>
  <text x="540" y="1680" text-anchor="middle" fill="#f3d38a" font-family="Georgia, serif" font-size="64">{narrator}</text>
  <text x="540" y="1750" text-anchor="middle" fill="#d8d1c4" font-family="Arial, sans-serif" font-size="32">placeholder narrator portrait</text>
</svg>
"""


def _placeholder_notes(manifest: dict) -> str:
    return f"""# Placeholder Assets

These files are generated for pipeline testing only.

- Voice files are low-volume tones, not real narration.
- `music.wav` is a low drone placeholder.
- `avatar.svg` is a simple placeholder portrait.

Replace these with XTTS/Piper voice, proper music/SFX, and a generated narrator
portrait before publishing `{manifest['topic']}`.
"""
