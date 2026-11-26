import hashlib
import json
import subprocess
import time
import wave
from pathlib import Path
from typing import Any

from .addis import AddisAPIError, AddisAssistantClient, wav_duration_seconds
from .cache import AssetCache
from .config import PROJECT_ROOT, load_config
from .gemini_tts import GeminiTTSClient
from .logger import log_run, new_run_id
from .progress import report


class CostApprovalRequired(RuntimeError):
    def __init__(self, estimates: list[dict[str, Any]]):
        self.estimates = estimates
        super().__init__("Voice generation requires explicit cost approval.")


class NarrationGenerationApprovalRequired(RuntimeError):
    def __init__(self):
        super().__init__(
            "Gemini narration may incur charges. Review the configured provider, "
            "model, voice, and text, then rerun with --approve-cost."
        )


class NarrationDurationError(AddisAPIError):
    pass


def load_storyboard() -> dict:
    with (PROJECT_ROOT / "storyboard.json").open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_mock_wav(path: Path, duration: float) -> None:
    import math
    import struct

    path.parent.mkdir(parents=True, exist_ok=True)
    sample_rate = 22050
    frames = int(sample_rate * duration)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        for index in range(frames):
            envelope = min(1.0, index / 1100, (frames - index) / 1100)
            sample = int(250 * envelope * math.sin(2 * math.pi * 110 * index / sample_rate))
            handle.writeframes(struct.pack("<h", sample))


def _selected_scenes(storyboard: dict, scene_ids: set[str] | None) -> list[dict]:
    scenes = storyboard["scenes"]
    if scene_ids is None:
        return scenes
    unknown = scene_ids - {scene["id"] for scene in scenes}
    if unknown:
        raise ValueError(f"Unknown scene ID(s): {', '.join(sorted(unknown))}")
    return [scene for scene in scenes if scene["id"] in scene_ids]


def _narration_cache_scene(scene: dict, config: dict, provider: str) -> dict:
    cached_scene = dict(scene)
    narration = config["narration"]
    cache_context = {
        "provider": provider,
        "language": narration.get("language"),
    }
    if provider == "gemini":
        cache_context.update(
            {
                "model": narration["model"],
                "voice_name": narration["voice_name"],
                "voice_style": narration["voice_style"],
                "sample_rate": narration["sample_rate"],
            }
        )
    else:
        cache_context.update(
            {
                "voice_id": narration["voice_id"],
                "output_format": narration["output_format"],
                "speaking_pace": _speaking_pace(config),
            }
        )
    cached_scene["cache_context"] = cache_context
    return cached_scene


def _scene_audio_duration(scene: dict, output: Path, config: dict, provider: str) -> float:
    expected_rates = {"wav_44100": 44100, "pcm_16000": 16000}
    if provider == "gemini":
        expected_rate = int(config["narration"]["sample_rate"])
    elif provider == "addis":
        expected_rate = expected_rates.get(config["narration"]["output_format"])
    else:
        expected_rate = None
    duration = wav_duration_seconds(output, expected_rate)
    if provider in {"addis", "gemini"} and duration > float(scene["duration"]) + 0.05:
        raise NarrationDurationError(
            f"Amharic audio for {scene['id']} is {duration:.2f}s, longer than its "
            f"{float(scene['duration']):.2f}s scene. Shorten narration_am or extend the "
            "scene; the pipeline will not speed it up unnaturally or truncate speech."
        )
    return duration


def _speaking_pace(config: dict) -> float:
    pace = float((config.get("narration") or {}).get("speaking_pace") or 1.0)
    if not 0.5 <= pace <= 1.0:
        raise ValueError("narration.speaking_pace must be between 0.5 and 1.0.")
    return round(pace, 3)


