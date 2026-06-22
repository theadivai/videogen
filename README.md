# Horror Narrator Factory

A self-owned starter system for producing Hindi/Hinglish AI horror narrator videos.

This repository starts with a local-first MVP pipeline. It does not depend on paid
SaaS tools. The current CLI turns a story brief into a structured production folder:

- script draft
- scene plan
- image prompts
- narration chunks
- caption file
- render manifest
- optional FFmpeg command template

Heavy AI tools such as Ollama, XTTS-v2, ComfyUI, LivePortrait, MuseTalk, SadTalker,
Whisper, and FFmpeg can be connected module by module.

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
horror-factory create --topic "Rajasthan ki 2 dayan" --language "Hindi/Hinglish" --duration-minutes 5
```

Outputs are written to `outputs/<project-slug>/`.

Print the next-step local tool commands for a generated package:

```bash
PYTHONPATH=src python3 -m horror_factory.cli commands outputs/rajasthan-ki-2-dayan
```

Create the first 10 pilot packages and a metrics tracker:

```bash
PYTHONPATH=src python3 -m horror_factory.cli pilot-batch
```

Generate dependency-free storyboard images and a browser preview for any package:

```bash
PYTHONPATH=src python3 -m horror_factory.cli storyboard outputs/rajasthan-ki-2-dayan
```

Generate storyboards for the whole pilot batch:

```bash
PYTHONPATH=src python3 -m horror_factory.cli storyboards outputs/pilot
```

Generate scene images through the provider interface:

```bash
PYTHONPATH=src python3 -m horror_factory.cli images outputs/rajasthan-ki-2-dayan --provider storyboard
bin/comfyui-cpu
PYTHONPATH=src python3 -m horror_factory.cli comfyui-check
PYTHONPATH=src python3 -m horror_factory.cli images outputs/rajasthan-ki-2-dayan --provider comfyui --workflow workflows/sd15_text_to_image_api.json --no-fallback --limit 1
```

Check whether a package has the assets and local tools needed for final rendering:

```bash
PYTHONPATH=src python3 -m horror_factory.cli readiness outputs/rajasthan-ki-2-dayan --write
```

Generate local placeholder voice, music, and avatar assets for pipeline testing:

```bash
PYTHONPATH=src python3 -m horror_factory.cli placeholders outputs/rajasthan-ki-2-dayan
```

Export FFmpeg render scripts and a browser playback page:

```bash
PYTHONPATH=src python3 -m horror_factory.cli export-render outputs/rajasthan-ki-2-dayan
```

Render a package with the local FFmpeg wrapper:

```bash
PYTHONPATH=src python3 -m horror_factory.cli render outputs/rajasthan-ki-2-dayan
PYTHONPATH=src python3 -m horror_factory.cli render outputs/rajasthan-ki-2-dayan --captions
```

Dry-run the pilot batch or render only the first package:

```bash
PYTHONPATH=src python3 -m horror_factory.cli render outputs/pilot --dry-run
PYTHONPATH=src python3 -m horror_factory.cli render outputs/pilot --limit 1
```

Create thumbnail and upload metadata:

```bash
PYTHONPATH=src python3 -m horror_factory.cli package outputs/rajasthan-ki-2-dayan
```

Create an upload-ready local publish bundle zip:

```bash
PYTHONPATH=src python3 -m horror_factory.cli publish-bundle outputs/rajasthan-ki-2-dayan
```

Generate a pilot insights report from the metrics CSV:

```bash
PYTHONPATH=src python3 -m horror_factory.cli insights
```

Generate the next topic slate from pilot metrics:

```bash
PYTHONPATH=src python3 -m horror_factory.cli next-slate
PYTHONPATH=src python3 -m horror_factory.cli pilot-batch --topics outputs/pilot/next_topics.txt --output-root outputs/pilot-next
PYTHONPATH=src python3 -m horror_factory.cli pilot-batch --topics outputs/pilot/next_topics.txt --output-root outputs/pilot-next --limit 3
PYTHONPATH=src python3 -m horror_factory.cli prepare-batch outputs/pilot-next
PYTHONPATH=src python3 -m horror_factory.cli render outputs/pilot-next --limit 1
PYTHONPATH=src python3 -m horror_factory.cli publish-bundle outputs/pilot-next
```

Generate local spoken narration with macOS `say` or Piper:

```bash
PYTHONPATH=src python3 -m horror_factory.cli voice outputs/rajasthan-ki-2-dayan --voice Aman
PYTHONPATH=src python3 -m horror_factory.cli voice outputs/rajasthan-ki-2-dayan --provider piper --piper-model models/voices/hi_IN-rohan-medium.onnx --ffmpeg-dir bin
```

Write or execute LivePortrait/SadTalker-style lip-sync commands:

```bash
PYTHONPATH=src python3 -m horror_factory.cli host-assets outputs/rajasthan-ki-2-dayan
PYTHONPATH=src python3 -m horror_factory.cli host-import outputs/rajasthan-ki-2-dayan /path/to/self-owned-host-portrait.png
PYTHONPATH=src python3 -m horror_factory.cli host-check outputs/rajasthan-ki-2-dayan
PYTHONPATH=src python3 -m horror_factory.cli lipsync-check
PYTHONPATH=src python3 -m horror_factory.cli lipsync outputs/rajasthan-ki-2-dayan --limit 1
PYTHONPATH=src python3 -m horror_factory.cli lipsync outputs/rajasthan-ki-2-dayan --execute --limit 1 --timeout-seconds 600 --validate-face
PYTHONPATH=src python3 -m horror_factory.cli presenter-assets outputs/rajasthan-ki-2-dayan
```

Run the local dashboard:

```bash
PYTHONPATH=src python3 -m horror_factory.cli dashboard
```

Open `http://127.0.0.1:8000`.

