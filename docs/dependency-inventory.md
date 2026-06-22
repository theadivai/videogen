# Local Dependency Inventory

This repository contains the reproducible project code, configuration, docs,
workflows, templates, and small sample outputs.

The following large local-only dependencies were installed during development
and are intentionally excluded from Git because GitHub rejects normal Git blobs
over 100 MB and these files should be restored through setup commands instead:

- `external/ComfyUI/.venv/`
- `external/ComfyUI/models/checkpoints/v1-5-pruned-emaonly-fp16.safetensors`
- `external/LivePortrait/.venv/`
- `external/LivePortrait/pretrained_weights/`
- `models/voices/hi_IN-rohan-medium.onnx`

Small wrappers/configs remain in the repository:

- `bin/comfyui`
- `bin/comfyui-cpu`
- `bin/liveportrait`
- `bin/piper`
- `config/tools.yaml`
- `docs/local-tool-setup.md`
- `workflows/sd15_text_to_image_api.json`

To restore a production machine, follow `docs/local-tool-setup.md`, then run
the CLI diagnostics:

```bash
PYTHONPATH=src python3 -m horror_factory.cli comfyui-check
PYTHONPATH=src python3 -m horror_factory.cli lipsync-check
```