def apply_speaking_pace(path: Path, pace: float) -> None:
    """Slow Addis audio to a natural narration pace without changing pitch."""
    if abs(pace - 1.0) < 0.001:
        return
    if not path.is_file():
        raise AddisAPIError(f"Cannot apply speaking pace; missing audio: {path}")
    from .shots import get_ffmpeg

    with wave.open(str(path), "rb") as handle:
        sample_rate = handle.getframerate()
        channels = handle.getnchannels()
    temporary = path.with_name(path.name + ".pace.tmp.wav")
    command = [
        get_ffmpeg(),
        "-y",
        "-i",
        str(path),
        "-filter:a",
        f"atempo={pace}",
        "-ar",
        str(sample_rate),
        "-ac",
        str(channels),
        "-c:a",
        "pcm_s16le",
        str(temporary),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0 or not temporary.is_file():
        if temporary.exists():
            temporary.unlink()
        raise AddisAPIError(f"Could not slow narration audio: {(result.stderr or '')[-400:]}")
    temporary.replace(path)


def _pending_scenes(
    scenes: list[dict], config: dict, cache: AssetCache, provider: str
) -> list[tuple[dict, Path, dict]]:
    pending = []
    for scene in scenes:
        cached_scene = _narration_cache_scene(scene, config, provider)
        output = PROJECT_ROOT / scene["output_paths"]["narration"]
        if cache.is_current("narration", scene["id"], cached_scene) and output.is_file():
            try:
                _scene_audio_duration(scene, output, config, provider)
            except AddisAPIError as exc:
                if isinstance(exc, NarrationDurationError):
                    raise
                cache.invalidate("narration", scene["id"])
                log_run(
                    {
                        "run_id": new_run_id(),
                        "stage": "narration",
                        "scene_id": scene["id"],
                        "provider": provider,
                        "success": False,
                        "error": f"Cached narration is invalid and must be regenerated: {exc}",
                    }
                )
            else:
                continue
        pending.append((scene, output, cached_scene))
    return pending


def _addis_client(config: dict) -> AddisAssistantClient:
    return AddisAssistantClient(timeout=int(config["narration"]["timeout_seconds"]))


def _check_voice(client: AddisAssistantClient, config: dict) -> str:
    language = config["narration"]["language"]
    voice_id = config["narration"]["voice_id"]
    voices = client.list_voices(language)
    matching = [voice for voice in voices if voice.get("id") == voice_id]
    if not matching or matching[0].get("is_available", matching[0].get("isAvailable", False)) is not True:
        available = [
            f"{voice.get('id')} ({voice.get('name', 'unnamed')})"
            for voice in voices
            if voice.get("is_available", voice.get("isAvailable", True))
        ]
        options = ", ".join(available) or "none currently listed"
        raise AddisAPIError(f"Voice {voice_id!r} is unavailable for {language}. Available voices: {options}")
    return voice_id


def _recommended_speed(scene_duration: float, estimate: dict[str, Any]) -> float:
    estimated_duration = estimate.get(
        "estimated_duration_seconds", estimate.get("estimated_duration")
    )
    if estimated_duration is None:
        return 1.0
    try:
        estimated_duration = float(estimated_duration)
    except (TypeError, ValueError) as exc:
        raise AddisAPIError("Addis returned an invalid estimated narration duration.") from exc
    if estimated_duration <= 0 or scene_duration <= 0:
        raise AddisAPIError("Narration duration estimates must be positive.")
    return 1.0


def quote_narration(scene_ids: set[str] | None = None) -> list[dict[str, Any]]:
    config = load_config()
    if config["providers"]["narration"] != "addis":
        raise ValueError("Cost estimates are only available for the Addis narration provider.")
    storyboard = load_storyboard()
    cache = AssetCache(config["paths"]["cache"])
    scenes = _selected_scenes(storyboard, scene_ids)
    pending = _pending_scenes(scenes, config, cache, "addis")
    if not pending:
        return []

    client = _addis_client(config)
    voice_id = _check_voice(client, config)
    estimates = []
    for scene, _output, _cached_scene in pending:
        text = scene.get("narration_am")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"Amharic narration is missing for {scene['id']}.")
        estimate = client.estimate(
            text,
            voice_id,
            config["narration"]["language"],
            config["narration"]["output_format"],
        )
        if estimate.get("can_generate", estimate.get("canGenerate", False)) is not True:
            raise AddisAPIError(f"Addis reports insufficient balance for {scene['id']}.")
        estimates.append(
            {
                "scene_id": scene["id"],
                "title": scene["title"],
                "estimated_cost": estimate.get("estimated_cost", estimate.get("estimatedCost")),
                "currency": estimate.get("currency", "ETB"),
                "estimated_duration_seconds": estimate.get(
                    "estimated_duration_seconds", estimate.get("estimated_duration")
                ),
                "recommended_speed": _recommended_speed(float(scene["duration"]), estimate),
            }
        )
    return estimates


