from __future__ import annotations

import json
import os
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader, select_autoescape

from .gates import write_production_gate
from .host import generate_host_assets, import_host_avatar
from .images import generate_project_images
from .jobs import JobStore
from .lipsync import run_lipsync
from .metrics import metric_insights, metric_summary, read_metrics, update_metric_row, write_insights_report
from .package import package_project
from .pilot import create_pilot_batch
from .pipeline import run_pipeline
from .models import StoryBrief
from .prepare import prepare_batch
from .presenter import generate_presenter_assets
from .publish import create_publish_bundle, create_publish_bundles
from .readiness import check_project
from .render import render_project, render_root
from .slate import generate_next_slate
from .voice import synthesize_project_voice


ROOT = Path.cwd()
OUTPUTS = ROOT / "outputs"
TEMPLATES = ROOT / "templates"
LOCAL_BIN = ROOT / "bin"
PILOT_METRICS = OUTPUTS / "pilot" / "pilot_metrics.csv"
NEXT_TOPICS = OUTPUTS / "pilot" / "next_topics.txt"
NEXT_BATCH = OUTPUTS / "pilot-next"
JOBS = JobStore(ROOT / "data" / "jobs.sqlite3")
JOBS.mark_interrupted_running_jobs()

if LOCAL_BIN.exists():
    os.environ["PATH"] = f"{LOCAL_BIN}:{os.environ.get('PATH', '')}"

app = FastAPI(title="Horror Narrator Factory")
app.mount("/outputs", StaticFiles(directory=OUTPUTS), name="outputs")

templates = Environment(
    loader=FileSystemLoader(TEMPLATES),
    autoescape=select_autoescape(["html", "xml"]),
)


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    packages = list_packages()
    return templates.get_template("index.html").render(packages=packages)


@app.post("/create")
def create_story(
    topic: str = Form(...),
    language: str = Form("Hindi/Hinglish"),
    duration_minutes: int = Form(5),
    narrator_style: str = Form("emotional female horror storyteller"),
) -> RedirectResponse:
    brief = StoryBrief(
        topic=topic,
        language=language,
        duration_minutes=duration_minutes,
        narrator_style=narrator_style,
    )
    plan = run_pipeline(brief, ROOT / "config/narrator.yaml", OUTPUTS)
    package_project(plan.output_dir)
    return RedirectResponse(url=f"/packages/{plan.output_dir.relative_to(OUTPUTS)}", status_code=303)


@app.get("/packages/{package_path:path}", response_class=HTMLResponse)
def package_detail(package_path: str) -> str:
    project_dir = _project_dir(package_path)
    manifest = _manifest(project_dir)
    readiness = check_project(project_dir)
    files = _package_files(project_dir)
    return templates.get_template("package.html").render(
        package=package_summary(project_dir),
        manifest=manifest,
        readiness=readiness,
        files=files,
        active_jobs=JOBS.active_for_package(package_path),
        jobs=JOBS.list(8),
    )


@app.get("/jobs", response_class=HTMLResponse)
def jobs_page() -> str:
    return templates.get_template("jobs.html").render(jobs=JOBS.list(100))


@app.get("/metrics", response_class=HTMLResponse)
def metrics_page() -> str:
    rows = read_metrics(PILOT_METRICS)
    return templates.get_template("metrics.html").render(
        rows=rows,
        summary=metric_summary(rows),
        insights=metric_insights(rows),
        next_topics=_read_next_topics(),
    )


@app.post("/metrics/insights")
def metrics_insights_generate() -> RedirectResponse:
    write_insights_report(PILOT_METRICS)
    return RedirectResponse(url="/metrics", status_code=303)


@app.post("/metrics/next-slate")
def metrics_next_slate_generate() -> RedirectResponse:
    generate_next_slate(PILOT_METRICS, NEXT_TOPICS)
    return RedirectResponse(url="/metrics", status_code=303)


@app.post("/metrics/next-batch")
def metrics_next_batch_generate(limit: int = Form(3)) -> RedirectResponse:
    if not NEXT_TOPICS.exists():
        generate_next_slate(PILOT_METRICS, NEXT_TOPICS)
    create_pilot_batch(
        topics_path=NEXT_TOPICS,
        config_path=ROOT / "config/narrator.yaml",
        output_root=NEXT_BATCH,
        language="Hindi/Hinglish",
        duration_minutes=5,
        narrator_style="emotional female horror storyteller",
        limit=limit,
    )
    return RedirectResponse(url="/metrics", status_code=303)


@app.post("/metrics/prepare-next-batch")
def metrics_prepare_next_batch(limit: int = Form(3)) -> RedirectResponse:
    prepare_batch(NEXT_BATCH, limit=limit)
    return RedirectResponse(url="/metrics", status_code=303)


