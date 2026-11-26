import argparse
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

from .config import PROJECT_ROOT


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_project() -> list[str]:
    storyboard_path = PROJECT_ROOT / "storyboard.json"
    schema_path = PROJECT_ROOT / "schema" / "storyboard.schema.json"
    errors: list[str] = []

    try:
        storyboard = load_json(storyboard_path)
    except (OSError, json.JSONDecodeError) as exc:
        return [f"Unable to load storyboard.json: {exc}"]

    try:
        schema = load_json(schema_path)
    except (OSError, json.JSONDecodeError) as exc:
        return [f"Unable to load storyboard schema: {exc}"]

    validator = Draft202012Validator(schema)
    schema_errors = sorted(validator.iter_errors(storyboard), key=lambda error: list(error.path))
    for error in schema_errors:
        location = ".".join(str(part) for part in error.absolute_path) or "<root>"
        errors.append(f"{location}: {error.message}")

    if not schema_errors:
        scenes = storyboard["scenes"]
        ids = [scene["id"] for scene in scenes]
        if len(ids) != len(set(ids)):
            errors.append("Scene IDs must be unique.")
        if sorted(ids) != sorted(ids):
            errors.append("Scene IDs are not sorted.")
        numbers = [scene["number"] for scene in scenes]
        if numbers != sorted(numbers):
            errors.append("Scene numbers must be in ascending order.")
        if len(scenes) != 10:
            errors.append("The storyboard must contain exactly 10 scenes.")
        total = sum(scene["duration"] for scene in scenes)
        if not 45 <= total <= 90:
            errors.append(f"Total scene duration must be 45-90 seconds; found {total}.")

    return errors


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="The Last Morning of Meskel pipeline")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("validate", help="Validate storyboard.json")
    subparsers.add_parser("status", help="Show storyboard status")
    subparsers.add_parser("keyframes", help="Validate and reuse the supplied keyframes")
    shots = subparsers.add_parser("shots", help="Normalize character-animation clips or camera-only still previews")
    shots.add_argument("--scene", action="append")
    shots.add_argument(
        "--require-generated-video",
        action="store_true",
        help="Fail unless every selected scene has a real image-to-video clip",
    )
    shots.add_argument(
        "--generate-video",
        action="store_true",
        help="Generate missing Gemini Omni character clips before normalizing",
    )
    shots.add_argument(
        "--approve-cost",
        action="store_true",
        help="Approve paid image-to-video generation when --generate-video is set",
    )
    videos = subparsers.add_parser("videos", help="Generate character animation with Gemini Omni Flash")
    videos.add_argument("--scene", action="append")
    videos.add_argument(
        "--approve-cost",
        action="store_true",
        help="Explicitly approve Gemini Omni image-to-video generation charges",
    )
    narration = subparsers.add_parser("narration", help="Generate Amharic voice-over audio")
    narration.add_argument("--scene", action="append")
    narration.add_argument(
        "--approve-cost",
        action="store_true",
        help="Explicitly approve narration generation, which may incur provider charges",
    )
    narration.add_argument(
        "--list-voices",
        action="store_true",
        help="List available Addis Amharic voices (Addis provider only)",
    )
    subparsers.add_parser("motion-prompts", help="Export prompts for an external image-to-video service")
    subparsers.add_parser("music", help="Generate fallback music")
    subtitles = subparsers.add_parser("subtitles", help="Generate English on-screen subtitles")
    subtitles.add_argument(
        "--language",
        choices=["en", "am", "all"],
        default="en",
        help="Subtitle language to generate (default: English on-screen captions)",
    )
    subparsers.add_parser("preview", help="Render a silent visual preview with English subtitles")
    assemble = subparsers.add_parser("assemble", help="Assemble vertical and landscape films")
    assemble.add_argument(
        "--aspect",
        choices=["vertical", "horizontal", "both"],
        default="both",
        help="Output format to assemble (default: both)",
    )
    assemble.add_argument(
        "--allow-still-preview",
        action="store_true",
        help="Allow camera movement over static images; not suitable as a character-animation final",
    )
    run = subparsers.add_parser("run", help="Run the complete pipeline")
    run.add_argument("--scene", action="append")
    run.add_argument("--stage")
    run.add_argument(
        "--approve-cost",
        action="store_true",
        help="Explicitly approve narration generation, which may incur provider charges",
    )
    run.add_argument("--allow-still-preview", action="store_true")
    run.add_argument(
        "--aspect",
        choices=["vertical", "horizontal", "both"],
        default="both",
        help="Output format to assemble (default: both)",
    )
    probe_tts = subparsers.add_parser("probe-tts", help="Test Addis and Gemini Amharic TTS with a short sample")
    probe_tts.add_argument(
        "--approve-cost",
        action="store_true",
        help="Generate paid sample audio from both providers",
    )
    probe_video = subparsers.add_parser(
        "probe-video",
        help="Test Gemini Omni image-to-video with one keyframe",
    )
    probe_video.add_argument("--scene", default="scene_01")
    probe_video.add_argument(
        "--approve-cost",
        action="store_true",
        help="Approve a paid one-scene image-to-video test",
    )
    subparsers.add_parser("clean", help="Remove generated videos, audio mixes, outputs, and cache")
    return parser