def list_amharic_voices() -> list[dict[str, Any]]:
    config = load_config()
    if config["providers"]["narration"] != "addis":
        raise ValueError("Voice listing is only available for the Addis narration provider.")
    return _addis_client(config).list_voices(config["narration"]["language"])


def _gemini_client(config: dict) -> GeminiTTSClient:
    import os

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing. Add it to the local .env file before generating narration."
        )
    narration = config["narration"]
    return GeminiTTSClient(
        api_key=api_key,
        model=narration["model"],
        voice_name=narration["voice_name"],
        voice_style=narration["voice_style"],
        sample_rate=int(narration["sample_rate"]),
        language=narration.get("language"),
    )


def _fallback_provider(config: dict) -> str | None:
    fallback = str(config.get("narration", {}).get("fallback") or "").strip().lower()
    if fallback in {"", "none", "null"}:
        return None
    return fallback


def generate_narration(
    scene_ids: set[str] | None = None, approve_cost: bool = False
) -> list[str]:
    config = load_config()
    provider = config["providers"]["narration"]
    storyboard = load_storyboard()
    scenes = _selected_scenes(storyboard, scene_ids)
    cache = AssetCache(config["paths"]["cache"])
    pending = _pending_scenes(scenes, config, cache, provider)
    if not pending:
        print(f"[narration] All {len(scenes)} scene(s) already have valid audio.", flush=True)
        return [str(PROJECT_ROOT / scene["output_paths"]["narration"]) for scene in scenes]

    run_id = new_run_id()
    if provider == "mock":
        for scene, output, cached_scene in pending:
            write_mock_wav(output, float(scene["duration"]))
            cache.mark_current("narration", scene["id"], cached_scene, str(output))
            log_run(
                {
                    "run_id": run_id,
                    "stage": "narration",
                    "scene_id": scene["id"],
                    "provider": provider,
                    "model": "silence-tone-placeholder",
                    "parameters": {"duration": scene["duration"]},
                    "success": True,
                    "output_path": str(output),
                    "estimated_cost": "0",
                }
            )
        return [str(PROJECT_ROOT / scene["output_paths"]["narration"]) for scene in scenes]

    if provider == "gemini":
        return _generate_gemini_batch(pending, scenes, config, cache, run_id, approve_cost)

    if provider != "addis":
        raise ValueError(f"Unknown narration provider: {provider}")

    fallback = _fallback_provider(config)
    try:
        estimates = quote_narration({scene["id"] for scene, _output, _cached in pending})
    except AddisAPIError as exc:
        if fallback != "gemini":
            raise
        print(f"[narration] Addis is unavailable ({exc}). Falling back to Gemini TTS.", flush=True)
        gemini_pending = [
            (scene, output, _narration_cache_scene(scene, config, "gemini"))
            for scene, output, _cached in pending
        ]
        return _generate_gemini_batch(gemini_pending, scenes, config, cache, run_id, approve_cost)

    if not approve_cost:
        raise CostApprovalRequired(estimates)

    client = _addis_client(config)
    voice_id = _check_voice(client, config)
    speeds = {estimate["scene_id"]: estimate["recommended_speed"] for estimate in estimates}
    gemini_client = None
    total = len(pending)
    for index, (scene, output, cached_scene) in enumerate(pending, start=1):
        text = scene.get("narration_am")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"Amharic narration is missing for {scene['id']}.")
        request_id = hashlib.sha256(
            "\0".join(
                [
                    scene["id"],
                    text,
                    voice_id,
                    config["narration"]["language"],
                    config["narration"]["output_format"],
                    str(speeds[scene["id"]]),
                ]
            ).encode("utf-8")
        ).hexdigest()
        started = time.perf_counter()
        try:
            report("narration", index, total, scene["id"], scene.get("title", scene["id"]), "Addis Amharic TTS")
            clip = client.generate(
                text,
                voice_id,
                config["narration"]["language"],
                config["narration"]["output_format"],
                request_id,
                speed=speeds[scene["id"]],
                max_retries=int(config.get("generation", {}).get("retries", 3)),
                retry_base_seconds=float(config.get("generation", {}).get("retry_base_seconds", 1)),
            )
            client.save_audio(clip, output, config["narration"]["output_format"])
            apply_speaking_pace(output, _speaking_pace(config))
            _scene_audio_duration(scene, output, config, provider)
        except (AddisAPIError, NarrationDurationError) as exc:
            if isinstance(exc, NarrationDurationError) or fallback != "gemini":
                log_run(
                    {
                        "run_id": run_id,
                        "stage": "narration",
                        "scene_id": scene["id"],
                        "provider": provider,
                        "model": voice_id,
                        "success": False,
                        "output_path": str(output),
                        "error": str(exc),
                    }
                )
                raise
            print(
                f"[narration] Addis failed for {scene['id']} ({exc}). "
                "Falling back to Gemini TTS for this scene.",
                flush=True,
            )
            if gemini_client is None:
                gemini_client = _gemini_client(config)
            _write_gemini_clip(
                gemini_client,
                scene,
                output,
                _narration_cache_scene(scene, config, "gemini"),
                config,
                cache,
                run_id,
            )
            continue
        cache.mark_current("narration", scene["id"], cached_scene, str(output))
        log_run(
            {
                "run_id": run_id,
                "stage": "narration",
                "scene_id": scene["id"],
                "provider": provider,
                "model": voice_id,
                "parameters": {
                    "language": config["narration"]["language"],
                    "output_format": config["narration"]["output_format"],
                    "character_count": len(text),
                    "speed": speeds[scene["id"]],
                },
                "latency_ms": round((time.perf_counter() - started) * 1000),
                "success": True,
                "output_path": str(output),
                "clip_id": clip.get("id"),
                "usage": clip.get("usage", {}),
            }
        )
    return [str(PROJECT_ROOT / scene["output_paths"]["narration"]) for scene in scenes]


