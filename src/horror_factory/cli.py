from __future__ import annotations

import argparse
from pathlib import Path

from .assets import generate_storyboard, generate_storyboards
from .comfyui import check_comfyui_setup, format_comfyui_checks
from .export import export_render_package, export_render_packages
from .gates import build_production_gate, format_production_gate, write_production_gate, write_production_gates
from .host import format_host_face_check, generate_host_assets, generate_host_assets_for_root, import_host_avatar
from .images import generate_project_images, generate_root_images
from .lipsync import check_lipsync_setup, run_lipsync, run_lipsync_root
from .metrics import write_insights_report
from .models import StoryBrief
from .package import package_project, package_root
from .pilot import create_pilot_batch
from .placeholders import generate_placeholders, generate_placeholders_for_root
from .pipeline import run_pipeline
from .prepare import prepare_batch, prepare_project
from .presenter import generate_presenter_assets, generate_presenter_assets_for_root
from .publish import create_publish_bundle, create_publish_bundles
from .readiness import check_project, check_root, format_report
from .render import render_project, render_root
from .slate import generate_next_slate
from .tools import load_tool_commands
from .voice import synthesize_project_voice, synthesize_root_voice


def main() -> None:
    parser = argparse.ArgumentParser(prog="horror-factory")
    subparsers = parser.add_subparsers(dest="command", required=True)

    create = subparsers.add_parser("create", help="Create a horror narrator production package")
    create.add_argument("--topic", required=True)
    create.add_argument("--language", default="Hindi/Hinglish")
    create.add_argument("--duration-minutes", type=int, default=5)
    create.add_argument("--narrator-style", default="emotional female horror storyteller")
    create.add_argument("--config", type=Path, default=Path("config/narrator.yaml"))
    create.add_argument("--output-root", type=Path, default=Path("outputs"))

    commands = subparsers.add_parser("commands", help="Print local tool commands for a production package")
    commands.add_argument("project_dir", type=Path)
    commands.add_argument("--config", type=Path, default=Path("config/tools.yaml"))

    pilot = subparsers.add_parser("pilot-batch", help="Create production packages for a pilot topic list")
    pilot.add_argument("--topics", type=Path, default=Path("config/pilot_topics.txt"))
    pilot.add_argument("--config", type=Path, default=Path("config/narrator.yaml"))
    pilot.add_argument("--output-root", type=Path, default=Path("outputs/pilot"))
    pilot.add_argument("--language", default="Hindi/Hinglish")
    pilot.add_argument("--duration-minutes", type=int, default=5)
    pilot.add_argument("--narrator-style", default="emotional female horror storyteller")
    pilot.add_argument("--limit", type=int)

    storyboard = subparsers.add_parser("storyboard", help="Generate local SVG storyboard assets and preview HTML")
    storyboard.add_argument("project_dir", type=Path)

    storyboards = subparsers.add_parser("storyboards", help="Generate storyboard previews for every package in a folder")
    storyboards.add_argument("root_dir", type=Path)

    images = subparsers.add_parser("images", help="Generate or hand off scene images")
    images.add_argument("path", type=Path)
    images.add_argument("--provider", choices=["storyboard", "comfyui"], default="storyboard")
    images.add_argument("--comfyui-url", default="http://127.0.0.1:8188")
    images.add_argument("--workflow", type=Path)
    images.add_argument("--no-fallback", action="store_true")
    images.add_argument("--limit", type=int)
    images.add_argument("--missing-only", action="store_true", help="Skip scene PNG files that already exist")
    images.add_argument("--start-scene", type=int, help="Start generation at this scene number")

    comfyui_check = subparsers.add_parser("comfyui-check", help="Check local ComfyUI setup and API readiness")
    comfyui_check.add_argument("--comfyui-url", default="http://127.0.0.1:8188")
    comfyui_check.add_argument("--workflow", type=Path, default=Path("workflows/sd15_text_to_image_api.json"))
    comfyui_check.add_argument("--checkpoint", default="v1-5-pruned-emaonly-fp16.safetensors")
    comfyui_check.add_argument("--comfyui-root", type=Path, default=Path("external/ComfyUI"))
    comfyui_check.add_argument("--timeout", type=int, default=5)
    comfyui_check.add_argument("--runtime-timeout", type=int, default=30)

    readiness = subparsers.add_parser("readiness", help="Check package assets and local tool availability")
    readiness.add_argument("path", type=Path)
    readiness.add_argument("--write", action="store_true", help="Write readiness.md into checked package folders")

    production_gate = subparsers.add_parser("production-gate", help="Check whether a package is AI-production ready")
    production_gate.add_argument("path", type=Path)
    production_gate.add_argument("--write", action="store_true", help="Write production_gate.md into checked package folders")

    placeholders = subparsers.add_parser("placeholders", help="Generate local placeholder voice, music, and avatar assets")
    placeholders.add_argument("path", type=Path)

    export = subparsers.add_parser("export-render", help="Write FFmpeg render scripts and playback pages")
    export.add_argument("path", type=Path)

    render = subparsers.add_parser("render", help="Render one package or a folder of packages")
    render.add_argument("path", type=Path)
    render.add_argument("--ffmpeg-dir", type=Path, default=Path("bin"))
    render.add_argument("--dry-run", action="store_true")
    render.add_argument("--limit", type=int)
    render.add_argument("--captions", action="store_true")
    render.add_argument("--host", action="store_true", help="Render from lipsync/host_scene_XX.mp4 clips")

    package = subparsers.add_parser("package", help="Create thumbnail and upload metadata")
    package.add_argument("path", type=Path)

    prepare = subparsers.add_parser("prepare-batch", help="Prepare package assets for one package or a batch root")
    prepare.add_argument("path", type=Path)
    prepare.add_argument("--limit", type=int)

    insights = subparsers.add_parser("insights", help="Write a pilot metrics insight report")
    insights.add_argument("--metrics", type=Path, default=Path("outputs/pilot/pilot_metrics.csv"))
    insights.add_argument("--output", type=Path)

    slate = subparsers.add_parser("next-slate", help="Generate the next topic slate from pilot metrics")
    slate.add_argument("--metrics", type=Path, default=Path("outputs/pilot/pilot_metrics.csv"))
    slate.add_argument("--output", type=Path, default=Path("outputs/pilot/next_topics.txt"))
    slate.add_argument("--count", type=int, default=10)

    publish = subparsers.add_parser("publish-bundle", help="Create a local upload-ready publish bundle zip")
    publish.add_argument("path", type=Path)
    publish.add_argument("--prefer-uncaptioned", action="store_true")

    voice = subparsers.add_parser("voice", help="Generate local spoken narration")
    voice.add_argument("path", type=Path)
    voice.add_argument("--provider", choices=["say", "piper"], default="say")
    voice.add_argument("--voice", default="Aman")
    voice.add_argument("--rate", type=int, default=150)
    voice.add_argument("--ffmpeg-dir", type=Path, default=Path("bin"))
    voice.add_argument("--limit", type=int)
    voice.add_argument("--piper-model", type=Path)

    lipsync = subparsers.add_parser("lipsync", help="Run or write host lip-sync commands")
    lipsync.add_argument("path", type=Path)
    lipsync.add_argument("--provider", choices=["liveportrait", "still"], default="liveportrait")
    lipsync.add_argument("--config", type=Path, default=Path("config/tools.yaml"))
    lipsync.add_argument("--execute", action="store_true", help="Execute commands instead of writing a dry-run report")
    lipsync.add_argument("--limit", type=int)
    lipsync.add_argument("--timeout-seconds", type=int)
    lipsync.add_argument("--validate-face", action="store_true")
    lipsync.add_argument("--missing-only", action="store_true", help="Skip host_scene MP4 files that already exist")
    lipsync.add_argument("--start-scene", type=int, help="Start lip-sync at this scene number")
    lipsync.add_argument("--driving-file", type=Path, help="Override the configured driving video")
    lipsync.add_argument("--ffmpeg-dir", type=Path, default=Path("bin"))

    lipsync_check = subparsers.add_parser("lipsync-check", help="Check configured lip-sync tool availability")
    lipsync_check.add_argument("--config", type=Path, default=Path("config/tools.yaml"))

    host_assets = subparsers.add_parser("host-assets", help="Generate consistent host identity assets")
    host_assets.add_argument("path", type=Path)
    host_assets.add_argument("--limit", type=int)

    host_check = subparsers.add_parser("host-check", help="Check whether a package avatar has a detectable face")
    host_check.add_argument("project_dir", type=Path)
    host_check.add_argument("--avatar-name", default="avatar.png")

    host_import = subparsers.add_parser("host-import", help="Import a real host portrait as package avatar.png")
    host_import.add_argument("project_dir", type=Path)
    host_import.add_argument("source_image", type=Path)
    host_import.add_argument("--no-validate", action="store_true")
    host_import.add_argument("--no-preserve-existing", action="store_true")

    presenter = subparsers.add_parser("presenter-assets", help="Generate full-body presenter prompt handoff assets")
    presenter.add_argument("path", type=Path)
    presenter.add_argument("--limit", type=int)

    dashboard = subparsers.add_parser("dashboard", help="Run the local production dashboard")
    dashboard.add_argument("--host", default="127.0.0.1")
    dashboard.add_argument("--port", type=int, default=8000)

    args = parser.parse_args()
    if args.command == "create":
        brief = StoryBrief(
            topic=args.topic,
            language=args.language,
            duration_minutes=args.duration_minutes,
            narrator_style=args.narrator_style,
        )
        plan = run_pipeline(brief, args.config, args.output_root)
        print(f"Created production package: {plan.output_dir}")
        print(f"Scenes: {len(plan.scenes)}")
    elif args.command == "commands":
        for item in load_tool_commands(args.config, args.project_dir):
            print(f"# {item.stage} ({item.provider})")
            print(item.command)
            print()
    elif args.command == "pilot-batch":
        project_dirs = create_pilot_batch(
            topics_path=args.topics,
            config_path=args.config,
            output_root=args.output_root,
            language=args.language,
            duration_minutes=args.duration_minutes,
            narrator_style=args.narrator_style,
            limit=args.limit,
        )
        print(f"Created {len(project_dirs)} pilot packages under {args.output_root}")
        print(f"Metrics template: {args.output_root / 'pilot_metrics.csv'}")
    elif args.command == "storyboard":
        preview_path = generate_storyboard(args.project_dir)
        print(f"Storyboard preview: {preview_path}")
    elif args.command == "storyboards":
        preview_paths = generate_storyboards(args.root_dir)
        print(f"Generated {len(preview_paths)} storyboard previews under {args.root_dir}")
    elif args.command == "images":
        if (args.path / "render_manifest.json").exists():
            written = generate_project_images(
                args.path,
                provider=args.provider,
                comfyui_url=args.comfyui_url,
                workflow=args.workflow,
                fallback=not args.no_fallback,
                limit=args.limit,
                missing_only=args.missing_only,
                start_scene=args.start_scene,
            )
        else:
            written = generate_root_images(
                args.path,
                provider=args.provider,
                comfyui_url=args.comfyui_url,
                workflow=args.workflow,
                fallback=not args.no_fallback,
                limit=args.limit,
                missing_only=args.missing_only,
                start_scene=args.start_scene,
            )
        print(f"Wrote {len(written)} image files")
    elif args.command == "comfyui-check":
        checks = check_comfyui_setup(
            url=args.comfyui_url,
            workflow=args.workflow,
            checkpoint=args.checkpoint,
            comfyui_root=args.comfyui_root,
            timeout=args.timeout,
            runtime_timeout=args.runtime_timeout,
        )
        print(format_comfyui_checks(checks))
    elif args.command == "readiness":
        if (args.path / "render_manifest.json").exists():
            results = check_project(args.path)
            report = format_report(args.path, results)
            if args.write:
                (args.path / "readiness.md").write_text(report, encoding="utf-8")
            print(report)
        else:
            reports = check_root(args.path)
            for project_dir, results in reports.items():
                report = format_report(project_dir, results)
                if args.write:
                    (project_dir / "readiness.md").write_text(report, encoding="utf-8")
                print(report)
    elif args.command == "production-gate":
        if (args.path / "render_manifest.json").exists():
            report = format_production_gate(args.path, build_production_gate(args.path))
            if args.write:
                write_production_gate(args.path)
            print(report)
        else:
            written = write_production_gates(args.path) if args.write else []
            for manifest_path in sorted(args.path.glob("*/render_manifest.json")):
                project_dir = manifest_path.parent
                print(format_production_gate(project_dir, build_production_gate(project_dir)))
            if args.write:
                print(f"Wrote {len(written)} production gate reports")
    elif args.command == "placeholders":
        if (args.path / "render_manifest.json").exists():
            written = generate_placeholders(args.path)
        else:
            written = generate_placeholders_for_root(args.path)
        print(f"Wrote {len(written)} placeholder files")
    elif args.command == "export-render":
        if (args.path / "render_manifest.json").exists():
            written = export_render_package(args.path)
        else:
            written = export_render_packages(args.path)
        print(f"Wrote {len(written)} render export files")
    elif args.command == "render":
        if (args.path / "render_manifest.json").exists():
            results = [
                render_project(
                    args.path,
                    ffmpeg_dir=args.ffmpeg_dir,
                    dry_run=args.dry_run,
                    captions=args.captions,
                    host=args.host,
                )
            ]
        else:
            results = render_root(
                args.path,
                ffmpeg_dir=args.ffmpeg_dir,
                dry_run=args.dry_run,
                limit=args.limit,
                captions=args.captions,
                host=args.host,
            )
        for result in results:
            status = "OK" if result.ok else "FAILED"
            print(f"{status}: {result.project_dir}: {result.detail}")
    elif args.command == "package":
        if (args.path / "render_manifest.json").exists():
            written = package_project(args.path)
        else:
            written = package_root(args.path)
        print(f"Wrote {len(written)} packaging files")
    elif args.command == "prepare-batch":
        if (args.path / "render_manifest.json").exists():
            prepared = {str(args.path): [str(path) for path in prepare_project(args.path)]}
        else:
            prepared = prepare_batch(args.path, limit=args.limit)
        print(f"Prepared {len(prepared)} packages")
        for project_dir, files in prepared.items():
            print(f"{project_dir}: {len(files)} files")
    elif args.command == "insights":
        report_path = write_insights_report(args.metrics, args.output)
        print(f"Wrote insights report: {report_path}")
    elif args.command == "next-slate":
        topics = generate_next_slate(args.metrics, args.output, count=args.count)
        print(f"Wrote {len(topics)} next topics: {args.output}")
        for topic in topics:
            print(f"- {topic}")
    elif args.command == "publish-bundle":
        if (args.path / "render_manifest.json").exists():
            bundles = [create_publish_bundle(args.path, prefer_captioned=not args.prefer_uncaptioned)]
        else:
            bundles = create_publish_bundles(args.path, prefer_captioned=not args.prefer_uncaptioned)
        for bundle in bundles:
            print(bundle)
        print(f"Wrote {len(bundles)} publish bundles")
    elif args.command == "voice":
        if (args.path / "render_manifest.json").exists():
            written = synthesize_project_voice(
                args.path,
                voice=args.voice,
                rate=args.rate,
                ffmpeg_dir=args.ffmpeg_dir,
                provider=args.provider,
                piper_model=args.piper_model,
            )
        else:
            written = synthesize_root_voice(
                args.path,
                voice=args.voice,
                rate=args.rate,
                ffmpeg_dir=args.ffmpeg_dir,
                limit=args.limit,
                provider=args.provider,
                piper_model=args.piper_model,
            )
        print(f"Wrote {len(written)} voice files")
    elif args.command == "lipsync":
        if (args.path / "render_manifest.json").exists():
            written = run_lipsync(
                args.path,
                config_path=args.config,
                dry_run=not args.execute,
                limit=args.limit,
                timeout_seconds=args.timeout_seconds,
                validate_face=args.validate_face,
                missing_only=args.missing_only,
                start_scene=args.start_scene,
                driving_file=args.driving_file,
                provider=args.provider,
                ffmpeg_dir=args.ffmpeg_dir,
            )
        else:
            written = run_lipsync_root(
                args.path,
                config_path=args.config,
                dry_run=not args.execute,
                limit=args.limit,
                timeout_seconds=args.timeout_seconds,
                validate_face=args.validate_face,
                missing_only=args.missing_only,
                start_scene=args.start_scene,
                driving_file=args.driving_file,
                provider=args.provider,
                ffmpeg_dir=args.ffmpeg_dir,
            )
        print(f"Wrote {len(written)} lip-sync files")
    elif args.command == "lipsync-check":
        print("\n".join(check_lipsync_setup(args.config)))
    elif args.command == "host-assets":
        if (args.path / "render_manifest.json").exists():
            written = generate_host_assets(args.path)
        else:
            written = generate_host_assets_for_root(args.path, limit=args.limit)
        print(f"Wrote {len(written)} host asset files")
    elif args.command == "host-check":
        print(format_host_face_check(args.project_dir, args.avatar_name))
    elif args.command == "host-import":
        written = import_host_avatar(
            args.project_dir,
            args.source_image,
            validate=not args.no_validate,
            preserve_existing=not args.no_preserve_existing,
        )
        print(f"Wrote {len(written)} host import files")
    elif args.command == "presenter-assets":
        if (args.path / "render_manifest.json").exists():
            written = generate_presenter_assets(args.path)
        else:
            written = generate_presenter_assets_for_root(args.path, limit=args.limit)
        print(f"Wrote {len(written)} presenter asset files")
    elif args.command == "dashboard":
        import uvicorn

        uvicorn.run("horror_factory.dashboard:app", host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
