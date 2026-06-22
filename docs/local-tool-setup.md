# Local Tool Setup

The repository can generate scripts, scene plans, captions, storyboards, previews,
and readiness reports with only Python. Final AI media generation needs extra tools.

## Required For Final MP4

### FFmpeg

macOS with Homebrew:

```bash
brew install ffmpeg
```

Check:

```bash
ffmpeg -version
```

No Homebrew/Conda fallback used in this workspace:

```bash
python3 -m pip install --user imageio-ffmpeg
mkdir -p bin
python3 - <<'PY'
from pathlib import Path
import imageio_ffmpeg
target = Path("bin/ffmpeg")
target.write_text(f"#!/usr/bin/env bash\nexec {imageio_ffmpeg.get_ffmpeg_exe()} \"$@\"\n")
target.chmod(0o755)
print(target)
PY
PATH="$PWD/bin:$PATH" ffmpeg -version
```

## Voice Options

### Fastest Baseline: Piper

Use Piper when you want a quick non-cloned local voice baseline.

Install options vary by machine. If a `piper` or `piper-tts` binary is available
on `PATH`, the pipeline can use it directly:

```bash
piper --help
```

Download a compatible `.onnx` voice model and run:

```bash
PYTHONPATH=src python3 -m horror_factory.cli voice outputs/rajasthan-ki-2-dayan \
  --provider piper \
  --piper-model models/voices/your-voice.onnx
```

This workspace currently has Piper installed through `pip --user`, a local
wrapper at `bin/piper`, and a Hindi model at:

```text
models/voices/hi_IN-rohan-medium.onnx
```

Verified command:

```bash
PYTHONPATH=src python3 -m horror_factory.cli voice outputs/test-haveli-dashboard \
  --provider piper \
  --piper-model models/voices/hi_IN-rohan-medium.onnx \
  --ffmpeg-dir bin
```

The dashboard package page also has a voice provider selector. Choose `Piper` and
paste the `.onnx` model path. If Piper is not installed, the job will fail with a
clear setup message and the macOS `say` provider remains available for local
review renders.

### Higher Quality: XTTS-v2

Use XTTS-v2 when you have a clean female Hindi/Hinglish reference voice and want a
consistent narrator sound. Update `config/tools.yaml` after installation.

Expected output per package:

```text
scene_01.wav
scene_02.wav
...
```

## Image Generation

Use ComfyUI for production backgrounds. The generated `image_prompts.md` file
is still useful for review, but the CLI can now submit a real ComfyUI API
workflow and download `images/scene_XX.png` outputs directly.

The pipeline now has an image provider command:

```bash
PYTHONPATH=src python3 -m horror_factory.cli images outputs/rajasthan-ki-2-dayan --provider storyboard
PYTHONPATH=src python3 -m horror_factory.cli images outputs/rajasthan-ki-2-dayan --provider comfyui --workflow workflows/sd15_text_to_image_api.json
```

`storyboard` writes local placeholder PNG/SVG assets. `comfyui` checks for a
local ComfyUI API at `http://127.0.0.1:8188`. If ComfyUI is not running, the
command can fall back to storyboard images unless `--no-fallback` is passed.

This workspace currently has ComfyUI cloned under:

```text
external/ComfyUI
```

It uses an isolated Python 3.11 environment at `external/ComfyUI/.venv` and a
launcher at:

```bash
bin/comfyui-cpu
```

The API health check has been verified at:

```text
http://127.0.0.1:8188/system_stats
```

Check the local install, workflow, checkpoint, and API:

```bash
PYTHONPATH=src python3 -m horror_factory.cli comfyui-check
```

The check also verifies that the ComfyUI venv can import Torch. If Torch or
Python packages appear to hang because uv installed cache-linked sparse files,
repair the venv with copied fresh wheels. For a narrow Torch repair:

```bash
uv pip install --python external/ComfyUI/.venv/bin/python --reinstall --no-cache --link-mode=copy tqdm torch torchvision torchaudio
```

For a full ComfyUI dependency repair:

```bash
uv pip install --python external/ComfyUI/.venv/bin/python --reinstall --no-cache --link-mode=copy -r external/ComfyUI/requirements.txt
```

The real API workflow path is:

```text
workflows/sd15_text_to_image_api.json
```

It uses this checkpoint:

```text
external/ComfyUI/models/checkpoints/v1-5-pruned-emaonly-fp16.safetensors
```

For a strict smoke test that refuses storyboard fallback, run one scene first:

```bash
PYTHONPATH=src python3 -m horror_factory.cli images outputs/rajasthan-ki-2-dayan --provider comfyui --workflow workflows/sd15_text_to_image_api.json --no-fallback --limit 1
```

