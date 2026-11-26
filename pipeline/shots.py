import hashlib
import json
import subprocess
from pathlib import Path

from .cache import AssetCache
from .config import PROJECT_ROOT, load_config
from .logger import log_run, new_run_id
from .progress import report
from .video_providers import (
    VideoGenerationApprovalRequired,
    VideoProviderError,
    character_animation_prompt,
    clip_duration_seconds,
    video_provider,
)


CAMERA_MOVES = {"zoom_in", "zoom_out", "pan_left", "pan_right", "pan_up", "pan_down", "gentle_movement"}


def load_storyboard() -> dict:
    with (PROJECT_ROOT / "storyboard.json").open("r", encoding="utf-8") as handle:
        return json.load(handle)


def get_ffmpeg() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        import shutil

        found = shutil.which("ffmpeg")
        if not found:
            raise RuntimeError("FFmpeg is unavailable. Install imageio-ffmpeg or add ffmpeg.exe to PATH.")
        return found


def camera_motion_filter(scene: dict, width: int, height: int) -> tuple[str, str]:
    camera_move = scene["shot_animation"]
    if camera_move not in CAMERA_MOVES:
        camera_move = "gentle_movement"
    base = f"scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,crop={width * 2}:{height * 2}"
    duration = scene["duration"]
    fps = 24
    frames = max(1, int(duration * fps))
    filters = {
        "zoom_in": f"zoompan=z='1.05+0.12*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}",
        "zoom_out": f"zoompan=z='1.17-0.12*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}",
        "pan_left": f"zoompan=z='1.12':x='iw-iw*on/{frames}':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}",
        "pan_right": f"zoompan=z='1.12':x='iw*on/{frames}':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}",
        "pan_up": f"zoompan=z='1.12':x='iw/2-(iw/zoom/2)':y='ih*on/{frames}':d={frames}:s={width}x{height}:fps={fps}",
        "pan_down": f"zoompan=z='1.12':x='iw/2-(iw/zoom/2)':y='ih-iw*on/{frames}':d={frames}:s={width}x{height}:fps={fps}",
        "gentle_movement": f"zoompan=z='1.08+0.025*sin(on/12)':x='iw/2-(iw/zoom/2)+18*sin(on/18)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}",
    }
    return base, filters[camera_move]


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def video_clip_for_scene(scene: dict, config: dict) -> Path | None:
    directory = PROJECT_ROOT / config["paths"]["generated_video_dir"]
    clip = directory / f"{scene['id']}.mp4"
    if not clip.exists():
        return None
    if not clip.is_file() or clip.stat().st_size == 0:
        raise RuntimeError(f"Generated video clip is empty or invalid: {clip}")
    return clip


def export_motion_prompts(output_path: str = "assets/video_prompts.json") -> str:
    storyboard = load_storyboard()
    characters = storyboard.get("characters") or {}
    prompts = []
    for scene in storyboard["scenes"]:
        prompts.append(
            {
                "scene_id": scene["id"],
                "title": scene["title"],
                "duration_seconds": scene["duration"],
                "model_duration_seconds": clip_duration_seconds(scene["duration"]),
                "image": scene["output_paths"]["keyframe"],
                "output_clip": f"assets/video_generated/{scene['id']}.mp4",
                "prompt": character_animation_prompt(scene, characters),
            }
        )
    output = PROJECT_ROOT / output_path
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"scenes": prompts}, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(output)


def _selected_scenes(storyboard: dict, scene_ids: set[str] | None) -> list[dict]:
    known_ids = {scene["id"] for scene in storyboard["scenes"]}
    unknown_ids = (scene_ids or set()) - known_ids
    if unknown_ids:
        raise ValueError(f"Unknown scene ID(s): {', '.join(sorted(unknown_ids))}")
    return [
        scene
        for scene in storyboard["scenes"]
        if scene_ids is None or scene["id"] in scene_ids
    ]


