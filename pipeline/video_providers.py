from __future__ import annotations

import base64
import binascii
import mimetypes
import os
import random
import time
from pathlib import Path
from typing import Any

from .providers import ProviderError


OMNI_MIN_SECONDS = 3
OMNI_MAX_SECONDS = 15
DEFAULT_VIDEO_MODEL = "gemini-omni-1.2-flash"

IDENTITY_LOCK = (
    "Preserve the exact same animals from the supplied image: brown-and-white cow Mama "
    "and brown-and-white calf Mimi with a distinctive white diamond forehead patch, "
    "pinkish nose, large dark eyes, and consistent body proportions, coat colors, and "
    "markings. Do not add, remove, morph, or duplicate characters. No text, watermark, "
    "logo, or graphic violence."
)

CHARACTER_MOTION = (
    "Animate the characters inside the image. This must be character animation, not a "
    "Ken Burns still: walking with believable alternating leg movement and weight transfer, "
    "head and neck turns, blinking, changing facial expression, ear flicks, tail sway, "
    "breathing, and physically plausible interaction. Characters should look at and react "
    "to each other when both are present. Animate grass, leaves, butterflies, clouds, and "
    "wind. Camera movement is secondary and should stay stable and cinematic."
)


class VideoProviderError(ProviderError):
    pass


class VideoGenerationApprovalRequired(RuntimeError):
    def __init__(self, pending_count: int, model: str):
        self.pending_count = pending_count
        self.model = model
        super().__init__(
            f"{pending_count} image-to-video clip(s) would be generated with {model}. "
            "This uses the Gemini API and may incur charges. Review Google's current "
            "video pricing, then rerun with --approve-cost."
        )


def clip_duration_seconds(
    scene_duration: float,
    min_seconds: int = OMNI_MIN_SECONDS,
    max_seconds: int = OMNI_MAX_SECONDS,
) -> int:
    """Map a storyboard duration onto a duration the video model actually supports."""
    rounded = int(round(float(scene_duration)))
    return max(int(min_seconds), min(int(max_seconds), rounded))


def character_animation_prompt(scene: dict[str, Any], characters: dict[str, Any] | None = None) -> str:
    refs = scene.get("character_references") or []
    appearance_lines = []
    if isinstance(characters, dict):
        for key in refs:
            character = characters.get(key) or {}
            name = character.get("name", key)
            appearance = character.get("appearance")
            if appearance:
                appearance_lines.append(f"{name}: {appearance}")
    identity = " ".join(appearance_lines) if appearance_lines else IDENTITY_LOCK
    direction = str(scene.get("video_prompt") or "").strip()
    environment = str(scene.get("environment") or "").strip()
    lighting = str(scene.get("lighting") or "").strip()
    return (
        f"{CHARACTER_MOTION} {identity} "
        f"Scene: {scene.get('title', '')}. {direction} "
        f"Setting: {environment}. Lighting: {lighting}. "
        "Keep the supplied image as the opening frame. Create a landscape 16:9 clip. "
        "No morphing, flicker, extra limbs, or camera-only motion."
    )