@app.post("/metrics/render-next-batch")
def metrics_render_next_batch(limit: int = Form(1), captions: bool = Form(False)) -> RedirectResponse:
    payload = {"batch_path": str(NEXT_BATCH), "limit": limit, "captions": captions}
    job_id, created = JOBS.create_unique("render_batch", payload, ("batch_path", "limit", "captions"))
    if created:
        JOBS.run_async(job_id, _run_render_batch_job)
    return RedirectResponse(url="/metrics", status_code=303)


@app.post("/metrics/publish-next-batch")
def metrics_publish_next_batch() -> RedirectResponse:
    create_publish_bundles(NEXT_BATCH)
    return RedirectResponse(url="/metrics", status_code=303)


@app.post("/metrics/{topic}")
def metrics_update(
    topic: str,
    title: str = Form(""),
    thumbnail_concept: str = Form(""),
    publish_date: str = Form(""),
    views: str = Form(""),
    ctr_percent: str = Form(""),
    average_view_duration_seconds: str = Form(""),
    retention_30s_percent: str = Form(""),
    retention_50_percent_timestamp: str = Form(""),
    comments_signal: str = Form(""),
    winning_notes: str = Form(""),
) -> RedirectResponse:
    updated = update_metric_row(
        PILOT_METRICS,
        topic,
        {
            "title": title,
            "thumbnail_concept": thumbnail_concept,
            "publish_date": publish_date,
            "views": views,
            "ctr_percent": ctr_percent,
            "average_view_duration_seconds": average_view_duration_seconds,
            "retention_30s_percent": retention_30s_percent,
            "retention_50_percent_timestamp": retention_50_percent_timestamp,
            "comments_signal": comments_signal,
            "winning_notes": winning_notes,
        },
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Metric row not found")
    return RedirectResponse(url="/metrics", status_code=303)


@app.get("/api/packages")
def api_packages() -> list[dict]:
    return list_packages()


@app.get("/api/metrics")
def api_metrics() -> dict:
    rows = read_metrics(PILOT_METRICS)
    return {"summary": metric_summary(rows), "rows": rows}


@app.get("/api/insights")
def api_insights() -> dict:
    rows = read_metrics(PILOT_METRICS)
    return metric_insights(rows)


@app.get("/api/next-slate")
def api_next_slate() -> dict:
    topics = _read_next_topics()
    return {"path": str(NEXT_TOPICS), "topics": topics}


@app.get("/api/next-batch")
def api_next_batch() -> dict:
    metrics_path = NEXT_BATCH / "pilot_metrics.csv"
    return {
        "path": str(NEXT_BATCH),
        "packages": [package_summary(path.parent) for path in sorted(NEXT_BATCH.glob("*/render_manifest.json"))],
        "metrics": read_metrics(metrics_path),
    }


@app.post("/api/next-batch/prepare")
def api_prepare_next_batch(limit: int = Form(3)) -> dict:
    return {"prepared": prepare_batch(NEXT_BATCH, limit=limit)}


@app.post("/api/next-batch/render")
def api_render_next_batch(limit: int = Form(1), captions: bool = Form(False)) -> dict:
    payload = {"batch_path": str(NEXT_BATCH), "limit": limit, "captions": captions}
    job_id, created = JOBS.create_unique("render_batch", payload, ("batch_path", "limit", "captions"))
    if created:
        JOBS.run_async(job_id, _run_render_batch_job)
    return {"job_id": job_id, "created": created}


@app.post("/api/next-batch/publish")
def api_publish_next_batch() -> dict:
    bundles = create_publish_bundles(NEXT_BATCH)
    return {"bundles": [str(bundle) for bundle in bundles]}


@app.get("/api/jobs")
def api_jobs() -> list[dict]:
    return JOBS.list(100)


@app.get("/api/packages/{package_path:path}")
def api_package(package_path: str) -> dict:
    project_dir = _project_dir(package_path)
    return {
        "summary": package_summary(project_dir),
        "manifest": _manifest(project_dir),
        "readiness": [result.__dict__ for result in check_project(project_dir)],
        "files": _package_files(project_dir),
    }


@app.post("/api/packages/{package_path:path}/package")
def api_package_generate(package_path: str) -> dict:
    project_dir = _project_dir(package_path)
    written = package_project(project_dir)
    return {"written": [str(path.relative_to(ROOT)) for path in written]}


@app.post("/packages/{package_path:path}/package")
def package_generate(package_path: str) -> RedirectResponse:
    project_dir = _project_dir(package_path)
    package_project(project_dir)
    return RedirectResponse(url=f"/packages/{package_path}", status_code=303)


@app.post("/packages/{package_path:path}/publish-bundle")
def package_publish_bundle(package_path: str) -> RedirectResponse:
    project_dir = _project_dir(package_path)
    create_publish_bundle(project_dir)
    return RedirectResponse(url=f"/packages/{package_path}", status_code=303)


@app.post("/packages/{package_path:path}/production-gate")
def package_production_gate(package_path: str) -> RedirectResponse:
    project_dir = _project_dir(package_path)
    write_production_gate(project_dir)
    return RedirectResponse(url=f"/packages/{package_path}", status_code=303)


@app.post("/packages/{package_path:path}/images")
def package_images(
    package_path: str,
    provider: str = Form("storyboard"),
    limit: int = Form(1),
    missing_only: bool = Form(True),
) -> RedirectResponse:
    payload = {
        "package_path": package_path,
        "provider": provider,
        "limit": limit,
        "missing_only": missing_only,
    }
    job_id, created = JOBS.create_unique(
        "images",
        payload,
        ("package_path", "provider", "limit", "missing_only"),
    )
    if created:
        JOBS.run_async(job_id, _run_images_job)
    return RedirectResponse(url=f"/packages/{package_path}", status_code=303)


@app.post("/packages/{package_path:path}/render")
def package_render(package_path: str, captions: bool = Form(False)) -> RedirectResponse:
    project_dir = _project_dir(package_path)
    job_id, created = JOBS.create_unique(
        "render",
        {"package_path": package_path, "captions": captions},
        ("package_path", "captions"),
    )
    if created:
        JOBS.run_async(job_id, _run_render_job)
    return RedirectResponse(url=f"/packages/{package_path}", status_code=303)


@app.post("/packages/{package_path:path}/voice")
def package_voice(
    package_path: str,
    provider: str = Form("say"),
    voice: str = Form("Aman"),
    rate: int = Form(150),
    piper_model: str = Form(""),
) -> RedirectResponse:
    project_dir = _project_dir(package_path)
    payload = {
        "package_path": package_path,
        "provider": provider,
        "voice": voice,
        "rate": rate,
        "piper_model": piper_model,
    }
    job_id, created = JOBS.create_unique(
        "voice",
        payload,
        ("package_path", "provider", "voice", "rate", "piper_model"),
    )
    if created:
        JOBS.run_async(job_id, _run_voice_job)
    return RedirectResponse(url=f"/packages/{package_path}", status_code=303)


@app.post("/packages/{package_path:path}/host-assets")
def package_host_assets(package_path: str) -> RedirectResponse:
    project_dir = _project_dir(package_path)
    generate_host_assets(project_dir)
    return RedirectResponse(url=f"/packages/{package_path}", status_code=303)


@app.post("/packages/{package_path:path}/host-import")
def package_host_import(
    package_path: str,
    source_image: str = Form(...),
    validate_face: bool = Form(True),
) -> RedirectResponse:
    project_dir = _project_dir(package_path)
    import_host_avatar(project_dir, Path(source_image), validate=validate_face)
    return RedirectResponse(url=f"/packages/{package_path}", status_code=303)


@app.post("/packages/{package_path:path}/lipsync")
def package_lipsync(
    package_path: str,
    execute: bool = Form(False),
    validate_face: bool = Form(True),
    timeout_seconds: int = Form(600),
    limit: int = Form(1),
) -> RedirectResponse:
    project_dir = _project_dir(package_path)
    if not execute:
        run_lipsync(project_dir, dry_run=True, limit=limit, missing_only=True)
        return RedirectResponse(url=f"/packages/{package_path}", status_code=303)

    payload = {
        "package_path": package_path,
        "validate_face": validate_face,
        "timeout_seconds": timeout_seconds,
        "limit": limit,
        "missing_only": True,
    }
    job_id, created = JOBS.create_unique(
        "lipsync",
        payload,
        ("package_path", "validate_face", "timeout_seconds", "limit", "missing_only"),
    )
    if created:
        JOBS.run_async(job_id, _run_lipsync_job)
    return RedirectResponse(url=f"/packages/{package_path}", status_code=303)


@app.post("/packages/{package_path:path}/presenter-assets")
def package_presenter_assets(package_path: str) -> RedirectResponse:
    project_dir = _project_dir(package_path)
    generate_presenter_assets(project_dir)
    return RedirectResponse(url=f"/packages/{package_path}", status_code=303)


@app.get("/download/{package_path:path}")
def download_file(package_path: str) -> FileResponse:
    path = (OUTPUTS / package_path).resolve()
    if not path.is_file() or OUTPUTS.resolve() not in path.parents:
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path)


