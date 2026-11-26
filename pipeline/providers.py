import os
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class ProviderError(RuntimeError):
    pass


def retry_call(operation, max_attempts: int = 3, base_seconds: float = 1.0):
    for attempt in range(1, max_attempts + 1):
        try:
            return operation()
        except ProviderError:
            if attempt == max_attempts:
                raise
            time.sleep(base_seconds * (2 ** (attempt - 1)))


class ImageProvider(ABC):
    @abstractmethod
    def generate(self, prompt: str, output_path: str, settings: dict[str, Any] | None = None) -> str:
        raise NotImplementedError


class MockImageProvider(ImageProvider):
    def generate(self, prompt: str, output_path: str, settings: dict[str, Any] | None = None) -> str:
        del prompt
        del settings
        from .utils import write_mock_png

        return write_mock_png(output_path)


class ExistingImageProvider(ImageProvider):
    def generate(self, prompt: str, output_path: str, settings: dict[str, Any] | None = None) -> str:
        del prompt
        del settings
        image_path = Path(output_path)
        if not image_path.is_file() or image_path.stat().st_size == 0:
            raise ProviderError(f"Provided keyframe is missing or empty: {image_path}")
        return str(image_path)


class CloudflareImageProvider(ImageProvider):
    def generate(self, prompt: str, output_path: str, settings: dict[str, Any] | None = None) -> str:
        account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID")
        token = os.getenv("CLOUDFLARE_API_TOKEN")
        model = os.getenv("CLOUDFLARE_IMAGE_MODEL")
        if not account_id or not token or not model:
            raise ProviderError("Cloudflare image credentials or model are not configured.")
        raise ProviderError(
            "Cloudflare image adapter is not executed because the live endpoint contract "
            "and model availability must be verified before use."
        )


def image_provider(name: str) -> ImageProvider:
    providers = {
        "mock": MockImageProvider,
        "provided": ExistingImageProvider,
    }
    provider_class = providers.get(name.lower())
    if provider_class:
        return provider_class()
    if name.lower() in {"cloudflare", "cloudflare_workers_ai"}:
        return CloudflareImageProvider()
    raise ProviderError(f"Unknown image provider: {name}")