def _decode_inline_media(payload: Any) -> bytes:
    if isinstance(payload, bytes):
        data = payload
    elif isinstance(payload, str) and payload:
        try:
            data = base64.b64decode(payload, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise VideoProviderError("Video provider returned invalid base64 media.") from exc
    else:
        raise VideoProviderError("Video provider returned no video bytes.")
    if not data or len(data) < 32:
        raise VideoProviderError("Video provider returned an empty clip.")
    return data


class MockVideoProvider:
    def generate(
        self,
        image_path: str,
        prompt: str,
        output_path: str,
        duration_seconds: int,
        settings: dict[str, Any] | None = None,
    ) -> str:
        del image_path, prompt, duration_seconds, settings
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Minimal ISO BMFF box so tests can treat this as an MP4 container.
        path.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom")
        return str(path)


class GeminiOmniVideoProvider:
    """Image-to-video via Gemini Omni Flash on the Interactions API (v1beta).

    Official model: gemini-omni-1.2-flash. Veo 3.1 preview models were shut down
    on 2026-10-22 and are not used. Supported clip length is 3-15 seconds.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str = DEFAULT_VIDEO_MODEL,
        timeout_seconds: int = 300,
        retries: int = 3,
        retry_base_seconds: float = 2.0,
        aspect_ratio: str = "16:9",
        resolution: str = "720p",
    ):
        try:
            from google import genai
        except ImportError as exc:
            raise VideoProviderError(
                "Image-to-video requires google-genai. Install project dependencies "
                "with `python -m pip install -r requirements.txt`."
            ) from exc

        key = api_key or os.environ.get("GEMINI_API_KEY")
        if not key:
            raise VideoProviderError(
                "GEMINI_API_KEY is missing. Add it to the local .env file before generating video."
            )
        self.client = genai.Client(
            api_key=key,
            http_options={"api_version": "v1beta", "timeout": 60000},
        )
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.retries = retries
        self.retry_base_seconds = retry_base_seconds
        self.aspect_ratio = aspect_ratio
        self.resolution = resolution

    def generate(
        self,
        image_path: str,
        prompt: str,
        output_path: str,
        duration_seconds: int,
        settings: dict[str, Any] | None = None,
    ) -> str:
        del settings
        source = Path(image_path)
        if not source.is_file() or source.stat().st_size == 0:
            raise VideoProviderError(f"Keyframe is missing or empty: {source}")
        duration = clip_duration_seconds(duration_seconds)
        mime_type = mimetypes.guess_type(str(source))[0] or "image/jpeg"
        if mime_type not in {"image/jpeg", "image/png", "image/webp"}:
            mime_type = "image/jpeg"
        encoded = base64.b64encode(source.read_bytes()).decode("ascii")
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                print(
                    f"[videos] Starting Gemini Omni job ({self.resolution}, {duration}s, "
                    f"attempt {attempt + 1}/{self.retries + 1})...",
                    flush=True,
                )
                interaction = self.client.interactions.create(
                    model=self.model,
                    input=[
                        {"type": "image", "data": encoded, "mime_type": mime_type},
                        {"type": "text", "text": prompt},
                    ],
                    generation_config={"video_config": {"task": "image_to_video"}},
                    response_format={
                        "type": "video",
                        "duration": f"{duration}s",
                        "resolution": self.resolution,
                        "aspect_ratio": self.aspect_ratio,
                    },
                    background=True,
                    store=True,
                    timeout=60,
                )
                interaction = self._wait_for_video(interaction)
                destination = self._save_interaction_video(interaction, output_path)
                print(f"[videos] Saved character clip: {destination}", flush=True)
                return destination
            except VideoProviderError:
                raise
            except Exception as exc:
                last_error = exc
                message = str(exc)
                retryable = any(
                    token in message
                    for token in ("429", "500", "503", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "timeout")
                )
                if not retryable or attempt >= self.retries:
                    raise VideoProviderError(f"Gemini Omni image-to-video failed: {exc}") from exc
                delay = min(self.retry_base_seconds * (2**attempt), 30.0)
                delay += random.uniform(0.0, min(0.25, delay * 0.1))
                time.sleep(delay)
        raise VideoProviderError(f"Gemini Omni image-to-video failed: {last_error}")

    def _save_interaction_video(self, interaction: Any, output_path: str) -> str:
        payload = _video_payload(interaction)
        uri = _video_uri(interaction)
        destination = Path(output_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name + ".tmp")
        if payload:
            temporary.write_bytes(_decode_inline_media(payload))
            temporary.replace(destination)
            return str(destination)
        if not uri:
            raise VideoProviderError(_format_interaction_error(interaction) or "Gemini Omni returned no video.")
        self._download_video_uri(uri, temporary)
        temporary.replace(destination)
        return str(destination)

    def _wait_for_video(self, interaction: Any) -> Any:
        status = str(getattr(interaction, "status", "") or "").lower()
        if status in {"", "completed"} and (_video_payload(interaction) or _video_uri(interaction)):
            return interaction
        pending = {"", "in_progress", "queued", "idle"}
        if status not in pending:
            raise VideoProviderError(_format_interaction_error(interaction))
        interaction_id = getattr(interaction, "id", None)
        if not interaction_id:
            raise VideoProviderError("Gemini Omni started a background job without an interaction id.")
        deadline = time.time() + self.timeout_seconds
        while time.time() < deadline:
            print(f"[videos] Waiting for Gemini Omni ({status or 'queued'})...", flush=True)
            time.sleep(8)
            interaction = self.client.interactions.get(interaction_id, timeout=60)
            status = str(getattr(interaction, "status", "") or "").lower()
            if status == "completed":
                return interaction
            if status not in pending:
                raise VideoProviderError(_format_interaction_error(interaction))
        raise VideoProviderError(
            f"Gemini Omni video generation timed out after {self.timeout_seconds}s."
        )

    def _download_video_uri(self, uri: str, destination: Path) -> None:
        file_name = uri.rstrip("/").split("/")[-1].split(":")[0]
        if not file_name.startswith("files/"):
            file_name = f"files/{file_name}"
        deadline = time.time() + self.timeout_seconds
        while time.time() < deadline:
            info = self.client.files.get(name=file_name)
            state = str(getattr(getattr(info, "state", None), "name", getattr(info, "state", "")) or "")
            print(f"[videos] Waiting for Gemini file {file_name} ({state or 'unknown'})...", flush=True)
            if state.upper() == "ACTIVE":
                self.client.files.download(file=uri, destination=str(destination))
                if not destination.is_file() or destination.stat().st_size == 0:
                    raise VideoProviderError("Gemini Omni file download produced an empty clip.")
                return
            if state.upper() == "FAILED":
                raise VideoProviderError("Gemini Omni file processing failed.")
            time.sleep(5)
        raise VideoProviderError(f"Gemini Omni file download timed out after {self.timeout_seconds}s.")


def _video_uri(interaction: Any) -> str | None:
    video = getattr(interaction, "output_video", None)
    uri = getattr(video, "uri", None) if video is not None else None
    if isinstance(uri, str) and uri:
        return uri
    steps = getattr(interaction, "steps", None) or []
    for step in steps:
        for item in getattr(step, "content", None) or []:
            item_uri = getattr(item, "uri", None) if not isinstance(item, dict) else item.get("uri")
            item_type = getattr(item, "type", None) if not isinstance(item, dict) else item.get("type")
            if item_type == "video" and isinstance(item_uri, str) and item_uri:
                return item_uri
    return None


def _format_interaction_error(interaction: Any) -> str:
    payload = None
    if hasattr(interaction, "model_dump"):
        try:
            payload = interaction.model_dump()
        except Exception:
            payload = None
    if payload is None:
        payload = {
            "status": getattr(interaction, "status", None),
            "error": getattr(interaction, "error", None),
            "id": getattr(interaction, "id", None),
        }
    cleaned = _strip_media_fields(payload)
    errors = cleaned.get("errors") if isinstance(cleaned, dict) else None
    if errors:
        return f"Gemini Omni video generation failed: {errors}"
    return f"Gemini Omni video generation failed: {cleaned}"


def _strip_media_fields(value: Any) -> Any:
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if key in {"data", "image_bytes"} and item:
                cleaned[key] = f"<{len(str(item))} chars omitted>"
            else:
                cleaned[key] = _strip_media_fields(item)
        return cleaned
    if isinstance(value, list):
        return [_strip_media_fields(item) for item in value]
    return value


def _video_payload(interaction: Any) -> Any:
    video = getattr(interaction, "output_video", None)
    payload = getattr(video, "data", None) if video is not None else None
    if payload:
        return payload
    return _video_from_steps(interaction)


def _video_from_steps(interaction: Any) -> Any:
    steps = getattr(interaction, "steps", None) or []
    for step in steps:
        if getattr(step, "type", None) not in {"model_output", "output"}:
            continue
        for item in getattr(step, "content", None) or []:
            if getattr(item, "type", None) == "video":
                return getattr(item, "data", None)
            if isinstance(item, dict) and item.get("type") == "video":
                return item.get("data")
    return None


def video_provider(name: str, config: dict[str, Any] | None = None) -> Any:
    video_config = (config or {}).get("video") or {}
    key = name.lower()
    if key in {"mock", "none"}:
        return MockVideoProvider()
    if key in {"gemini_omni", "gemini", "omni"}:
        generation = (config or {}).get("generation") or {}
        return GeminiOmniVideoProvider(
            model=str(video_config.get("model") or DEFAULT_VIDEO_MODEL),
            timeout_seconds=int(video_config.get("timeout_seconds") or 300),
            retries=int(generation.get("retries") or 3),
            retry_base_seconds=float(generation.get("retry_base_seconds") or 2),
            aspect_ratio=str(video_config.get("aspect_ratio") or "16:9"),
            resolution=str(video_config.get("resolution") or "720p"),
        )
    if key in {"uploaded_or_animated", "uploaded"}:
        raise VideoProviderError(
            "providers.video is still 'uploaded_or_animated', which only imports clips "
            "already on disk. Set providers.video to gemini_omni to generate character "
            "animation with Gemini Omni Flash."
        )
    raise VideoProviderError(f"Unknown video provider: {name}")
