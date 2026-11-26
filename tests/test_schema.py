import json
from pathlib import Path

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]


def test_storyboard_matches_schema():
    storyboard = json.loads((ROOT / "storyboard.json").read_text(encoding="utf-8"))
    schema = json.loads((ROOT / "schema" / "storyboard.schema.json").read_text(encoding="utf-8"))
    errors = list(Draft202012Validator(schema).iter_errors(storyboard))
    assert not errors, "\n".join(error.message for error in errors)


def test_missing_required_scene_field_is_invalid():
    storyboard = json.loads((ROOT / "storyboard.json").read_text(encoding="utf-8"))
    schema = json.loads((ROOT / "schema" / "storyboard.schema.json").read_text(encoding="utf-8"))
    del storyboard["scenes"][0]["narration"]
    errors = list(Draft202012Validator(schema).iter_errors(storyboard))
    assert errors