def generate_character_videos(
    scene_ids: set[str] | None = None,
    approve_cost: bool = False,
) -> list[str]:
    config = load_config()
    storyboard = load_storyboard()
    scenes = _selected_scenes(storyboard, scene_ids)
    cache = AssetCache(config["paths"]["cache"])
    provider_name = str(config["providers"].get("video") or "gemini_omni")
    characters = storyboard.get("characters") or {}
    pending: list[tuple[dict, Path, dict, str]] = []
    for scene in scenes:
        keyframe = PROJECT_ROOT / scene["output_paths"]["keyframe"]
        clip_path = PROJECT_ROOT / config["paths"]["generated_video_dir"] / f"{scene['id']}.mp4"
        cached_scene = dict(scene)
        cached_scene["cache_context"] = {
            "provider": provider_name,
            "model": (config.get("video") or {}).get("model"),
            "keyframe_sha256": file_sha256(keyframe) if keyframe.exists() else None,
            "duration": clip_duration_seconds(scene["duration"]),
        }
        if cache.is_current("videos", scene["id"], cached_scene) and clip_path.is_file() and clip_path.stat().st_size > 0:
            continue
        pending.append((scene, clip_path, cached_scene, character_animation_prompt(scene, characters)))

    if not pending:
        return [str(PROJECT_ROOT / config["paths"]["generated_video_dir"] / f"{scene['id']}.mp4") for scene in scenes]

    provider = video_provider(provider_name, config)
    if provider_name not in {"mock", "none"} and not approve_cost:
        raise VideoGenerationApprovalRequired(len(pending), getattr(provider, "model", provider_name))

    run_id = new_run_id()
    outputs: list[str] = []
    total = len(scenes)
    pending_ids = {scene["id"] for scene, _clip, _cached, _prompt in pending}
    for index, scene in enumerate(scenes, start=1):
        clip_path = PROJECT_ROOT / config["paths"]["generated_video_dir"] / f"{scene['id']}.mp4"
        if scene["id"] not in pending_ids:
            report("videos", index, total, scene["id"], scene.get("title", scene["id"]), "reusing existing character clip")
            outputs.append(str(clip_path))
            continue
        scene_pending = next(item for item in pending if item[0]["id"] == scene["id"])
        _scene, destination, cached_scene, prompt = scene_pending
        keyframe = PROJECT_ROOT / scene["output_paths"]["keyframe"]
        duration = clip_duration_seconds(scene["duration"])
        report(
            "videos",
            index,
            total,
            scene["id"],
            scene.get("title", scene["id"]),
            f"generating {duration}s character animation",
        )
        import time

        started = time.perf_counter()
        try:
            result = provider.generate(
                str(keyframe),
                prompt,
                str(destination),
                duration,
                scene.get("generation_settings"),
            )
        except VideoProviderError as exc:
            log_run(
                {
                    "run_id": run_id,
                    "stage": "videos",
                    "scene_id": scene["id"],
                    "provider": provider_name,
                    "model": getattr(provider, "model", provider_name),
                    "success": False,
                    "error": str(exc),
                }
            )
            raise
        cache.mark_current("videos", scene["id"], cached_scene, result)
        log_run(
            {
                "run_id": run_id,
                "stage": "videos",
                "scene_id": scene["id"],
                "provider": provider_name,
                "model": getattr(provider, "model", provider_name),
                "parameters": {
                    "duration": duration,
                    "resolution": (config.get("video") or {}).get("resolution"),
                    "aspect_ratio": (config.get("video") or {}).get("aspect_ratio"),
                },
                "latency_ms": round((time.perf_counter() - started) * 1000),
                "success": True,
                "output_path": result,
            }
        )
        outputs.append(result)
    return outputs


