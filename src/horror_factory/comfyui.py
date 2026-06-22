from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from urllib import request

from .images import DEFAULT_COMFYUI_URL


@dataclass(frozen=True)
class ComfyUICheck:
    name: str
    ok: bool
    detail: str


def check_comfyui_setup(
    url: str = DEFAULT_COMFYUI_URL,
    workflow: str | Path | None = None,
    checkpoint: str = "v1-5-pruned-emaonly-fp16.safetensors",
    comfyui_root: str | Path = Path("external/ComfyUI"),
    timeout: int = 5,
    runtime_timeout: int = 30,
) -> list[ComfyUICheck]:
    root = Path(comfyui_root)
    checks = [
        _check_path("ComfyUI root", root),
        _check_path("ComfyUI venv", root / ".venv" / "bin" / "python"),
        _check_path("checkpoint", root / "models" / "checkpoints" / checkpoint),
    ]
    checks.append(_check_torch_runtime(root, runtime_timeout))
    if workflow is not None:
        checks.append(_check_workflow(Path(workflow), checkpoint))
    checks.append(_check_api(url, timeout))
    checks.append(_check_api_checkpoints(url, checkpoint, timeout))
    return checks


def format_comfyui_checks(checks: list[ComfyUICheck]) -> str:
    lines = ["# ComfyUI diagnostics", ""]
    for check in checks:
        status = "OK" if check.ok else "MISSING"
        lines.append(f"- {check.name}: {status} - {check.detail}")
    return "\n".join(lines)


def _check_path(name: str, path: Path) -> ComfyUICheck:
    if path.exists():
        detail = str(path)
        if path.is_file():
            detail = f"{path} ({_format_size(path.stat().st_size)})"
        return ComfyUICheck(name, True, detail)
    return ComfyUICheck(name, False, f"not found: {path}")


def _check_workflow(path: Path, checkpoint: str) -> ComfyUICheck:
    if not path.exists():
        return ComfyUICheck("workflow", False, f"not found: {path}")
    try:
        workflow = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return ComfyUICheck("workflow", False, f"invalid JSON: {exc}")

    class_types = {node.get("class_type") for node in workflow.values() if isinstance(node, dict)}
    required = {"CheckpointLoaderSimple", "CLIPTextEncode", "KSampler", "VAEDecode", "SaveImage"}
    missing = sorted(required - class_types)
    if missing:
        return ComfyUICheck("workflow", False, f"missing nodes: {', '.join(missing)}")

    configured = [
        node.get("inputs", {}).get("ckpt_name")
        for node in workflow.values()
        if isinstance(node, dict) and node.get("class_type") == "CheckpointLoaderSimple"
    ]
    if checkpoint not in configured:
        return ComfyUICheck("workflow", False, f"checkpoint mismatch: {configured}")
    return ComfyUICheck("workflow", True, str(path))


def _check_torch_runtime(root: Path, timeout: int) -> ComfyUICheck:
    python = root / ".venv" / "bin" / "python"
    if not python.exists():
        return ComfyUICheck("torch runtime", False, f"python not found: {python}")
    script = (
        "import time\n"
        "start=time.time()\n"
        "import torch\n"
        "print(f'torch {torch.__version__}; mps={torch.backends.mps.is_available()}; elapsed={time.time()-start:.2f}s')\n"
    )
    try:
        result = subprocess.run(
            [str(python), "-c", script],
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return ComfyUICheck("torch runtime", False, f"torch import timed out after {timeout}s")
    if result.returncode == 0:
        return ComfyUICheck("torch runtime", True, result.stdout.strip())
    detail = (result.stderr or result.stdout).strip()
    return ComfyUICheck("torch runtime", False, detail or f"exited with {result.returncode}")


def _check_api(url: str, timeout: int) -> ComfyUICheck:
    endpoint = f"{url.rstrip('/')}/system_stats"
    try:
        with request.urlopen(endpoint, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        version = data.get("system", {}).get("comfyui_version", "unknown")
        return ComfyUICheck("api", True, f"{url.rstrip('/')} ComfyUI {version}")
    except Exception as exc:  # pragma: no cover - local runtime dependent
        return ComfyUICheck("api", False, str(exc))


def _check_api_checkpoints(url: str, checkpoint: str, timeout: int) -> ComfyUICheck:
    endpoint = f"{url.rstrip('/')}/object_info/CheckpointLoaderSimple"
    try:
        with request.urlopen(endpoint, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        names = (
            data.get("CheckpointLoaderSimple", {})
            .get("input", {})
            .get("required", {})
            .get("ckpt_name", [[]])[0]
        )
        if checkpoint in names:
            return ComfyUICheck("api checkpoint", True, checkpoint)
        return ComfyUICheck("api checkpoint", False, f"{checkpoint} not listed by API")
    except Exception as exc:  # pragma: no cover - local runtime dependent
        return ComfyUICheck("api checkpoint", False, str(exc))


def _format_size(size: int) -> str:
    value = float(size)
    for unit in ["B", "KB", "MB", "GB"]:
        if value < 1024 or unit == "GB":
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"
