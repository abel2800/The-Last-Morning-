import json
import shutil
import subprocess
from pathlib import Path

from .config import PROJECT_ROOT, load_config
from .logger import log_run, new_run_id
from .addis import wav_duration_seconds
from .shots import generate_shots, get_ffmpeg


def load_storyboard() -> dict:
    with (PROJECT_ROOT / "storyboard.json").open("r", encoding="utf-8") as handle:
        return json.load(handle)


def escape_filter_path(path: Path) -> str:
    return path.as_posix().replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def _subtitle_style(config: dict, height: int) -> str:
    subtitle_config = config.get("subtitles") or {}
    if height >= 1080:
        font_size = int(subtitle_config.get("font_size_1080p") or 36)
    elif height >= 720:
        font_size = int(subtitle_config.get("font_size_720p") or 28)
    else:
        font_size = int(subtitle_config.get("font_size_480p") or 22)
    font_name = str(subtitle_config.get("font_name") or "Arial")
    margin_v = int(subtitle_config.get("margin_v") or 54)
    return (
        f"FontName={font_name},FontSize={font_size},"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H80000000,BackColour=&H80000000,"
        "BorderStyle=1,Outline=2,Shadow=1,Alignment=2,"
        f"MarginV={margin_v},MarginL=110,MarginR=110"
    )


def portrait_filtergraph(fps: int, subtitles: Path, config: dict | None = None) -> str:
    config = config or {}
    style = _subtitle_style(config, 1920)
    return (
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
        f"crop=1080:1920,fps={fps}[canvas];"
        f"[canvas]subtitles='{escape_filter_path(subtitles)}':force_style='{style}'[v]"
    )


def landscape_filtergraph(fps: int, subtitles: Path, config: dict | None = None) -> str:
    config = config or {}
    style = _subtitle_style(config, 1080)
    return (
        "[0:v]scale=1920:1080:force_original_aspect_ratio=increase,"
        f"crop=1920:1080,fps={fps}[canvas];"
        f"[canvas]subtitles='{escape_filter_path(subtitles)}':force_style='{style}'[v]"
    )


def subtitle_path(config: dict) -> Path:
    """On-screen captions are always English, even when narration is Amharic."""
    del config
    ass_path = PROJECT_ROOT / "assets" / "subtitles" / "meskel.ass"
    if ass_path.is_file():
        return ass_path
    return PROJECT_ROOT / "assets" / "subtitles" / "meskel.srt"