On an 8 GB CPU-only Mac, ComfyUI may take a long time to import and bind to
`127.0.0.1:8188`; if `comfyui-check` reports the API as missing, the installed
files are present but the server is not ready yet.
After the copied-wheel repair above, this workspace successfully started the
ComfyUI API and completed a strict one-scene SD1.5 render. CPU sampling was very
slow: 6 steps at 512x768 took roughly 10 minutes before VAE decode/save.

Expected output per package:

```text
images/scene_01.png
images/scene_02.png
...
```

The current SVG storyboards are placeholders for review, not final cinematic images.

## Talking Face / Lip Sync

Recommended test order:

1. SadTalker or Wav2Lip for a quick baseline
2. LivePortrait for better expression and head movement
3. MuseTalk for lip-sync experiments

Expected package inputs:

```text
avatar.png
narration/scene_01.wav
```

Expected package outputs:

```text
lipsync/host_scene_01.mp4
lipsync/host_scene_02.mp4
...
```

Write the exact per-scene commands without executing the external tool:

```bash
PYTHONPATH=src python3 -m horror_factory.cli host-assets outputs/rajasthan-ki-2-dayan
PYTHONPATH=src python3 -m horror_factory.cli host-import outputs/rajasthan-ki-2-dayan /path/to/self-owned-host-portrait.png
PYTHONPATH=src python3 -m horror_factory.cli host-check outputs/rajasthan-ki-2-dayan
PYTHONPATH=src python3 -m horror_factory.cli lipsync-check
PYTHONPATH=src python3 -m horror_factory.cli lipsync outputs/rajasthan-ki-2-dayan --limit 1
```

Execute once LivePortrait, SadTalker, MuseTalk, or another compatible local
tool is installed and `config/tools.yaml` points to its command:

```bash
PYTHONPATH=src python3 -m horror_factory.cli lipsync outputs/rajasthan-ki-2-dayan --execute --limit 1 --timeout-seconds 600 --validate-face
```

Execute mode checks for the avatar image and scene WAV before launching the
external command, then verifies that the expected MP4 output was created.
Use `--validate-face` to run a fast local face check first; this catches simple
placeholder portraits that LivePortrait cannot crop.
Use `host-import` after generating or selecting a self-owned portrait. It copies
the portrait to `avatar.png`, preserves the generated placeholder as
`avatar_placeholder.png`, validates face detectability, and writes
`avatar_source.md`.
This workspace has LivePortrait installed at `external/LivePortrait` with a
launcher at `bin/liveportrait`. The default LivePortrait command uses the
bundled driving video `external/LivePortrait/assets/examples/driving/d0.mp4`.
LivePortrait requires a real detectable human face; the simple generated
placeholder portrait is useful for planning but may fail face detection.

## Full-Body Presenter Handoff

Keep this phase separate from the validated talking-head workflow. Generate
full-body presenter prompts and a shot list only after the content format, voice,
and host identity are working:

```bash
PYTHONPATH=src python3 -m horror_factory.cli presenter-assets outputs/rajasthan-ki-2-dayan
```

This writes `presenter_prompts.json`, `presenter_handoff.md`, and
`presenter_shotlist.csv`. Readiness reports these as `presenter optional`.

## Check Readiness

Run:

```bash
PYTHONPATH=src python3 -m horror_factory.cli readiness outputs/rajasthan-ki-2-dayan --write
```

## Check AI Production Gate

Use readiness for basic render assets. Use the production gate when deciding if a
package is ready for high-quality AI production rather than a placeholder review
render:

```bash
PYTHONPATH=src python3 -m horror_factory.cli production-gate outputs/rajasthan-ki-2-dayan --write
```

This writes `production_gate.md` and checks the required production signals:
Piper/voice provider evidence, ComfyUI-generated scene PNGs, imported host
portrait provenance, LivePortrait setup, final video, and publish bundle.
Full-body presenter assets are tracked as an optional future-quality phase.

Readiness now includes optional production-quality checks for host face
detectability, `avatar_source.md` provenance from `host-import`, LivePortrait
configuration, and ComfyUI availability. These do not block placeholder MP4
renders, but they should be green before production lip-sync/image publishing.

After FFmpeg is installed, generate a package render script:

```bash
PYTHONPATH=src python3 -m horror_factory.cli export-render outputs/rajasthan-ki-2-dayan
```

For all pilot packages:

```bash
PYTHONPATH=src python3 -m horror_factory.cli readiness outputs/pilot --write
```
