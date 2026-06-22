from __future__ import annotations

import html
import json
import stat
from pathlib import Path


def export_render_package(project_dir: Path) -> list[Path]:
    manifest = json.loads((project_dir / "render_manifest.json").read_text(encoding="utf-8"))
    written = [
        _write_audio_list(project_dir, manifest),
        _write_host_video_list(project_dir, manifest),
        _write_render_script(project_dir, manifest, captions=False),
        _write_render_script(project_dir, manifest, captions=True),
        _write_host_render_script(project_dir, manifest),
        _write_playback_page(project_dir, manifest),
        _write_export_notes(project_dir, manifest),
    ]
    return written


def export_render_packages(root_dir: Path) -> list[Path]:
    written: list[Path] = []
    for manifest_path in sorted(root_dir.glob("*/render_manifest.json")):
        written.extend(export_render_package(manifest_path.parent))
    return written


def _write_audio_list(project_dir: Path, manifest: dict) -> Path:
    path = project_dir / "audio_list.txt"
    lines = []
    for scene in manifest["scenes"]:
        lines.append(f"file 'scene_{scene['number']:02}.wav'")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _write_host_video_list(project_dir: Path, manifest: dict) -> Path:
    path = project_dir / "host_video_list.txt"
    lines = []
    for scene in manifest["scenes"]:
        lines.append(f"file 'lipsync/host_scene_{scene['number']:02}.mp4'")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _write_render_script(project_dir: Path, manifest: dict, captions: bool) -> Path:
    output_name = "final_captioned.mp4" if captions else "final.mp4"
    path = project_dir / ("render_captioned.sh" if captions else "render_final.sh")
    scene_inputs = []
    filter_parts = []
    audio_inputs = []
    for index, scene in enumerate(manifest["scenes"]):
        number = scene["number"]
        duration = scene["duration_seconds"]
        scene_inputs.extend(["-loop", "1", "-t", str(duration), "-i", f"images/scene_{number:02}.png"])
        audio_inputs.extend(["-i", f"scene_{number:02}.wav"])
        video_filter = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1"
        if captions:
            video_filter += ",subtitles=captions_burn.srt:force_style='FontName=Arial,FontSize=11,PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Alignment=2,MarginV=90'"
        video_filter += ",format=yuv420p"
        filter_parts.append(f"[{index}:v]{video_filter}[v{index}]")
    video_labels = "".join(f"[v{index}]" for index in range(len(manifest["scenes"])))
    audio_offset = len(manifest["scenes"])
    audio_labels = "".join(f"[{audio_offset + index}:a]" for index in range(len(manifest["scenes"])))
    filter_complex = ";".join(
        [
            *filter_parts,
            f"{video_labels}concat=n={len(manifest['scenes'])}:v=1:a=0[vout]",
            f"{audio_labels}concat=n={len(manifest['scenes'])}:v=0:a=1[aout]",
        ]
    )
    command = [
        "ffmpeg",
        "-y",
        *scene_inputs,
        *audio_inputs,
        "-i",
        "music.wav",
        "-filter_complex",
        f'"{filter_complex};[aout][{len(manifest["scenes"]) * 2}:a]amix=inputs=2:duration=first:weights=1 0.18[audio]"',
        "-map",
        '"[vout]"',
        "-map",
        '"[audio]"',
        "-r",
        str(manifest["fps"]),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-c:a",
        "aac",
        "-shortest",
        output_name,
    ]
    script = "#!/usr/bin/env bash\nset -euo pipefail\ncd \"$(dirname \"$0\")\"\n\n" + " \\\n  ".join(command) + "\n"
    path.write_text(script, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def _write_host_render_script(project_dir: Path, manifest: dict) -> Path:
    path = project_dir / "render_host.sh"
    command = [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        "host_video_list.txt",
        "-i",
        "music.wav",
        "-filter_complex",
        '"[0:a][1:a]amix=inputs=2:duration=first:weights=1 0.12[audio]"',
        "-map",
        "0:v",
        "-map",
        '"[audio]"',
        "-r",
        str(manifest["fps"]),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-c:a",
        "aac",
        "-shortest",
        "final_host.mp4",
    ]
    script = "#!/usr/bin/env bash\nset -euo pipefail\ncd \"$(dirname \"$0\")\"\n\n" + " \\\n  ".join(command) + "\n"
    path.write_text(script, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def _write_playback_page(project_dir: Path, manifest: dict) -> Path:
    path = project_dir / "playback.html"
    scenes = []
    for scene in manifest["scenes"]:
        number = scene["number"]
        scenes.append(
            {
                "number": number,
                "title": scene["title"],
                "duration": scene["duration_seconds"],
                "image": f"images/scene_{number:02}.svg",
                "audio": f"scene_{number:02}.wav",
            }
        )
    scene_json = json.dumps(scenes, ensure_ascii=False)
    path.write_text(
        f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(manifest['topic'])} Playback</title>
  <style>
    body {{ margin: 0; background: #08080b; color: #f7f1e8; font-family: Arial, sans-serif; display: grid; min-height: 100vh; place-items: center; }}
    main {{ width: min(100vw, 540px); }}
    img {{ width: 100%; aspect-ratio: 9 / 16; object-fit: cover; background: #000; display: block; }}
    section {{ padding: 16px; }}
    h1 {{ font-size: 22px; margin: 0 0 6px; }}
    p {{ color: #d8d1c4; margin: 0 0 12px; }}
    button {{ border: 1px solid #5a4a32; background: #f3d38a; color: #17120c; padding: 10px 14px; font-weight: 700; cursor: pointer; }}
  </style>
</head>
<body>
  <main>
    <img id="frame" src="{scenes[0]['image']}" alt="Current scene">
    <section>
      <h1 id="title"></h1>
      <p id="meta"></p>
      <button id="play">Play Preview</button>
      <audio id="audio"></audio>
    </section>
  </main>
  <script>
    const scenes = {scene_json};
    let index = 0;
    const frame = document.getElementById('frame');
    const title = document.getElementById('title');
    const meta = document.getElementById('meta');
    const audio = document.getElementById('audio');
    function showScene() {{
      const scene = scenes[index];
      frame.src = scene.image;
      title.textContent = `Scene ${{scene.number}}: ${{scene.title}}`;
      meta.textContent = `${{scene.duration}} seconds`;
      audio.src = scene.audio;
    }}
    audio.addEventListener('ended', () => {{
      index += 1;
      if (index < scenes.length) {{
        showScene();
        audio.play();
      }}
    }});
    document.getElementById('play').addEventListener('click', () => {{
      index = 0;
      showScene();
      audio.play();
    }});
    showScene();
  </script>
</body>
</html>
""",
        encoding="utf-8",
    )
    return path


def _write_export_notes(project_dir: Path, manifest: dict) -> Path:
    path = project_dir / "render_export.md"
    path.write_text(
        f"""# Render Export

Package: {manifest['topic']}

Generated files:

- `render_final.sh`: FFmpeg command for `final.mp4`
- `render_captioned.sh`: FFmpeg command for `final_captioned.mp4`
- `audio_list.txt`: scene narration WAV list
- `host_video_list.txt`: host scene MP4 list for `final_host.mp4`
- `playback.html`: browser-based scene/audio preview

Run after FFmpeg is installed:

```bash
./render_final.sh
./render_captioned.sh
./render_host.sh
```

The current media may be placeholder output. Replace placeholder WAV/SVG files with
real XTTS, ComfyUI, and lip-sync outputs before publishing.
""",
        encoding="utf-8",
    )
    return path