def list_packages() -> list[dict]:
    return [package_summary(path.parent) for path in sorted(OUTPUTS.glob("**/render_manifest.json"))]


def package_summary(project_dir: Path) -> dict:
    manifest = _manifest(project_dir)
    rel = project_dir.relative_to(OUTPUTS)
    final_path = project_dir / "final.mp4"
    thumbnail_path = project_dir / "thumbnail.png"
    readiness = check_project(project_dir)
    blocking = [item for item in readiness if not item.ok and not item.name.endswith("optional")]
    return {
        "path": str(rel),
        "topic": manifest["topic"],
        "duration_minutes": manifest["duration_minutes"],
        "scenes": len(manifest["scenes"]),
        "final_mp4": final_path.exists(),
        "thumbnail": thumbnail_path.exists(),
        "thumbnail_url": f"/outputs/{rel}/thumbnail.png" if thumbnail_path.exists() else "",
        "final_url": f"/outputs/{rel}/final.mp4" if final_path.exists() else "",
        "ready": not blocking,
    }


def _manifest(project_dir: Path) -> dict:
    manifest_path = project_dir / "render_manifest.json"
    if not manifest_path.exists():
        raise HTTPException(status_code=404, detail="Package not found")
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def _project_dir(package_path: str) -> Path:
    project_dir = (OUTPUTS / package_path).resolve()
    if not (project_dir / "render_manifest.json").exists() or OUTPUTS.resolve() not in project_dir.parents:
        raise HTTPException(status_code=404, detail="Package not found")
    return project_dir