def generate_shots(
    scene_ids: set[str] | None = None,
    width: int = 1920,
    height: int = 1080,
    require_generated_video: bool = False,
    approve_cost: bool = False,
    generate_missing_video: bool = False,
) -> list[str]:
    config = load_config()
    storyboard = load_storyboard()
    cache = AssetCache(config["paths"]["cache"])
    outputs: list[str] = []
    scenes = _selected_scenes(storyboard, scene_ids)

    if generate_missing_video:
        generate_character_videos(scene_ids, approve_cost=approve_cost)

    if require_generated_video:
        missing_clips = [
            scene["id"] for scene in scenes if video_clip_for_scene(scene, config) is None
        ]
        if missing_clips:
            missing_list = ", ".join(missing_clips)
            raise RuntimeError(
                f"Real image-to-video clips are missing for {missing_list}. "
                "Run `python -m pipeline.script videos --approve-cost` to generate character "
                "animation. The FFmpeg still-image camera move is only a preview, not character animation."
            )

    ffmpeg = get_ffmpeg()
    run_id = new_run_id()
    total = len(scenes)
    for index, scene in enumerate(scenes, start=1):
        output = PROJECT_ROOT / scene["output_paths"]["shot"]
        keyframe = PROJECT_ROOT / scene["output_paths"]["keyframe"]
        uploaded_clip = video_clip_for_scene(scene, config)
        if uploaded_clip is None and not keyframe.exists():
            raise RuntimeError(f"Missing keyframe for {scene['id']}: {keyframe}")
        scene_for_cache = dict(scene)
        scene_for_cache["cache_context"] = {
            "keyframe_sha256": file_sha256(keyframe) if keyframe.exists() else None,
            "video_clip_sha256": file_sha256(uploaded_clip) if uploaded_clip else None,
            "provider": config["providers"]["video"],
            "size": [width, height],
        }
        if cache.is_current("shots", scene["id"], scene_for_cache) and output.is_file():
            report("shots", index, total, scene["id"], scene.get("title", scene["id"]), "reusing normalized shot")
            outputs.append(str(output))
            continue
        output.parent.mkdir(parents=True, exist_ok=True)
        if uploaded_clip:
            motion = (
                f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},fps=24,"
                f"tpad=stop_mode=clone:stop_duration={scene['duration']},"
                f"trim=duration={scene['duration']},setpts=PTS-STARTPTS"
            )
            input_args = ["-i", str(uploaded_clip), "-an"]
            provider = "character_animation_clip"
            parameters = {
                "source_clip": str(uploaded_clip),
                "size": [width, height],
                "character_animation": True,
            }
            report("shots", index, total, scene["id"], scene.get("title", scene["id"]), "normalizing character clip")
        else:
            _base, motion = camera_motion_filter(scene, width, height)
            input_args = ["-loop", "1", "-i", str(keyframe)]
            provider = "camera_motion_from_still"
            parameters = {
                "camera_move": scene["shot_animation"],
                "size": [width, height],
                "character_animation": False,
            }
            report(
                "shots",
                index,
                total,
                scene["id"],
                scene.get("title", scene["id"]),
                "camera-only still preview (not character animation)",
            )
        command = [
            ffmpeg, "-y", *input_args,
            "-vf", motion,
            "-t", str(scene["duration"]),
            "-r", "24", "-pix_fmt", "yuv420p",
            "-c:v", "libx264", str(output),
        ]
        import time

        started = time.perf_counter()
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0 or not output.is_file() or output.stat().st_size == 0:
            error = result.stderr[-2000:] if result.returncode != 0 else "FFmpeg produced no output file."
            log_run({"run_id": run_id, "stage": "shots", "scene_id": scene["id"], "provider": provider,
                      "model": "ffmpeg", "parameters": parameters,
                      "latency_ms": round((time.perf_counter() - started) * 1000),
                      "success": False, "error": error})
            raise RuntimeError(f"FFmpeg shot generation failed for {scene['id']}: {error[-500:]}")
        cache.mark_current("shots", scene["id"], scene_for_cache, str(output))
        log_run({"run_id": run_id, "stage": "shots", "scene_id": scene["id"], "provider": provider,
                 "model": "ffmpeg", "parameters": parameters,
                 "latency_ms": round((time.perf_counter() - started) * 1000),
                 "success": True, "output_path": str(output), "estimated_cost": "0"})
        outputs.append(str(output))
    return outputs
