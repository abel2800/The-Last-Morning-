import hashlib
import json
from pathlib import Path
from typing import Any

from .config import resolve_project_path


class AssetCache:
    def __init__(self, path: str | Path = ".pipeline-cache.json"):
        self.path = resolve_project_path(path)
        self.data = self._load()

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {}
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2, sort_keys=True), encoding="utf-8")

    @staticmethod
    def scene_hash(stage: str, scene: dict[str, Any]) -> str:
        relevant_keys = {
            "keyframes": ["image_prompt", "character_references", "environment", "lighting", "aspect_ratio", "generation_settings", "cache_context"],
            "videos": ["video_prompt", "character_references", "camera_direction", "duration", "generation_settings", "cache_context"],
            "shots": ["video_prompt", "character_references", "camera_direction", "duration", "shot_animation", "generation_settings", "cache_context"],
            "narration": ["narration", "narration_am", "generation_settings", "cache_context"],
            "music": ["duration", "title", "visual_description"],
            "assembly": ["duration", "narration", "title_text", "output_paths", "shot_animation"],
        }
        payload = {key: scene.get(key) for key in relevant_keys[stage]}
        encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def is_current(self, stage: str, scene_id: str, scene: dict[str, Any]) -> bool:
        digest = self.scene_hash(stage, scene)
        return self.data.get(stage, {}).get(scene_id, {}).get("hash") == digest

    def mark_current(self, stage: str, scene_id: str, scene: dict[str, Any], output_path: str) -> None:
        digest = self.scene_hash(stage, scene)
        stage_data = self.data.setdefault(stage, {})
        stage_data[scene_id] = {"hash": digest, "output_path": output_path}
        self.save()

    def invalidate(self, stage: str, scene_id: str) -> None:
        if stage in self.data:
            self.data[stage].pop(scene_id, None)
            self.save()
