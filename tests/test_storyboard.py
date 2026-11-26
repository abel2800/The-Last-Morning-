from pipeline.script import validate_project


def test_project_validation_passes():
    assert validate_project() == []


def test_scene_ids_are_unique_and_sequential():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    storyboard = json.loads((root / "storyboard.json").read_text(encoding="utf-8"))
    scenes = storyboard["scenes"]
    assert len({scene["id"] for scene in scenes}) == len(scenes)
    assert [scene["number"] for scene in scenes] == list(range(1, len(scenes) + 1))
