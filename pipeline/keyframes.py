import hashlib
import json
from pathlib import Path
from typing import Iterable

from .cache import AssetCache
from .config import PROJECT_ROOT, load_config
from .logger import log_run, new_run_id
from .providers import ProviderError, image_provider, retry_call


def load_storyboard() -> dict:
    with (PROJECT_ROOT / "storyboard.json").open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _image_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def generate_keyframes(scene_ids: Iterable[str] | None = None) -> list[str]:
    config = load_config()
    storyboard = load_storyboard()
    cache = AssetCache(config["paths"]["cache"])
    provider_name = config["providers"]["image"]
    provider = image_provider(provider_name)
    run_id = new_run_id()
    generated: list[str] = []
    selected = set(scene_ids) if scene_ids else None

    for scene in storyboard["scenes"]:
        if selected is not None and scene["id"] not in selected:
            continue
        output_path = PROJECT_ROOT / scene["output_paths"]["keyframe"]
        scene_for_cache = dict(scene)
        scene_for_cache["cache_context"] = {"provider": provider_name}
        if provider_name == "provided":
            if not output_path.is_file():
                raise ProviderError(f"Provided keyframe is missing: {output_path}")
            scene_for_cache["cache_context"]["image_sha256"] = _image_hash(output_path)
        if cache.is_current("keyframes", scene["id"], scene_for_cache):
            output_path = cache.data["keyframes"][scene["id"]]["output_path"]
            if Path(output_path).exists():
                generated.append(output_path)
                continue

        started = __import__("time").perf_counter()
        try:
            result = retry_call(
                lambda: provider.generate(
                    scene["image_prompt"],
                    str(output_path),
                    scene["generation_settings"],
                ),
                max_attempts=config["generation"]["retries"],
                base_seconds=config["generation"]["retry_base_seconds"],
            )
            cache.mark_current("keyframes", scene["id"], scene_for_cache, str(output_path))
            log_run(
                {
                    "run_id": run_id,
                    "stage": "keyframes",
                    "scene_id": scene["id"],
                    "provider": provider_name,
                    "model": "mock" if provider_name == "mock" else None,
                    "parameters": {"prompt": scene["image_prompt"], "settings": scene["generation_settings"]},
                    "seed": scene["generation_settings"].get("seed"),
                    "latency_ms": round((__import__("time").perf_counter() - started) * 1000),
                    "success": True,
                    "output_path": result,
                }
            )
            generated.append(result)
        except ProviderError as exc:
            log_run(
                {
                    "run_id": run_id,
                    "stage": "keyframes",
                    "scene_id": scene["id"],
                    "provider": provider_name,
                    "model": "mock" if provider_name == "mock" else None,
                    "parameters": {"prompt": scene["image_prompt"], "settings": scene["generation_settings"]},
                    "latency_ms": round((__import__("time").perf_counter() - started) * 1000),
                    "success": False,
                    "error": str(exc),
                }
            )
            raise

    return generated