def _clean_generated() -> int:
    import shutil

    removable = [
        PROJECT_ROOT / "outputs",
        PROJECT_ROOT / "assets" / "video_generated",
        PROJECT_ROOT / "assets" / "audio" / "normalized_narration",
        PROJECT_ROOT / "assets" / "audio" / "full_narration.wav",
        PROJECT_ROOT / "assets" / "audio" / "mixed.wav",
        PROJECT_ROOT / ".pipeline-cache.json",
    ]
    for path in removable:
        if path.is_file():
            path.unlink()
            print(f"Removed {path}")
        elif path.is_dir():
            shutil.rmtree(path)
            print(f"Removed {path}")
    print("Source keyframes, character refs, and storyboard were left untouched.")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "validate":
        errors = validate_project()
        if errors:
            print("Storyboard validation failed:")
            for error in errors:
                print(f"- {error}")
            return 1
        storyboard = load_json(PROJECT_ROOT / "storyboard.json")
        total = sum(scene["duration"] for scene in storyboard["scenes"])
        print(f"Storyboard valid: 10 scenes, {total} seconds.")
        return 0
    if args.command == "status":
        storyboard = load_json(PROJECT_ROOT / "storyboard.json")
        print(f"{storyboard['project']['title']}")
        for scene in storyboard["scenes"]:
            print(f"{scene['id']}  {scene['title']}  {scene['duration']}s  [{scene['asset_status']}]")
        return 0
    if args.command == "keyframes":
        try:
            from .keyframes import generate_keyframes

            paths = generate_keyframes()
            print(f"Generated or reused {len(paths)} keyframes.")
            return 0
        except Exception as exc:
            print(f"Keyframe generation failed: {exc}")
            return 1
    if args.command == "shots":
        try:
            from .config import load_config
            from .shots import generate_shots
            from .shots import load_storyboard, video_clip_for_scene

            selected_ids = set(args.scene) if args.scene else None
            paths = generate_shots(
                selected_ids,
                require_generated_video=args.require_generated_video,
                approve_cost=args.approve_cost,
                generate_missing_video=args.generate_video,
            )
            config = load_config()
            scenes = [
                scene
                for scene in load_storyboard()["scenes"]
                if selected_ids is None or scene["id"] in selected_ids
            ]
            motion_clips = sum(
                video_clip_for_scene(scene, config) is not None for scene in scenes
            )
            camera_only = len(paths) - motion_clips
            print(
                f"Rendered {len(paths)} shots: {motion_clips} imported image-to-video clips, "
                f"{camera_only} camera-only still previews."
            )
            if camera_only:
                print("Camera movement is not character animation.")
            return 0
        except Exception as exc:
            from .video_providers import VideoGenerationApprovalRequired

            if isinstance(exc, VideoGenerationApprovalRequired):
                print(f"{exc} No video was generated.")
                return 0
            print(f"Shot generation failed: {exc}")
            return 1
    if args.command == "videos":
        try:
            from .shots import generate_character_videos
            from .video_providers import VideoGenerationApprovalRequired

            paths = generate_character_videos(
                set(args.scene) if args.scene else None,
                approve_cost=args.approve_cost,
            )
            print(f"Generated or reused {len(paths)} character-animation clips.")
            return 0
        except VideoGenerationApprovalRequired as exc:
            print(f"{exc} No video was generated.")
            return 0
        except Exception as exc:
            print(f"Character animation failed: {exc}")
            return 1
    if args.command == "motion-prompts":
        try:
            from .shots import export_motion_prompts

            print(f"Image-to-video prompts exported to {export_motion_prompts()}")
            return 0
        except Exception as exc:
            print(f"Prompt export failed: {exc}")
            return 1
    if args.command == "narration":
        try:
            from .narration import (
                CostApprovalRequired,
                NarrationGenerationApprovalRequired,
                generate_narration,
                list_amharic_voices,
            )

            if args.list_voices:
                voices = list_amharic_voices()
                for voice in voices:
                    available = voice.get("is_available", voice.get("isAvailable", False))
                    print(f"{voice.get('id')}  {voice.get('name', 'unnamed')}  available={available}")
                return 0
            paths = generate_narration(
                set(args.scene) if args.scene else None,
                approve_cost=args.approve_cost,
            )
            print(f"Generated or reused {len(paths)} narration segments.")
            return 0
        except CostApprovalRequired as exc:
            print("Addis cost estimates (no audio generated):")
            for estimate in exc.estimates:
                amount = estimate["estimated_cost"]
                currency = estimate["currency"]
                print(f"- {estimate['scene_id']} {estimate['title']}: {amount} {currency}")
            print("Review the estimate, then rerun with --approve-cost to generate the audio.")
            return 0
        except NarrationGenerationApprovalRequired as exc:
            print(f"{exc} No audio was generated.")
            return 0
        except Exception as exc:
            print(f"Narration failed: {exc}")
            return 1
    if args.command == "preview":
        try:
            from .assemble import assemble_preview

            print(f"Preview rendered: {assemble_preview()}")
            return 0
        except Exception as exc:
            print(f"Preview failed: {exc}")
            return 1
    if args.command in {"music", "subtitles", "assemble"}:
        try:
            if args.command == "music":
                from .music import generate_music

                print(f"Generated fallback music: {generate_music()}")
                return 0
            if args.command == "subtitles":
                from .subtitles import generate_subtitles

                languages = ["en", "am"] if args.language == "all" else [args.language]
                for language in languages:
                    output = generate_subtitles(language)
                    print(f"Generated {language.upper()} subtitles: {output}")
                return 0
            from .subtitles import generate_subtitles

            print(f"Generated subtitles: {generate_subtitles('en')}")
            from .assemble import assemble

            paths = assemble(
                args.aspect,
                require_generated_video=not args.allow_still_preview,
            )
            print("Assembled:")
            for path in paths:
                print(f"- {path}")
            return 0
        except Exception as exc:
            print(f"{args.command.capitalize()} failed: {exc}")
            return 1

    if args.command == "probe-tts":
        if not args.approve_cost:
            print("TTS probes call paid APIs. Rerun with --approve-cost to generate sample audio.")
            return 0
        from .probe import probe_addis, probe_gemini, recommend_narration_provider

        addis_result = None
        gemini_result = None
        try:
            addis_result = probe_addis()
            print(
                f"Addis OK: {addis_result['duration_seconds']}s "
                f"{addis_result['sample_rate']}Hz -> {addis_result['path']}"
            )
        except Exception as exc:
            print(f"Addis probe failed: {exc}")
        try:
            gemini_result = probe_gemini()
            print(
                f"Gemini OK: {gemini_result['duration_seconds']}s "
                f"{gemini_result['sample_rate']}Hz -> {gemini_result['path']}"
            )
        except Exception as exc:
            print(f"Gemini probe failed: {exc}")
        recommendation = recommend_narration_provider(addis_result, gemini_result)
        print(f"Recommended narration provider: {recommendation}")
        return 0 if recommendation != "none" else 1

    if args.command == "probe-video":
        if not args.approve_cost:
            print("Video probes call the Gemini Omni API. Rerun with --approve-cost.")
            return 0
        try:
            from .probe import probe_video

            result = probe_video(args.scene)
            print(f"Gemini Omni clip: {result['path']} ({result['bytes']} bytes)")
            return 0 if result["ok"] else 1
        except Exception as exc:
            print(f"Video probe failed: {exc}")
            return 1

    if args.command == "clean":
        return _clean_generated()

    if args.command == "run":
        stages = ["keyframes", "narration", "music", "videos", "shots", "subtitles", "assemble"]
        if args.stage:
            if args.stage not in stages:
                print(f"Unknown pipeline stage: {args.stage}")
                return 2
            stages = [args.stage]
        scene_ids = set(args.scene) if args.scene else None
        for stage in stages:
            if stage == "keyframes":
                from .keyframes import generate_keyframes

                generate_keyframes(scene_ids)
            elif stage == "narration":
                from .narration import (
                    CostApprovalRequired,
                    NarrationGenerationApprovalRequired,
                    generate_narration,
                )

                try:
                    generate_narration(scene_ids, approve_cost=args.approve_cost)
                except (CostApprovalRequired, NarrationGenerationApprovalRequired) as exc:
                    if isinstance(exc, CostApprovalRequired):
                        print("Addis cost estimates (no audio generated):")
                        for estimate in exc.estimates:
                            print(
                                f"- {estimate['scene_id']} {estimate['title']}: "
                                f"{estimate['estimated_cost']} {estimate['currency']}"
                            )
                    else:
                        print(f"{exc} No audio was generated.")
                    print("Rerun with --approve-cost to generate the audio.")
                    return 0
            elif stage == "music":
                from .music import generate_music

                generate_music()
            elif stage == "videos":
                from .shots import generate_character_videos
                from .video_providers import VideoGenerationApprovalRequired

                if args.allow_still_preview:
                    print("Skipping character-animation generation because --allow-still-preview was set.")
                    continue
                try:
                    generate_character_videos(scene_ids, approve_cost=args.approve_cost)
                except VideoGenerationApprovalRequired as exc:
                    print(f"{exc} No video was generated.")
                    print("Rerun with --approve-cost to generate character animation.")
                    return 0
                except Exception as exc:
                    print(f"Character animation failed: {exc}")
                    return 1
            elif stage == "shots":
                from .shots import generate_shots

                try:
                    generate_shots(
                        scene_ids,
                        require_generated_video=not args.allow_still_preview,
                    )
                except Exception as exc:
                    print(f"Shot generation failed: {exc}")
                    return 1
            elif stage == "subtitles":
                from .subtitles import generate_subtitles

                generate_subtitles("en")
            else:
                from .assemble import assemble
                from .subtitles import generate_subtitles
                from .config import load_config

                generate_subtitles("en")
                try:
                    assemble(
                        args.aspect,
                        require_generated_video=not args.allow_still_preview,
                    )
                except Exception as exc:
                    print(f"Assembly failed: {exc}")
                    return 1
        print("Pipeline completed.")
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
