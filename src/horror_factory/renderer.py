from __future__ import annotations

import json
from pathlib import Path

from .models import ProductionPlan


def write_render_manifest(plan: ProductionPlan) -> str:
    data = {
        "topic": plan.brief.topic,
        "language": plan.brief.language,
        "duration_minutes": plan.brief.duration_minutes,
        "narrator": plan.narrator.name,
        "aspect_ratio": plan.narrator.aspect_ratio,
        "fps": plan.narrator.fps,
        "scenes": [
            {
                "number": scene.number,
                "title": scene.title,
                "duration_seconds": scene.duration_seconds,
                "image": f"scene_{scene.number:02}.png",
                "voice": f"scene_{scene.number:02}.wav",
                "sfx": scene.sfx,
                "prompt": scene.image_prompt,
            }
            for scene in plan.scenes
        ],
    }
    return json.dumps(data, indent=2, ensure_ascii=False)


def write_ffmpeg_notes(output_dir: Path) -> str:
    return f"""# FFmpeg render notes

Generate one image and one narration WAV per scene using the manifest names, then render:

```bash
ffmpeg -y -f concat -safe 0 -i {output_dir}/render_list.txt -i music.wav -shortest -c:v libx264 -c:a aac final.mp4
```

Create `render_list.txt` entries like:

```text
file 'scene_01.png'
duration 24
file 'scene_02.png'
duration 24
```

For production, replace this simple still-image flow with animated zoom/fog clips per scene.
"""
