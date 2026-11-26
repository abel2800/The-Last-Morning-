import json
from pipeline.cache import AssetCache


def test_scene_hash_changes_when_prompt_changes(tmp_path):
    scene = {
        "image_prompt": "Original prompt",
        "character_references": ["MIMI"],
        "environment": "Meadow",
        "lighting": "Sunrise",
        "aspect_ratio": "9:16",
        "generation_settings": {"seed": None},
    }
    original = AssetCache.scene_hash("keyframes", scene)
    scene["image_prompt"] = "Changed prompt"
    changed = AssetCache.scene_hash("keyframes", scene)
    assert original != changed


def test_cache_reuses_only_matching_scene(tmp_path):
    cache = AssetCache(tmp_path / "cache.json")
    scene = {
        "image_prompt": "Prompt",
        "character_references": ["MIMI"],
        "environment": "Meadow",
        "lighting": "Sunrise",
        "aspect_ratio": "9:16",
        "generation_settings": {},
    }
    cache.mark_current("keyframes", "scene_01", scene, "assets/keyframes/scene_01.png")
    assert cache.is_current("keyframes", "scene_01", scene)
    scene["image_prompt"] = "New prompt"
    assert not cache.is_current("keyframes", "scene_01", scene)
