import base64
import binascii
from typing import Any


class GeminiTTSClient:
    def __init__(
        self,
        api_key: str,
        model: str,
        voice_name: str,
        voice_style: str,
        sample_rate: int,
        language: str | None = None,
    ):
        try:
            from google import genai
        except ImportError as exc:
            raise RuntimeError(
                "Gemini narration requires google-genai. Install project dependencies "
                "with `python -m pip install -r requirements.txt`."
            ) from exc

        self.client = genai.Client(
            api_key=api_key,
            http_options={"api_version": "v1beta"},
        )
        self.model = model
        self.voice_name = voice_name
        self.voice_style = voice_style
        self.sample_rate = sample_rate
        self.language = language

    def generate(self, text: str) -> bytes:
        speech_voice = {"voice": self.voice_name}
        if self.language:
            speech_voice["language"] = self.language
        response = self.client.interactions.create(
            model=self.model,
            input=[
                {
                    "type": "user_input",
                    "content": [
                        {
                            "type": "text",
                            "text": text,
                            "annotations": [
                                {
                                    "type": "speech_metadata",
                                    "style": self.voice_style,
                                }
                            ],
                        }
                    ],
                }
            ],
            response_format={"type": "audio", "sample_rate": self.sample_rate},
            generation_config={"speech_config": [speech_voice]},
        )
        output_audio: Any = getattr(response, "output_audio", None)
        encoded_audio = getattr(output_audio, "data", None)
        if not isinstance(encoded_audio, (str, bytes)) or not encoded_audio:
            raise RuntimeError("Gemini returned no narration audio.")
        try:
            audio = base64.b64decode(encoded_audio, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise RuntimeError("Gemini returned invalid base64 narration audio.") from exc
        if not audio.startswith(b"RIFF") or audio[8:12] != b"WAVE":
            raise RuntimeError("Gemini returned audio that is not a WAV file.")
        return audio