def _write_gemini_clip(
    client: GeminiTTSClient,
    scene: dict,
    output: Path,
    cached_scene: dict,
    config: dict,
    cache: AssetCache,
    run_id: str,
) -> None:
    text = scene.get("narration_am")
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f"Amharic narration is missing for {scene['id']}.")
    started = time.perf_counter()
    audio = client.generate(text)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(audio)
    try:
        _scene_audio_duration(scene, output, config, "gemini")
    except AddisAPIError as exc:
        log_run(
            {
                "run_id": run_id,
                "stage": "narration",
                "scene_id": scene["id"],
                "provider": "gemini",
                "model": config["narration"]["model"],
                "success": False,
                "output_path": str(output),
                "error": str(exc),
            }
        )
        raise
    cache.mark_current("narration", scene["id"], cached_scene, str(output))
    log_run(
        {
            "run_id": run_id,
            "stage": "narration",
            "scene_id": scene["id"],
            "provider": "gemini",
            "model": config["narration"]["model"],
            "parameters": {
                "language": config["narration"]["language"],
                "voice_name": config["narration"]["voice_name"],
                "voice_style": config["narration"]["voice_style"],
                "sample_rate": config["narration"]["sample_rate"],
                "character_count": len(text),
            },
            "latency_ms": round((time.perf_counter() - started) * 1000),
            "success": True,
            "output_path": str(output),
        }
    )


def _generate_gemini_batch(
    pending: list[tuple[dict, Path, dict]],
    scenes: list[dict],
    config: dict,
    cache: AssetCache,
    run_id: str,
    approve_cost: bool,
) -> list[str]:
    if not approve_cost:
        raise NarrationGenerationApprovalRequired()
    client = _gemini_client(config)
    total = len(pending)
    for index, (scene, output, cached_scene) in enumerate(pending, start=1):
        report("narration", index, total, scene["id"], scene.get("title", scene["id"]), "Gemini Amharic TTS")
        _write_gemini_clip(client, scene, output, cached_scene, config, cache, run_id)
    return [str(PROJECT_ROOT / scene["output_paths"]["narration"]) for scene in scenes]