def concat_demuxer(shots: list[Path], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    list_path = output.parent / "shots_concat.txt"
    list_path.write_text(
        "\n".join(f"file '{shot.as_posix().replace(chr(39), chr(92) + chr(39))}'" for shot in shots),
        encoding="utf-8",
    )


def build_audio_tracks(ffmpeg: str, storyboard: dict) -> tuple[Path, Path]:
    output_dir = PROJECT_ROOT / "assets" / "audio"
    narration_paths = []
    normalized_dir = output_dir / "normalized_narration"
    normalized_dir.mkdir(parents=True, exist_ok=True)
    for scene in storyboard["scenes"]:
        source = PROJECT_ROOT / scene["output_paths"]["narration"]
        normalized = normalized_dir / f"{scene['id']}.wav"
        duration = float(scene["duration"])
        if not source.is_file():
            raise RuntimeError(f"Missing narration audio: {source}")
        audio_duration = wav_duration_seconds(source)
        if audio_duration > duration + 0.05:
            raise RuntimeError(
                f"Narration audio for {scene['id']} is {audio_duration:.2f}s but the scene "
                f"is {duration:.2f}s; refusing to truncate spoken audio."
            )
        command = [
            ffmpeg,
            "-y",
            "-i",
            str(source),
            "-af",
            f"aresample=48000,apad=pad_dur={duration},atrim=duration={duration},asetpts=PTS-STARTPTS",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(normalized),
        ]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"Could not normalize narration for {scene['id']}: {result.stderr[-500:]}")
        narration_paths.append(normalized)
    missing = [str(path) for path in narration_paths if not path.exists()]
    if missing:
        raise RuntimeError("Missing narration audio: " + ", ".join(missing))
    music = PROJECT_ROOT / "assets" / "music" / "meskel_fallback.wav"
    if not music.exists():
        raise RuntimeError(f"Missing background music: {music}")
    combined = output_dir / "full_narration.wav"
    list_path = output_dir / "narration_concat.txt"
    list_path.write_text("\n".join(f"file '{path.as_posix()}'" for path in narration_paths), encoding="utf-8")
    command = [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(list_path), "-c:a", "pcm_s16le", str(combined)]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Could not concatenate narration audio: {result.stderr[-500:]}")
    mixed = output_dir / "mixed.wav"
    total_duration = sum(float(scene["duration"]) for scene in storyboard["scenes"])
    fade_out_start = max(0.0, total_duration - 1.0)
    filter_graph = (
        "[0:a]volume=1.0,aresample=48000[a];"
        "[1:a]volume=0.12,aresample=48000[m];"
        f"[a][m]amix=inputs=2:duration=longest:dropout_transition=2,"
        f"afade=t=in:d=1,afade=t=out:st={fade_out_start}:d=1,"
        "loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
    )
    command = [
        ffmpeg, "-y", "-i", str(combined), "-i", str(music),
        "-filter_complex", filter_graph, "-map", "[aout]", "-c:a", "pcm_s16le", str(mixed),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Could not mix narration and music: {result.stderr[-500:]}")
    return combined, mixed


def assemble(aspect: str = "both", require_generated_video: bool = True) -> list[str]:
    if aspect not in {"vertical", "horizontal", "both"}:
        raise ValueError(f"Unsupported assembly aspect: {aspect}")
    config = load_config()
    storyboard = load_storyboard()
    ffmpeg = get_ffmpeg()
    if require_generated_video:
        generate_shots(require_generated_video=True)
    shots = [PROJECT_ROOT / scene["output_paths"]["shot"] for scene in storyboard["scenes"]]
    missing = [str(path) for path in shots if not path.is_file()]
    if missing:
        raise RuntimeError("Missing scene shots. Run narration, music, and shots stages first.")
    _, mixed = build_audio_tracks(ffmpeg, storyboard)
    subtitles = subtitle_path(config)
    if not subtitles.exists():
        raise RuntimeError("Missing subtitles. Run the subtitles stage first.")
    shots_list = PROJECT_ROOT / "assets" / "shots" / "concat.txt"
    shots_list.write_text("\n".join(f"file '{path.as_posix()}'" for path in shots), encoding="utf-8")
    run_id = new_run_id()
    formats = []
    if aspect in {"vertical", "both"}:
        formats.append(("vertical", 1080, 1920, "meskel_vertical.mp4"))
    if aspect in {"horizontal", "both"}:
        formats.append(("horizontal", 1920, 1080, "meskel_horizontal.mp4"))

    outputs: list[str] = []
    for name, width, height, filename in formats:
        output = PROJECT_ROOT / "outputs" / filename
        output.parent.mkdir(parents=True, exist_ok=True)
        filtergraph = (
            portrait_filtergraph(int(config["assembly"]["fps"]), subtitles, config)
            if name == "vertical"
            else landscape_filtergraph(int(config["assembly"]["fps"]), subtitles, config)
        )
        command = [
            ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(shots_list),
            "-i", str(mixed), "-filter_complex", filtergraph, "-map", "[v]",
            "-map", "1:a:0",
            "-c:v", "libx264", "-crf", str(config["assembly"]["crf"]),
            "-preset", "medium", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", config["assembly"]["audio_bitrate"],
            "-t", str(sum(float(scene["duration"]) for scene in storyboard["scenes"])),
            "-movflags", "+faststart", str(output),
        ]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            log_run({"run_id": run_id, "stage": "assembly", "provider": "ffmpeg", "model": "libx264",
                     "parameters": {"aspect": name, "size": [width, height]},
                     "success": False, "error": result.stderr[-2000:]})
            raise RuntimeError(f"Assembly failed for {name}: {result.stderr[-500:]}")
        log_run({"run_id": run_id, "stage": "assembly", "provider": "ffmpeg", "model": "libx264",
                 "parameters": {"aspect": name, "size": [width, height]},
                 "success": True, "output_path": str(output), "estimated_cost": "0"})
        outputs.append(str(output))
        publish_dir = config["paths"].get("publish_video_dir")
        if publish_dir:
            publish_root = PROJECT_ROOT / publish_dir
            publish_root.mkdir(parents=True, exist_ok=True)
            if name == "horizontal" and config["narration"]["language"] == "am":
                shutil.copy2(output, publish_root / "meskel-amharic.mp4")
            else:
                shutil.copy2(
                    output,
                    publish_root / f"meskel-{config['narration']['language']}-{name}.mp4",
                )
    return outputs


def assemble_preview() -> str:
    config = load_config()
    storyboard = load_storyboard()
    ffmpeg = get_ffmpeg()
    shots = [PROJECT_ROOT / scene["output_paths"]["shot"] for scene in storyboard["scenes"]]
    missing = [str(path) for path in shots if not path.is_file()]
    if missing:
        raise RuntimeError("Missing scene shots. Run the shots stage first: " + ", ".join(missing))

    subtitles = PROJECT_ROOT / "assets" / "subtitles" / "meskel.srt"
    if not subtitles.is_file():
        raise RuntimeError("Missing subtitles. Run the subtitles stage first.")

    output = PROJECT_ROOT / "outputs" / "meskel_preview_no_audio.mp4"
    output.parent.mkdir(parents=True, exist_ok=True)
    shots_list = PROJECT_ROOT / "assets" / "shots" / "preview_concat.txt"
    shots_list.write_text(
        "\n".join(f"file '{path.as_posix().replace(chr(39), chr(92) + chr(39))}'" for path in shots),
        encoding="utf-8",
    )
    command = [
        ffmpeg,
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(shots_list),
        "-filter_complex",
        landscape_filtergraph(int(config["assembly"]["fps"]), subtitles, config),
        "-map",
        "[v]",
        "-an",
        "-c:v",
        "libx264",
        "-crf",
        str(config["assembly"]["crf"]),
        "-preset",
        "medium",
        "-pix_fmt",
        "yuv420p",
        "-t",
        str(sum(float(scene["duration"]) for scene in storyboard["scenes"])),
        "-movflags",
        "+faststart",
        str(output),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0 or not output.is_file() or output.stat().st_size == 0:
        error = result.stderr[-1000:] if result.returncode != 0 else "FFmpeg produced no preview file."
        raise RuntimeError(f"Silent preview generation failed: {error[-500:]}")
    publish_dir = config["paths"].get("publish_video_dir")
    if publish_dir:
        published_preview = PROJECT_ROOT / publish_dir / "meskel-preview-no-audio.mp4"
        published_preview.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(output, published_preview)
    log_run(
        {
            "run_id": new_run_id(),
            "stage": "preview",
            "provider": "ffmpeg",
            "model": "libx264",
            "parameters": {"aspect": "horizontal", "size": [1920, 1080], "audio": False},
            "success": True,
            "output_path": str(output),
            "estimated_cost": "0",
        }
    )
    return str(output)
