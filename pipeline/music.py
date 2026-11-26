import json
import math
import struct
import wave

from .config import PROJECT_ROOT, load_config
from .logger import log_run, new_run_id


def load_storyboard() -> dict:
    with (PROJECT_ROOT / "storyboard.json").open("r", encoding="utf-8") as handle:
        return json.load(handle)


def generate_fallback_music(output_path, duration: float = 85.0) -> str:
    output = PROJECT_ROOT / output_path
    output.parent.mkdir(parents=True, exist_ok=True)
    sample_rate = 22050
    frames = int(sample_rate * duration)
    chords = [130.81, 146.83, 164.81, 174.61]
    with wave.open(str(output), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        for index in range(frames):
            t = index / sample_rate
            progress = t / max(duration, 1)
            root = chords[min(len(chords) - 1, int(progress * len(chords)))]
            fade_in = min(1.0, t / 3)
            fade_out = min(1.0, (duration - t) / 4)
            envelope = max(0.0, min(fade_in, fade_out))
            value = (
                math.sin(2 * math.pi * root * t)
                + 0.45 * math.sin(2 * math.pi * root * 1.5 * t)
                + 0.25 * math.sin(2 * math.pi * root * 2 * t)
            )
            sample = int(1800 * envelope * value)
            handle.writeframesraw(struct.pack("<h", max(-32768, min(32767, sample))))
    return str(output)


def generate_music() -> str:
    config = load_config()
    storyboard = load_storyboard()
    duration = sum(float(scene["duration"]) for scene in storyboard["scenes"])
    output_path = PROJECT_ROOT / "assets" / "music" / "meskel_fallback.wav"
    if output_path.is_file() and output_path.stat().st_size > 0:
        print("[music] Reusing existing background track.", flush=True)
        return str(output_path)
    if str(config.get("providers", {}).get("music") or "") not in {"local_fallback", "mock", ""}:
        print(
            "[music] ACE-Step and other music APIs are not configured in this project. "
            "Using the original local fallback score.",
            flush=True,
        )
    output = generate_fallback_music("assets/music/meskel_fallback.wav", duration)
    log_run({"run_id": new_run_id(), "stage": "music", "provider": "local_fallback",
             "model": "original-sine-composition", "parameters": {"duration": duration},
             "success": True, "output_path": output, "estimated_cost": "0"})
    return output
