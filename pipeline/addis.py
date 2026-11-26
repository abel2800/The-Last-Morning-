import base64
import io
import json
import os
import random
import time
import wave
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


API_ROOT = "https://api.addisassistant.com/api/v1"
# Cloudflare Error 1010 bans Python-urllib's default User-Agent on this API.
USER_AGENT = "addisai-python/1.0"


class AddisAPIError(RuntimeError):
    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        error_code: str | None = None,
        retry_after_seconds: float | None = None,
    ):
        self.status_code = status_code
        self.error_code = error_code
        self.retry_after_seconds = retry_after_seconds
        super().__init__(message)


class AddisAssistantClient:
    def __init__(self, api_key: str | None = None, timeout: int = 90):
        self.api_key = api_key or os.getenv("ADDIS_API_KEY")
        self.timeout = timeout
        if not self.api_key:
            raise AddisAPIError("ADDIS_API_KEY is missing. Add your key to the ignored .env file.")

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
            "x-api-key": self.api_key or "",
        }
        if extra:
            headers.update(extra)
        return headers

    def _request_json(self, method: str, endpoint: str, payload: dict[str, Any] | None = None) -> Any:
        headers = self._headers()
        body = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = Request(f"{API_ROOT}{endpoint}", data=body, headers=headers, method=method)
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            body = exc.read()
            error_payload: Any = None
            try:
                error_payload = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                error_payload = body.decode("utf-8", errors="replace").strip()[:400]
            error = error_payload.get("error") if isinstance(error_payload, dict) else None
            error_code = error.get("code") if isinstance(error, dict) else None
            detail = (
                error.get("message")
                if isinstance(error, dict)
                else error_payload.get("message")
                if isinstance(error_payload, dict)
                else error_payload
            )
            if detail and self.api_key:
                detail = str(detail).replace(self.api_key, "[redacted]")
            if not detail:
                detail = str(exc.reason or "the server returned no error details")
            retry_after = self._retry_after_seconds(
                error_payload,
                exc.headers.get("Retry-After") if exc.headers else None,
            )
            request_id = exc.headers.get("x-request-id") if exc.headers else None
            parts = [f"Addis API returned HTTP {exc.code}"]
            if error_code:
                parts.append(f" ({error_code})")
            parts.append(f": {detail}")
            if request_id:
                parts.append(f" [request ID {request_id}]")
            raise AddisAPIError(
                "".join(parts),
                status_code=exc.code,
                error_code=str(error_code) if error_code else None,
                retry_after_seconds=retry_after,
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise AddisAPIError(f"Could not reach Addis API: {exc}") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AddisAPIError("Addis API returned invalid JSON.") from exc

    @staticmethod
    def _retry_after_seconds(payload: Any, header: str | None = None) -> float | None:
        if header:
            try:
                return max(0.0, float(header))
            except ValueError:
                pass
        if not isinstance(payload, dict):
            return None
        nested = payload.get("error")
        for source in (payload, nested if isinstance(nested, dict) else {}):
            for key in ("retry_after_ms", "retryAfterMs"):
                try:
                    return max(0.0, float(source[key]) / 1000)
                except (KeyError, TypeError, ValueError):
                    pass
            for key in ("retry_after_seconds", "retry_after", "retryAfterSeconds", "retryAfter"):
                try:
                    return max(0.0, float(source[key]))
                except (KeyError, TypeError, ValueError):
                    pass
        return None

    @staticmethod
    def _data(response: Any) -> Any:
        if not isinstance(response, dict):
            raise AddisAPIError("Addis API returned an unexpected response.")
        if response.get("success") is False or response.get("status") == "error" or (
            response.get("error") and "data" not in response
        ):
            error = response.get("error")
            if isinstance(error, dict):
                message = error.get("message") or "request failed"
                code = error.get("code")
            else:
                message = response.get("message") or error or "request failed"
                code = response.get("code")
            raise AddisAPIError(
                f"Addis API request failed{f' ({code})' if code else ''}: {message}",
                error_code=str(code) if code else None,
                retry_after_seconds=AddisAssistantClient._retry_after_seconds(response),
            )
        return response.get("data", response)

    def list_voices(self, language: str = "am") -> list[dict[str, Any]]:
        response = self._request_json("GET", f"/voice/voices?language={language}")
        data = self._data(response)
        if isinstance(data, dict):
            data = data.get("voices")
        if not isinstance(data, list):
            raise AddisAPIError("Addis voice catalog response did not contain a voice list.")
        return [voice for voice in data if isinstance(voice, dict)]

    def estimate(self, text: str, voice_id: str, language: str, output_format: str) -> dict[str, Any]:
        response = self._request_json(
            "POST",
            "/voice/estimate",
            {
                "text": text,
                "voice_id": voice_id,
                "language": language,
                "output_format": output_format,
            },
        )
        data = self._data(response)
        if not isinstance(data, dict):
            raise AddisAPIError("Addis cost estimate response was malformed.")
        return data

    def generate(
        self,
        text: str,
        voice_id: str,
        language: str,
        output_format: str,
        client_request_id: str,
        speed: float = 1.0,
        max_retries: int = 3,
        retry_base_seconds: float = 1.0,
    ) -> dict[str, Any]:
        payload = {
            "text": text,
            "voice_id": voice_id,
            "language": language,
            "output_format": output_format,
            "client_request_id": client_request_id,
        }
        if speed != 1.0:
            payload["speed"] = speed
        if max_retries < 0:
            raise ValueError("max_retries must be non-negative.")
        for attempt in range(max_retries + 1):
            try:
                data = self._data(self._request_json("POST", "/voice/generations", payload))
            except AddisAPIError as exc:
                retryable = (
                    exc.error_code in {"generation_in_progress", "request_in_progress"}
                    or exc.status_code in {429, 500, 503}
                    or (exc.status_code is None and str(exc).startswith("Could not reach Addis API:"))
                )
                if not retryable or attempt >= max_retries:
                    raise
                delay = exc.retry_after_seconds
            else:
                if not isinstance(data, dict):
                    raise AddisAPIError("Addis voice generation response was malformed.")
                status = str(data.get("status", "")).lower().replace("-", "_")
                if status not in {"queued", "pending", "processing", "in_progress"}:
                    return data
                if attempt >= max_retries:
                    raise AddisAPIError(
                        f"Addis voice generation is still {status} after {attempt + 1} attempts.",
                        error_code="generation_in_progress",
                    )
                delay = self._retry_after_seconds(data)

            if delay is None:
                delay = min(retry_base_seconds * (2**attempt), 30.0)
                delay += random.uniform(0.0, min(0.25, delay * 0.1))
            time.sleep(min(max(delay, 0.0), 30.0))
        raise AddisAPIError("Addis voice generation did not complete.")

    def save_audio(
        self,
        clip: dict[str, Any],
        output_path: Path,
        output_format: str = "wav_44100",
    ) -> None:
        expected_sample_rate = {"wav_44100": 44100, "pcm_16000": 16000}.get(output_format)
        if expected_sample_rate is None or output_path.suffix.lower() != ".wav":
            raise AddisAPIError(
                f"Output format {output_format!r} is not supported for WAV narration files."
            )
        audio_url = clip.get("audio_data_url") or clip.get("audio_url") or clip.get("audioUrl")
        if not isinstance(audio_url, str) or not audio_url:
            raise AddisAPIError("Addis response did not include a downloadable audio URL.")

        if audio_url.startswith("data:"):
            header, separator, encoded = audio_url.partition(",")
            if not separator or ";base64" not in header:
                raise AddisAPIError("Addis returned an unsupported audio data URL.")
            mime_type = header[5:].split(";", 1)[0].lower()
            if mime_type not in {"audio/wav", "audio/wave", "audio/x-wav", "application/octet-stream"}:
                raise AddisAPIError(f"Addis returned unexpected audio MIME type: {mime_type or 'unknown'}.")
            try:
                audio = base64.b64decode(encoded, validate=True)
            except ValueError as exc:
                raise AddisAPIError("Addis returned invalid inline audio data.") from exc
        else:
            audio = self._download_audio_url(audio_url)

        if not audio:
            raise AddisAPIError("Addis returned an empty audio clip.")
        wav_duration_seconds(audio, expected_sample_rate)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = output_path.with_name(output_path.name + ".tmp")
        temporary_path.write_bytes(audio)
        temporary_path.replace(output_path)

    def _download_audio_url(self, audio_url: str, attempts: int = 3) -> bytes:
        parsed = urlparse(audio_url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise AddisAPIError("Addis returned an unsafe audio download URL.")
        headers = {"Accept": "audio/wav, application/octet-stream", "User-Agent": USER_AGENT}
        last_error: Exception | None = None
        for attempt in range(max(1, attempts)):
            try:
                download = Request(audio_url, headers=headers, method="GET")
                with urlopen(download, timeout=self.timeout) as response:
                    if urlparse(response.geturl()).scheme != "https":
                        raise AddisAPIError("Addis audio download redirected to a non-HTTPS URL.")
                    response_headers = getattr(response, "headers", None)
                    mime_type = (
                        response_headers.get_content_type()
                        if response_headers and hasattr(response_headers, "get_content_type")
                        else None
                    )
                    if mime_type and mime_type not in {
                        "audio/wav",
                        "audio/wave",
                        "audio/x-wav",
                        "application/octet-stream",
                    }:
                        raise AddisAPIError(f"Addis returned unexpected audio MIME type: {mime_type}.")
                    audio = response.read()
                if audio:
                    return audio
                last_error = AddisAPIError("Addis returned an empty audio clip.")
            except AddisAPIError:
                raise
            except (HTTPError, URLError, TimeoutError) as exc:
                last_error = exc
            if attempt + 1 < attempts:
                time.sleep(min(2**attempt, 8.0))
        raise AddisAPIError(f"Could not download Addis audio: {last_error}") from last_error


def wav_duration_seconds(
    source: bytes | Path, expected_sample_rate: int | None = None
) -> float:
    handle = io.BytesIO(source) if isinstance(source, bytes) else str(source)
    try:
        with wave.open(handle, "rb") as audio_file:
            sample_rate = audio_file.getframerate()
            frame_count = audio_file.getnframes()
            if audio_file.getnchannels() < 1 or frame_count <= 0 or sample_rate <= 0:
                raise AddisAPIError("Narration WAV contains no playable audio frames.")
            if expected_sample_rate is not None and sample_rate != expected_sample_rate:
                raise AddisAPIError(
                    f"Narration WAV sample rate is {sample_rate} Hz; expected {expected_sample_rate} Hz."
                )
            return frame_count / sample_rate
    except (wave.Error, EOFError, OSError) as exc:
        raise AddisAPIError(f"Narration audio is not a valid WAV file: {exc}") from exc
