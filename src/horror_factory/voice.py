from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path


def synthesize_project_voice(
    project_dir: Path,
    voice: str = "Aman",
    rate: int = 150,
    ffmpeg_dir: Path | None = None,
    provider: str = "say",
    piper_model: Path | None = None,
) -> list[Path]:
    if provider == "piper":
        return _synthesize_with_piper(project_dir, piper_model=piper_model, ffmpeg_dir=ffmpeg_dir)
    if provider != "say":
        raise ValueError(f"Unsupported voice provider: {provider}")
    return _synthesize_with_say(project_dir, voice=voice, rate=rate, ffmpeg_dir=ffmpeg_dir)


def synthesize_root_voice(
    root_dir: Path,
    voice: str = "Aman",
    rate: int = 150,
    ffmpeg_dir: Path | None = None,
    limit: int | None = None,
    provider: str = "say",
    piper_model: Path | None = None,
) -> list[Path]:
    project_dirs = [path.parent for path in sorted(root_dir.glob("*/render_manifest.json"))]
    if limit is not None:
        project_dirs = project_dirs[:limit]
    written: list[Path] = []
    for project_dir in project_dirs:
        written.extend(
            synthesize_project_voice(
                project_dir,
                voice=voice,
                rate=rate,
                ffmpeg_dir=ffmpeg_dir,
                provider=provider,
                piper_model=piper_model,
            )
        )
    return written


def _synthesize_with_say(project_dir: Path, voice: str, rate: int, ffmpeg_dir: Path | None) -> list[Path]:
    say = shutil.which("say")
    if say is None:
        raise RuntimeError("macOS 'say' command not found")

    if ffmpeg_dir is not None:
        ffmpeg_dir = ffmpeg_dir.resolve()
    env = os.environ.copy()
    if ffmpeg_dir is not None:
        env["PATH"] = f"{ffmpeg_dir}:{env.get('PATH', '')}"

    manifest = json.loads((project_dir / "render_manifest.json").read_text(encoding="utf-8"))
    written: list[Path] = []
    for scene in manifest["scenes"]:
        number = scene["number"]
        text_file = project_dir / "narration" / f"scene_{number:02}.txt"
        aiff_path = project_dir / f"scene_{number:02}.aiff"
        wav_path = project_dir / f"scene_{number:02}.wav"
        subprocess.run(
            [say, "-v", voice, "-r", str(rate), "-f", str(text_file), "-o", str(aiff_path)],
            check=True,
        )
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(aiff_path), "-ar", "22050", "-ac", "1", str(wav_path)],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=True,
        )
        aiff_path.unlink(missing_ok=True)
        written.append(wav_path)

    notes = project_dir / "voice_synthesis.md"
    notes.write_text(
        f"""# Voice Synthesis

Generated with macOS `say`.

- Voice: {voice}
- Rate: {rate}

This is a local review baseline. Replace with XTTS-v2, Piper, or a cloned narrator
voice before publishing.
""",
        encoding="utf-8",
    )
    written.append(notes)
    return written


def _synthesize_with_piper(project_dir: Path, piper_model: Path | None, ffmpeg_dir: Path | None) -> list[Path]:
    if ffmpeg_dir is not None:
        ffmpeg_dir = ffmpeg_dir.resolve()
    env = os.environ.copy()
    if ffmpeg_dir is not None:
        env["PATH"] = f"{ffmpeg_dir}:{env.get('PATH', '')}"
    piper = shutil.which("piper", path=env.get("PATH")) or shutil.which("piper-tts", path=env.get("PATH"))
    if piper is None:
        raise RuntimeError("Piper command not found. Install Piper and add `piper` or `piper-tts` to PATH.")
    if piper_model is None:
        raise RuntimeError("Piper model path is required. Pass --piper-model /path/to/model.onnx.")
    piper_model = piper_model.expanduser().resolve()
    if not piper_model.exists():
        raise FileNotFoundError(f"Piper model not found: {piper_model}")

    manifest = json.loads((project_dir / "render_manifest.json").read_text(encoding="utf-8"))
    written: list[Path] = []
    for scene in manifest["scenes"]:
        number = scene["number"]
        text_file = project_dir / "narration" / f"scene_{number:02}.txt"
        raw_wav_path = project_dir / f"scene_{number:02}.piper.wav"
        wav_path = project_dir / f"scene_{number:02}.wav"
        with text_file.open("r", encoding="utf-8") as input_file:
            subprocess.run(
                [piper, "--model", str(piper_model), "--output_file", str(raw_wav_path)],
                stdin=input_file,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                check=True,
            )
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(raw_wav_path), "-ar", "22050", "-ac", "1", str(wav_path)],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=True,
        )
        raw_wav_path.unlink(missing_ok=True)
        written.append(wav_path)

    notes = project_dir / "voice_synthesis.md"
    notes.write_text(
        f"""# Voice Synthesis

Generated with Piper.

- Provider: Piper
- Model: {piper_model}

Use a consistent Hindi/Hinglish female model or custom trained voice here for the
production narrator identity.
""",
        encoding="utf-8",
    )
    written.append(notes)
    return written
