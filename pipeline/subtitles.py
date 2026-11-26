from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from .addis import wav_duration_seconds
from .config import PROJECT_ROOT, load_config


SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
PHRASE_SPLIT = re.compile(r"(?:,|;|:|\s+—\s+|\s+-\s+|\s+but\s+|\s+and\s+)", re.IGNORECASE)


def format_srt_time(seconds: float) -> str:
    milliseconds = round(max(0.0, seconds) * 1000)
    hours, milliseconds = divmod(milliseconds, 3600000)
    minutes, milliseconds = divmod(milliseconds, 60000)
    secs, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{milliseconds:03}"


def format_ass_time(seconds: float) -> str:
    milliseconds = round(max(0.0, seconds) * 1000)
    hours, milliseconds = divmod(milliseconds, 3600000)
    minutes, milliseconds = divmod(milliseconds, 60000)
    secs, milliseconds = divmod(milliseconds, 1000)
    return f"{hours}:{minutes:02}:{secs:02}.{milliseconds // 10:02}"


def wrap_caption(text: str, width: int = 42, max_lines: int = 2) -> str:
    words = text.split()
    if not words:
        return ""
    lines: list[str] = []
    current: list[str] = []
    for word in words:
        candidate = " ".join(current + [word])
        if current and len(candidate) > width:
            lines.append(" ".join(current))
            current = [word]
        else:
            current.append(word)
    if current:
        lines.append(" ".join(current))
    if len(lines) > max_lines:
        # Keep two readable lines rather than overflowing the frame.
        head = lines[: max_lines - 1]
        tail = " ".join(lines[max_lines - 1 :])
        if len(tail) > width:
            tail = tail[: max(1, width - 1)].rstrip() + "…"
        lines = head + [tail]
    return "\n".join(lines)


def split_caption(text: str, max_chars: int = 42) -> list[str]:
    cleaned = " ".join(str(text).split())
    cleaned = cleaned.replace("...", ".").strip()
    if not cleaned:
        return []
    sentences = [part.strip() for part in SENTENCE_SPLIT.split(cleaned) if part.strip()]
    chunks: list[str] = []
    for sentence in sentences or [cleaned]:
        if len(sentence) <= max_chars * 2:
            chunks.append(sentence)
            continue
        pieces = [part.strip(" ,;") for part in PHRASE_SPLIT.split(sentence) if part.strip(" ,;")]
        buffer = ""
        for piece in pieces or [sentence]:
            candidate = f"{buffer} {piece}".strip() if buffer else piece
            if buffer and len(candidate) > max_chars:
                chunks.append(buffer)
                buffer = piece
            else:
                buffer = candidate
        if buffer:
            chunks.append(buffer)
    return chunks or [cleaned]


def _cue_timings(chunks: list[str], start: float, speech_end: float) -> list[tuple[float, float, str]]:
    weights = [max(1, len(chunk)) for chunk in chunks]
    total_weight = sum(weights)
    span = max(0.35, speech_end - start)
    cues = []
    cursor = start
    gap = 0.06 if len(chunks) > 1 else 0.0
    usable = max(0.3, span - gap * (len(chunks) - 1))
    for index, (chunk, weight) in enumerate(zip(chunks, weights)):
        duration = usable * (weight / total_weight)
        duration = max(0.7, min(duration, 5.5))
        end = min(speech_end, cursor + duration)
        if index == len(chunks) - 1:
            end = speech_end
        if end <= cursor:
            end = min(speech_end, cursor + 0.4)
        cues.append((cursor, end, chunk))
        cursor = min(speech_end, end + gap)
    return cues


def _load_optional_config() -> dict:
    config_path = PROJECT_ROOT / "config.yaml"
    if not config_path.is_file():
        return {}
    return load_config()


def generate_subtitles(language: str = "en", output_path: str | None = None) -> str:
    subtitle_keys = {"en": "narration", "am": "narration_am"}
    if language not in subtitle_keys:
        raise ValueError(f"Unsupported subtitle language: {language}")
    if output_path is None:
        filename = "meskel_am.srt" if language == "am" else "meskel.srt"
        output_path = f"assets/subtitles/{filename}"

    config = _load_optional_config()
    subtitle_config = config.get("subtitles") or {}
    max_chars = int(subtitle_config.get("max_line_chars") or 42)
    max_lines = int(subtitle_config.get("max_lines") or 2)

    with (PROJECT_ROOT / "storyboard.json").open("r", encoding="utf-8") as handle:
        storyboard = json.load(handle)

    srt_lines: list[str] = []
    ass_events: list[str] = []
    current = 0.0
    cue_number = 1
    for scene in storyboard["scenes"]:
        scene_duration = float(scene["duration"])
        scene_end = current + scene_duration
        audio_path = PROJECT_ROOT / scene["output_paths"]["narration"]
        speech_end = scene_end
        if audio_path.is_file():
            speech_duration = wav_duration_seconds(audio_path)
            if speech_duration > scene_duration + 0.05:
                raise ValueError(
                    f"Narration audio for {scene['id']} exceeds its scene duration; "
                    "refusing to write out-of-sync subtitles."
                )
            speech_end = current + min(scene_duration, speech_duration)
        caption = " ".join(str(scene[subtitle_keys[language]]).split())
        chunks = split_caption(caption, max_chars=max_chars) if language == "en" else [caption]
        cues = _cue_timings(chunks, current, speech_end)
        for start, end, chunk in cues:
            wrapped = wrap_caption(chunk, width=max_chars, max_lines=max_lines)
            if not wrapped:
                continue
            if language == "en" and wrapped.count("\n") + 1 > max_lines:
                raise ValueError(
                    f"EN subtitle for {scene['id']} must fit within {max_lines} lines; "
                    "shorten the narration or split the scene."
                )
            srt_lines.extend(
                [
                    str(cue_number),
                    f"{format_srt_time(start)} --> {format_srt_time(end)}",
                    wrapped,
                    "",
                ]
            )
            ass_events.append(
                f"Dialogue: 0,{format_ass_time(start)},{format_ass_time(end)},Default,,0,0,0,,{wrapped.replace(chr(10), r'\N')}"
            )
            cue_number += 1
        current += scene_duration

    output = PROJECT_ROOT / output_path
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(srt_lines), encoding="utf-8")
    if language == "en":
        write_ass_subtitles(output.with_suffix(".ass"), ass_events, config)
    public_subtitles = PROJECT_ROOT / "public" / "subtitles"
    public_subtitles.mkdir(parents=True, exist_ok=True)
    shutil.copy2(output, public_subtitles / output.name)
    return str(output)


def write_ass_subtitles(path: Path, events: list[str], config: dict) -> str:
    subtitle_config = config.get("subtitles") or {}
    font_size = int(subtitle_config.get("font_size_1080p") or 36)
    margin_v = int(subtitle_config.get("margin_v") or 54)
    font_name = str(subtitle_config.get("font_name") or "Arial")
    header = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1920",
        "PlayResY: 1080",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        (
            f"Style: Default,{font_name},{font_size},&H00FFFFFF,&H000000FF,&H80000000,&H80000000,"
            f"0,0,0,0,100,100,0,0,1,2,1,2,110,110,{margin_v},1"
        ),
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        *events,
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(header), encoding="utf-8")
    return str(path)


def burned_subtitle_path(config: dict) -> Path:
    """On-screen captions are always English, even when narration is Amharic."""
    del config
    ass_path = PROJECT_ROOT / "assets" / "subtitles" / "meskel.ass"
    if ass_path.is_file():
        return ass_path
    return PROJECT_ROOT / "assets" / "subtitles" / "meskel.srt"
