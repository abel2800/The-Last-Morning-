from __future__ import annotations

import wave
from pathlib import Path
from typing import Any

from .addis import AddisAPIError, AddisAssistantClient, wav_duration_seconds
from .config import PROJECT_ROOT, load_config
from .gemini_tts import GeminiTTSClient
from .shots import get_ffmpeg, load_storyboard
from .video_providers import GeminiOmniVideoProvider, clip_duration_seconds, character_animation_prompt


SAMPLE_AMHARIC = "በጉራጌ ውብ ኮረብታዎች ላይ አንድ ትንሽ ሕይወት ተጀመረ።"


def _probe_dir() -> Path:
    path = PROJECT_ROOT / "outputs" / "probes"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _wav_info(path: Path) -> dict[str, Any]:
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        frames = handle.getnframes()
        channels = handle.getnchannels()
    duration = frames / rate if rate else 0.0
    return {
        "path": str(path),
        "duration_seconds": round(duration, 3),
        "sample_rate": rate,
        "channels": channels,
        "bytes": path.stat().st_size,
        "natural_pace": 1.2 <= duration <= 8.0,
    }


def probe_addis() -> dict[str, Any]:
    config = load_config()
    client = AddisAssistantClient(timeout=int(config["narration"]["timeout_seconds"]))
    voices = client.list_voices(config["narration"]["language"])
    available = [
        voice.get("id")
        for voice in voices
        if voice.get("is_available", voice.get("isAvailable", False)) is True
    ]
    voice_id = config["narration"]["voice_id"]
    estimate = client.estimate(
        SAMPLE_AMHARIC,
        voice_id,
        config["narration"]["language"],
        config["narration"]["output_format"],
    )
    clip = client.generate(
        SAMPLE_AMHARIC,
        voice_id,
        config["narration"]["language"],
        config["narration"]["output_format"],
        "probe-addis-amharic",
        speed=1.0,
    )
    output = _probe_dir() / "addis_amharic.wav"
    client.save_audio(clip, output, config["narration"]["output_format"])
    info = _wav_info(output)
    return {
        "provider": "addis",
        "ok": True,
        "voice_id": voice_id,
        "available_voices": available,
        "estimated_cost": estimate.get("estimated_cost", estimate.get("estimatedCost")),
        "currency": estimate.get("currency", "ETB"),
        **info,
    }


def probe_gemini() -> dict[str, Any]:
    import os

    config = load_config()
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing.")
    narration = config["narration"]
    client = GeminiTTSClient(
        api_key=api_key,
        model=narration["model"],
        voice_name=narration["voice_name"],
        voice_style=narration["voice_style"],
        sample_rate=int(narration["sample_rate"]),
        language=narration.get("language"),
    )
    audio = client.generate(SAMPLE_AMHARIC)
    output = _probe_dir() / "gemini_amharic.wav"
    output.write_bytes(audio)
    duration = wav_duration_seconds(output, int(narration["sample_rate"]))
    info = _wav_info(output)
    info["duration_seconds"] = round(duration, 3)
    return {"provider": "gemini", "ok": True, "voice_name": narration["voice_name"], **info}


def probe_video(scene_id: str = "scene_01") -> dict[str, Any]:
    config = load_config()
    storyboard = load_storyboard()
    scene = next((item for item in storyboard["scenes"] if item["id"] == scene_id), None)
    if scene is None:
        raise ValueError(f"Unknown scene ID: {scene_id}")
    keyframe = PROJECT_ROOT / scene["output_paths"]["keyframe"]
    duration = clip_duration_seconds(scene["duration"])
    output = _probe_dir() / f"{scene_id}_i2v.mp4"
    provider = GeminiOmniVideoProvider(
        model=str((config.get("video") or {}).get("model") or "gemini-omni-1.2-flash"),
        timeout_seconds=int((config.get("video") or {}).get("timeout_seconds") or 300),
        aspect_ratio="16:9",
        resolution=str((config.get("video") or {}).get("resolution") or "1080p"),
    )
    prompt = character_animation_prompt(scene, storyboard.get("characters") or {})
    path = provider.generate(str(keyframe), prompt, str(output), duration)
    ffmpeg = get_ffmpeg()
    import subprocess

    probe = subprocess.run(
        [ffmpeg, "-i", path],
        capture_output=True,
        text=True,
    )
    return {
        "provider": "gemini_omni",
        "ok": Path(path).is_file() and Path(path).stat().st_size > 1000,
        "path": path,
        "bytes": Path(path).stat().st_size,
        "requested_duration": duration,
        "ffmpeg_info": (probe.stderr or "")[-800:],
    }


def recommend_narration_provider(addis: dict[str, Any] | None, gemini: dict[str, Any] | None) -> str:
    if addis and addis.get("ok") and addis.get("natural_pace"):
        return "addis"
    if gemini and gemini.get("ok") and gemini.get("natural_pace"):
        return "gemini"
    if addis and addis.get("ok"):
        return "addis"
    if gemini and gemini.get("ok"):
        return "gemini"
    return "none"
