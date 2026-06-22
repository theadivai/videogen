# Pilot Production Runbook

Use this checklist to produce the first 10 semi-automated horror videos before
investing time in a full dashboard or full-body human realism.

## 1. Create A Story Package

```bash
PYTHONPATH=src python3 -m horror_factory.cli create \
  --topic "Rajasthan ki 2 dayan" \
  --language "Hindi/Hinglish" \
  --duration-minutes 5
```

Review:

- `script.md`
- `image_prompts.md`
- `captions.srt`
- `render_manifest.json`

To create all 10 validation packages at once:

```bash
PYTHONPATH=src python3 -m horror_factory.cli pilot-batch
```

This writes packages under `outputs/pilot/` and creates
`outputs/pilot/pilot_metrics.csv`.

Generate reviewable storyboard previews for every pilot package:

```bash
PYTHONPATH=src python3 -m horror_factory.cli storyboards outputs/pilot
```

Check which pilot packages are ready for rendering and which assets/tools are missing:

```bash
PYTHONPATH=src python3 -m horror_factory.cli readiness outputs/pilot --write
```

For pipeline testing before real AI media tools are installed, generate placeholder
voice, music, and avatar assets:

```bash
PYTHONPATH=src python3 -m horror_factory.cli placeholders outputs/pilot
```

Render one pilot package first:

```bash
PYTHONPATH=src python3 -m horror_factory.cli render outputs/pilot --limit 1
```

Create thumbnails and upload metadata for the pilot batch:

```bash
PYTHONPATH=src python3 -m horror_factory.cli package outputs/pilot
```

## 2. Generate Voice

Start with dry-run commands:

```bash
PYTHONPATH=src python3 -m horror_factory.cli commands outputs/rajasthan-ki-2-dayan
```

Then set `voice.provider` in `config/tools.yaml` to your real local tool once it
is installed. Good first choices:

- Piper for fastest setup
- XTTS-v2 for cloned/emotional voice
- Coqui TTS if XTTS-v2 is already working on your machine

## 3. Generate Backgrounds

Use the prompts from `image_prompts.md` in ComfyUI with SDXL or Flux.

Keep the first videos simple:

- 9:16 vertical images
- strong moonlight and fog
- close-up host shot every 3-4 scenes
- story visuals in between

## 4. Generate Talking Face

Start with one fixed narrator portrait. Test in this order:

1. SadTalker or Wav2Lip for a quick baseline
2. LivePortrait for better expression and head movement
3. MuseTalk for improved lip-sync experiments

## 5. Compose Final Video

Use FFmpeg first. Add MoviePy only when you need richer timing logic.

Minimum final video ingredients:

- voice narration
- background images or clips
- host talking face clips
- captions
- low drone music
- 3-5 sound effects

## 6. Measure The Channel

Publish 10 videos before building a larger app.

Track:

- title and topic
- thumbnail concept
- average view duration
- retention drop-off timestamp
- click-through rate
- comments mentioning voice, narrator, or story
- whether host shots or story visuals retain better

## Decision Rule

Do not start full-body presenter work until at least one format shows promising
retention. Upgrade the winning format, not the imagined one.