def _package_files(project_dir: Path) -> list[dict]:
    names = [
        "final.mp4",
        "final_captioned.mp4",
        "final_host.mp4",
        "thumbnail.png",
        "upload_metadata.md",
        "quality_checklist.md",
        "publish_bundle.zip",
        "script.md",
        "captions.srt",
        "preview.html",
        "playback.html",
        "render_host.sh",
        "host_video_list.txt",
        "readiness.md",
        "production_gate.md",
        "voice_synthesis.md",
        "host_identity.md",
        "host_identity.json",
        "host_expression_prompts.json",
        "avatar.png",
        "avatar_placeholder.png",
        "avatar_source.md",
        "lipsync_commands.md",
        "lipsync_status.md",
        "lipsync_generation.md",
        "presenter_prompts.json",
        "presenter_handoff.md",
        "presenter_shotlist.csv",
        "render_manifest.json",
    ]
    files = []
    rel_dir = project_dir.relative_to(OUTPUTS)
    for name in names:
        path = project_dir / name
        if path.exists():
            files.append(
                {
                    "name": name,
                    "url": f"/outputs/{rel_dir}/{name}",
                    "download": f"/download/{rel_dir}/{name}",
                    "size": path.stat().st_size,
                }
            )
    return files


def _read_next_topics() -> list[str]:
    if not NEXT_TOPICS.exists():
        return []
    return [
        line.strip()
        for line in NEXT_TOPICS.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def _run_render_job(payload: dict) -> None:
    project_dir = _project_dir(payload["package_path"])
    render_project(project_dir, ffmpeg_dir=LOCAL_BIN, captions=bool(payload.get("captions")))
    package_project(project_dir)


def _run_render_batch_job(payload: dict) -> None:
    batch_path = Path(payload["batch_path"])
    results = render_root(
        batch_path,
        ffmpeg_dir=LOCAL_BIN,
        limit=int(payload.get("limit") or 1),
        captions=bool(payload.get("captions")),
    )
    failures = [result for result in results if not result.ok]
    for result in results:
        if result.ok:
            package_project(result.project_dir)
    if failures:
        details = "; ".join(f"{result.project_dir}: {result.detail}" for result in failures)
        raise RuntimeError(details)


def _run_voice_job(payload: dict) -> None:
    project_dir = _project_dir(payload["package_path"])
    piper_model = payload.get("piper_model") or None
    synthesize_project_voice(
        project_dir,
        voice=payload.get("voice", "Aman"),
        rate=int(payload.get("rate", 150)),
        ffmpeg_dir=LOCAL_BIN,
        provider=payload.get("provider", "say"),
        piper_model=Path(piper_model) if piper_model else None,
    )


def _run_lipsync_job(payload: dict) -> None:
    project_dir = _project_dir(payload["package_path"])
    run_lipsync(
        project_dir,
        dry_run=False,
        limit=int(payload.get("limit") or 1),
        timeout_seconds=int(payload.get("timeout_seconds") or 600),
        validate_face=bool(payload.get("validate_face", True)),
        missing_only=bool(payload.get("missing_only", True)),
    )


def _run_images_job(payload: dict) -> None:
    project_dir = _project_dir(payload["package_path"])
    provider = payload.get("provider", "storyboard")
    generate_project_images(
        project_dir,
        provider=provider,
        workflow=ROOT / "workflows/sd15_text_to_image_api.json" if provider == "comfyui" else None,
        fallback=provider != "comfyui",
        limit=int(payload.get("limit") or 1),
        missing_only=bool(payload.get("missing_only", True)),
    )