The dashboard can create new stories, refresh upload packaging, build publish
bundles, and render MP4s through local form actions. It also includes a pilot metrics page with performance insights at
`http://127.0.0.1:8000/metrics` and a local job queue page at
`http://127.0.0.1:8000/jobs`.

## MVP Flow

```text
Story brief
  -> Script generator
  -> Scene planner
  -> Prompt generator
  -> Caption generator
  -> Render manifest
```

## Next Integration Points

- Script: Ollama with Qwen/Llama
- Voice: XTTS-v2, Coqui TTS, or Piper
- Images: ComfyUI with SDXL or Flux
- Talking face: LivePortrait, SadTalker, MuseTalk, or Wav2Lip
- Captions: Whisper or faster-whisper
- Render: FFmpeg or MoviePy

See [docs/local-tool-setup.md](docs/local-tool-setup.md) for the local tools still
needed for final MP4 rendering.

## Project Layout

```text
src/horror_factory/
  assets.py       Dependency-free storyboard and preview generation
  cli.py          CLI entrypoint
  dashboard.py    Local FastAPI dashboard
  export.py       FFmpeg render script and playback export
  images.py       Storyboard/ComfyUI image provider handoff
  metrics.py      Pilot metrics tracking and insights
  models.py       Production data models
  package.py      Thumbnail and upload metadata packaging
  publish.py      Local upload-ready publish bundle export
  pipeline.py     End-to-end orchestration
  placeholders.py Local placeholder voice/music/avatar generation
  prepare.py      Batch preparation orchestration
  readiness.py    Package/tool readiness checks
  render.py       Local render runner
  slate.py        Next topic slate generation from pilot signals
  script.py       Local horror script drafting
  scenes.py       Scene planning and prompt generation
  captions.py     SRT generation
  renderer.py     Render manifest and FFmpeg template
  tools.py        Local AI tool command adapter
config/
  narrator.yaml   Default narrator profile
  tools.yaml      Dry-run commands for voice, image, lip-sync, and render tools
  pilot_topics.txt  First 10 validation topics
docs/
  local-tool-setup.md  FFmpeg, voice, image, and lip-sync setup notes
  pilot-runbook.md  Manual/semi-automated first-10-videos checklist
```
