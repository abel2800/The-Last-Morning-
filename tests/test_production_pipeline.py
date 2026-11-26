import base64
import io
import json
import struct
import sys
import wave
from pathlib import Path
from types import ModuleType, SimpleNamespace
from urllib.error import HTTPError

import pytest

from pipeline.addis import AddisAPIError, AddisAssistantClient, wav_duration_seconds
from pipeline.narration import (
    CostApprovalRequired,
    NarrationGenerationApprovalRequired,
    _narration_cache_scene,
    _recommended_speed,
    generate_narration,
)
from pipeline.providers import ExistingImageProvider, ProviderError


def make_wav_bytes(sample_rate=44100, duration=0.5):
    buffer = io.BytesIO()
    frames = int(sample_rate * duration)
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(struct.pack("<h", 1000) * frames)
    return buffer.getvalue()


def test_existing_image_provider_keeps_the_supplied_file_unchanged(tmp_path):
    image = tmp_path / "keyframe.jpg"
    original = b"\xff\xd8\xff supplied-image"
    image.write_bytes(original)

    result = ExistingImageProvider().generate("ignored", str(image))

    assert result == str(image)
    assert image.read_bytes() == original


def test_existing_image_provider_reports_missing_keyframe(tmp_path):
    with pytest.raises(ProviderError, match="missing or empty"):
        ExistingImageProvider().generate("ignored", str(tmp_path / "missing.jpg"))


def test_addis_estimate_uses_documented_api_key_and_payload(monkeypatch):
    client = AddisAssistantClient(api_key="test-key")
    response = io.BytesIO(json.dumps({"data": {"can_generate": True}}).encode())

    def fake_urlopen(request, timeout):
        assert request.full_url.endswith("/voice/estimate")
        assert request.get_header("X-api-key") == "test-key"
        assert request.get_header("User-agent") == "addisai-python/1.0"
        assert timeout == 90
        assert json.loads(request.data) == {
            "text": "ሰላም",
            "voice_id": "am-hamen",
            "language": "am",
            "output_format": "wav_44100",
        }
        return response

    monkeypatch.setattr("pipeline.addis.urlopen", fake_urlopen)
    estimate = client.estimate("ሰላም", "am-hamen", "am", "wav_44100")
    assert estimate["can_generate"] is True


def test_addis_prefers_inline_audio_over_https_url(tmp_path, monkeypatch):
    output = tmp_path / "voice.wav"
    audio = make_wav_bytes()
    client = AddisAssistantClient(api_key="test-key")

    def fail_urlopen(request, timeout):
        raise AssertionError("HTTPS download should not run when inline audio is present")

    monkeypatch.setattr("pipeline.addis.urlopen", fail_urlopen)
    client.save_audio(
        {
            "audio_url": "https://audio.example/clip.wav",
            "audio_data_url": "data:audio/wav;base64," + base64.b64encode(audio).decode(),
        },
        output,
    )
    assert output.read_bytes() == audio


def test_addis_audio_download_retries_timeouts(tmp_path, monkeypatch):
    output = tmp_path / "voice.wav"
    audio = make_wav_bytes()
    client = AddisAssistantClient(api_key="test-key")
    attempts = {"count": 0}

    class FakeResponse:
        def __init__(self, payload):
            self._payload = payload
            self.headers = SimpleNamespace(get_content_type=lambda: "audio/wav")

        def geturl(self):
            return "https://audio.example/clip.wav"

        def read(self):
            return self._payload

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    def fake_urlopen(request, timeout):
        attempts["count"] += 1
        assert request.get_header("User-agent") == "addisai-python/1.0"
        if attempts["count"] < 3:
            raise TimeoutError("timed out")
        return FakeResponse(audio)

    monkeypatch.setattr("pipeline.addis.urlopen", fake_urlopen)
    monkeypatch.setattr("pipeline.addis.time.sleep", lambda _seconds: None)
    client.save_audio({"audio_url": "https://audio.example/clip.wav"}, output)
    assert attempts["count"] == 3
    assert output.read_bytes() == audio


def test_addis_audio_data_url_is_saved(tmp_path):
    output = tmp_path / "voice.wav"
    audio = make_wav_bytes()
    client = AddisAssistantClient(api_key="test-key")

    client.save_audio(
        {"audio_data_url": "data:audio/wav;base64," + base64.b64encode(audio).decode()},
        output,
    )

    assert output.read_bytes() == audio


def test_addis_rejects_invalid_or_wrong_rate_audio(tmp_path):
    client = AddisAssistantClient(api_key="test-key")
    output = tmp_path / "voice.wav"
    invalid = base64.b64encode(b"not wav").decode()

    with pytest.raises(AddisAPIError, match="valid WAV"):
        client.save_audio({"audio_data_url": f"data:audio/wav;base64,{invalid}"}, output)

    wrong_rate = base64.b64encode(make_wav_bytes(sample_rate=16000)).decode()
    with pytest.raises(AddisAPIError, match="expected 44100 Hz"):
        client.save_audio({"audio_data_url": f"data:audio/wav;base64,{wrong_rate}"}, output)
    assert not output.exists()


def test_addis_error_preserves_http_code_and_service_message(monkeypatch):
    client = AddisAssistantClient(api_key="test-key")

    def fake_urlopen(request, timeout):
        body = json.dumps(
            {"status": "error", "error": {"code": "invalid_api_key", "message": "Key is invalid."}}
        ).encode()
        raise HTTPError(request.full_url, 403, "Forbidden", None, io.BytesIO(body))

    monkeypatch.setattr("pipeline.addis.urlopen", fake_urlopen)
    with pytest.raises(AddisAPIError, match="HTTP 403 \\(invalid_api_key\\): Key is invalid") as error:
        client._request_json("GET", "/voice/voices?language=am")
    assert error.value.status_code == 403
    assert error.value.error_code == "invalid_api_key"


def test_addis_generation_retries_in_progress_with_same_id(monkeypatch):
    client = AddisAssistantClient(api_key="test-key")
    requests = []

    def fake_request(method, endpoint, payload):
        requests.append((method, endpoint, payload.copy()))
        if len(requests) == 1:
            return {"data": {"status": "processing", "retry_after_ms": 1}}
        return {"data": {"id": "clip-1", "audio_url": "https://audio.example/clip.wav"}}

    monkeypatch.setattr(client, "_request_json", fake_request)
    monkeypatch.setattr("pipeline.addis.time.sleep", lambda _seconds: None)

    clip = client.generate(
        "ሰላም፣ ይህ የድምፅ ሙከራ ነው።",
        "am-hamen",
        "am",
        "wav_44100",
        "request-1",
        speed=1.1,
        max_retries=1,
    )

    assert clip["id"] == "clip-1"
    assert len(requests) == 2
    assert requests[0][1] == "/voice/generations"
    assert requests[0][2]["text"].startswith("ሰላም")
    assert requests[0][2]["client_request_id"] == requests[1][2]["client_request_id"] == "request-1"


def test_addis_speed_keeps_natural_speaking_rate():
    assert _recommended_speed(8, {"estimated_duration_seconds": 8.5}) == 1.0
    assert _recommended_speed(8, {"estimated_duration_seconds": 6}) == 1.0
    assert _recommended_speed(8, {"estimated_duration_seconds": 12}) == 1.0


def test_speaking_pace_slows_audio_without_changing_pitch(tmp_path, monkeypatch):
    from pipeline.narration import apply_speaking_pace

    source = tmp_path / "scene.wav"
    source.write_bytes(make_wav_bytes(duration=1.0))
    commands = []

    def fake_run(command, capture_output, text):
        commands.append(command)
        Path(command[-1]).write_bytes(make_wav_bytes(duration=1.25))
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr("pipeline.narration.subprocess.run", fake_run)
    monkeypatch.setattr("pipeline.shots.get_ffmpeg", lambda: "ffmpeg")
    apply_speaking_pace(source, 0.8)
    assert "atempo=0.8" in commands[0]
    assert wav_duration_seconds(source) == pytest.approx(1.25)


def test_addis_narration_needs_explicit_cost_approval(monkeypatch):
    config = {
        "providers": {"narration": "addis"},
        "narration": {
            "voice_id": "am-hamen",
            "language": "am",
            "output_format": "wav_44100",
        },
        "paths": {"cache": ".cache"},
    }
    storyboard = {
        "scenes": [
            {
                "id": "scene_01",
                "title": "Opening",
                "duration": 8,
                "narration": "English subtitle",
                "narration_am": "የአማርኛ ድምፅ",
                "output_paths": {"narration": "assets/audio/scene_01.wav"},
            }
        ]
    }

    class EmptyCache:
        def __init__(self, _path):
            pass

        def is_current(self, _stage, _scene_id, _scene):
            return False

    monkeypatch.setattr("pipeline.narration.load_config", lambda: config)
    monkeypatch.setattr("pipeline.narration.load_storyboard", lambda: storyboard)
    monkeypatch.setattr("pipeline.narration.AssetCache", EmptyCache)
    monkeypatch.setattr(
        "pipeline.narration.quote_narration",
        lambda _ids: [{"scene_id": "scene_01", "title": "Opening", "estimated_cost": 1, "currency": "ETB"}],
    )

    with pytest.raises(CostApprovalRequired) as error:
        generate_narration()

    assert error.value.estimates[0]["currency"] == "ETB"


def test_gemini_tts_uses_amharic_text_and_returns_wav(monkeypatch):
    from pipeline.gemini_tts import GeminiTTSClient

    calls = {}
    audio = make_wav_bytes(sample_rate=24000)

    class FakeInteractions:
        def create(self, **payload):
            calls["payload"] = payload
            return SimpleNamespace(
                output_audio=SimpleNamespace(data=base64.b64encode(audio).decode("ascii"))
            )

    class FakeClient:
        def __init__(self, **options):
            calls["client_options"] = options
            self.interactions = FakeInteractions()

    google_module = ModuleType("google")
    google_module.genai = SimpleNamespace(Client=FakeClient)
    monkeypatch.setitem(sys.modules, "google", google_module)

    client = GeminiTTSClient(
        "test-key", "gemini-3.8-flash-tts", "Kore", "reflective", 24000
    )
    result = client.generate("የአማርኛ ድምፅ")

    payload = calls["payload"]
    text = payload["input"][0]["content"][0]
    assert calls["client_options"] == {
        "api_key": "test-key",
        "http_options": {"api_version": "v1beta"},
    }
    assert text["text"] == "የአማርኛ ድምፅ"
    assert text["annotations"][0]["style"] == "reflective"
    assert payload["model"] == "gemini-3.8-flash-tts"
    assert payload["generation_config"]["speech_config"] == [{"voice": "Kore"}]
    assert payload["response_format"] == {"type": "audio", "sample_rate": 24000}
    assert result == audio


def test_gemini_narration_requires_approval_before_client_creation(monkeypatch):
    config = {
        "providers": {"narration": "gemini"},
        "narration": {
            "model": "gemini-3.8-flash-tts",
            "voice_name": "Kore",
            "voice_style": "reflective",
            "sample_rate": 24000,
            "language": "am",
        },
        "paths": {"cache": ".cache"},
    }
    storyboard = {
        "scenes": [
            {
                "id": "scene_01",
                "title": "Opening",
                "duration": 8,
                "narration": "English subtitle",
                "narration_am": "የአማርኛ ድምፅ",
                "output_paths": {"narration": "assets/audio/scene_01.wav"},
            }
        ]
    }

    class EmptyCache:
        def __init__(self, _path):
            pass

        def is_current(self, _stage, _scene_id, _scene):
            return False

    monkeypatch.setattr("pipeline.narration.load_config", lambda: config)
    monkeypatch.setattr("pipeline.narration.load_storyboard", lambda: storyboard)
    monkeypatch.setattr("pipeline.narration.AssetCache", EmptyCache)
    monkeypatch.setattr(
        "pipeline.narration._gemini_client",
        lambda _config: pytest.fail("Gemini client must not be created before approval"),
    )

    with pytest.raises(NarrationGenerationApprovalRequired, match="--approve-cost"):
        generate_narration()


def test_gemini_cache_context_includes_model_voice_and_style():
    config = {
        "narration": {
            "language": "am",
            "model": "gemini-3.8-flash-tts",
            "voice_name": "Kore",
            "voice_style": "reflective",
            "sample_rate": 24000,
        }
    }

    cached = _narration_cache_scene({"id": "scene_01"}, config, "gemini")

    assert cached["cache_context"] == {
        "provider": "gemini",
        "language": "am",
        "model": "gemini-3.8-flash-tts",
        "voice_name": "Kore",
        "voice_style": "reflective",
        "sample_rate": 24000,
    }


def test_subtitles_keep_english_narration(tmp_path, monkeypatch):
    from pipeline import subtitles

    storyboard = {
        "scenes": [
            {
                "duration": 8,
                "narration": "The original English subtitle.",
                "narration_am": "የአማርኛ ድምፅ።",
                "output_paths": {"narration": "assets/audio/scene_01.wav"},
            }
        ]
    }
    monkeypatch.setattr(subtitles, "PROJECT_ROOT", tmp_path)
    (tmp_path / "storyboard.json").write_text(json.dumps(storyboard), encoding="utf-8")

    output = subtitles.generate_subtitles()

    subtitle_text = (tmp_path / "assets" / "subtitles" / "meskel.srt").read_text(encoding="utf-8")
    assert "The original English subtitle." in subtitle_text
    assert "የአማርኛ ድምፅ" not in subtitle_text
    assert output.endswith("meskel.srt")


def test_amharic_subtitles_use_translation_and_publish_to_site(tmp_path, monkeypatch):
    from pipeline import subtitles

    storyboard = {
        "scenes": [
            {
                "duration": 8,
                "narration": "English line.",
                "narration_am": "የአማርኛ መስመር።",
                "output_paths": {"narration": "assets/audio/scene_01.wav"},
            }
        ]
    }
    monkeypatch.setattr(subtitles, "PROJECT_ROOT", tmp_path)
    (tmp_path / "storyboard.json").write_text(json.dumps(storyboard), encoding="utf-8")

    output = subtitles.generate_subtitles("am")

    subtitle_text = (tmp_path / "assets" / "subtitles" / "meskel_am.srt").read_text(
        encoding="utf-8"
    )
    public_text = (tmp_path / "public" / "subtitles" / "meskel_am.srt").read_text(
        encoding="utf-8"
    )
    assert "የአማርኛ መስመር" in subtitle_text
    assert "English line." not in subtitle_text
    assert public_text == subtitle_text
    assert output.endswith("meskel_am.srt")


def test_subtitles_follow_audio_duration_and_preserve_amharic_unicode(tmp_path, monkeypatch):
    from pipeline import subtitles

    narration_path = tmp_path / "assets" / "audio" / "scene_01.wav"
    narration_path.parent.mkdir(parents=True)
    narration_path.write_bytes(make_wav_bytes(duration=0.5))
    storyboard = {
        "scenes": [
            {
                "duration": 4,
                "narration": "ሰላም ይህ የአማርኛ ንዑስ ርዕስ ሙከራ ነው።",
                "output_paths": {"narration": "assets/audio/scene_01.wav"},
            }
        ]
    }
    monkeypatch.setattr(subtitles, "PROJECT_ROOT", tmp_path)
    (tmp_path / "storyboard.json").write_text(json.dumps(storyboard), encoding="utf-8")

    subtitles.generate_subtitles()

    subtitle_text = (tmp_path / "assets" / "subtitles" / "meskel.srt").read_text(encoding="utf-8")
    assert "00:00:00,000 --> 00:00:00,500" in subtitle_text
    assert "ሰላም ይህ የአማርኛ" in subtitle_text


def test_motion_export_and_uploaded_clip_lookup(tmp_path, monkeypatch):
    from pipeline import shots

    scene = {
        "id": "scene_01",
        "title": "Opening",
        "duration": 8,
        "output_paths": {"keyframe": "assets/keyframes/scene_01.jpg"},
        "video_prompt": "The calf lifts its head.",
    }
    monkeypatch.setattr(shots, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(shots, "load_storyboard", lambda: {"scenes": [scene]})
    config = {"paths": {"generated_video_dir": "assets/video_generated"}}

    assert shots.video_clip_for_scene(scene, config) is None
    clip = tmp_path / "assets" / "video_generated" / "scene_01.mp4"
    clip.parent.mkdir(parents=True)
    clip.write_bytes(b"mp4")
    assert shots.video_clip_for_scene(scene, config) == clip

    output = shots.export_motion_prompts()
    prompts = json.loads((tmp_path / "assets" / "video_prompts.json").read_text(encoding="utf-8"))
    assert prompts["scenes"][0]["image"] == scene["output_paths"]["keyframe"]
    assert "landscape 16:9" in prompts["scenes"][0]["prompt"]
    assert "The calf lifts its head." in prompts["scenes"][0]["prompt"]
    assert output.endswith("video_prompts.json")


def test_shots_normalize_imported_video_clip(tmp_path, monkeypatch):
    from pipeline import shots

    scene = {
        "id": "scene_01",
        "duration": 8,
        "output_paths": {
            "keyframe": "assets/keyframes/scene_01.jpg",
            "shot": "assets/shots/scene_01.mp4",
        },
        "video_prompt": "Subtle movement.",
        "character_references": [],
        "camera_direction": "Stable",
        "shot_animation": "gentle_movement",
        "generation_settings": {},
    }
    config = {
        "providers": {"video": "uploaded_or_animated"},
        "paths": {"cache": ".cache", "generated_video_dir": "assets/video_generated"},
    }
    clip = tmp_path / "assets" / "video_generated" / "scene_01.mp4"
    clip.parent.mkdir(parents=True)
    clip.write_bytes(b"uploaded clip")
    commands = []

    class EmptyCache:
        def __init__(self, _path):
            pass

        def is_current(self, _stage, _scene_id, _scene):
            return False

        def mark_current(self, *_args):
            pass

    def fake_run(command, **_kwargs):
        commands.append(command)
        output = Path(command[-1])
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(b"normalized")
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr(shots, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(shots, "load_config", lambda: config)
    monkeypatch.setattr(shots, "load_storyboard", lambda: {"scenes": [scene]})
    monkeypatch.setattr(shots, "AssetCache", EmptyCache)
    monkeypatch.setattr(shots, "get_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(shots.subprocess, "run", fake_run)
    monkeypatch.setattr(shots, "log_run", lambda _entry: None)

    generated = shots.generate_shots({"scene_01"})

    command = commands[0]
    filters = command[command.index("-vf") + 1]
    assert generated[0].endswith("scene_01.mp4")
    assert str(clip) in command
    assert "-an" in command
    assert "tpad=stop_mode=clone" in filters
    assert "trim=duration=8" in filters


def test_shots_can_require_real_image_to_video_clips(tmp_path, monkeypatch):
    from pipeline import shots

    scene = {
        "id": "scene_01",
        "duration": 8,
        "output_paths": {
            "keyframe": "assets/keyframes/scene_01.jpg",
            "shot": "assets/shots/scene_01.mp4",
        },
    }
    config = {
        "providers": {"video": "uploaded_or_animated"},
        "paths": {"cache": ".cache", "generated_video_dir": "assets/video_generated"},
    }

    class EmptyCache:
        def __init__(self, _path):
            pass

    monkeypatch.setattr(shots, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(shots, "load_config", lambda: config)
    monkeypatch.setattr(shots, "load_storyboard", lambda: {"scenes": [scene]})
    monkeypatch.setattr(shots, "AssetCache", EmptyCache)
    monkeypatch.setattr(
        shots,
        "get_ffmpeg",
        lambda: pytest.fail("FFmpeg should not run when required motion clips are missing"),
    )

    with pytest.raises(RuntimeError, match="not character animation"):
        shots.generate_shots(require_generated_video=True)


def test_audio_tracks_fit_each_narration_to_scene_duration(tmp_path, monkeypatch):
    from pipeline import assemble

    scene = {
        "id": "scene_01",
        "duration": 8,
        "output_paths": {"narration": "assets/audio/scene_01.wav"},
    }
    source = tmp_path / "assets" / "audio" / "scene_01.wav"
    source.parent.mkdir(parents=True)
    source.write_bytes(make_wav_bytes(sample_rate=22050, duration=4))
    music = tmp_path / "assets" / "music" / "meskel_fallback.wav"
    music.parent.mkdir(parents=True)
    music.write_bytes(b"music")
    commands = []

    def fake_run(command, **_kwargs):
        commands.append(command)
        Path(command[-1]).write_bytes(b"normalized")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(assemble, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(assemble.subprocess, "run", fake_run)

    combined, mixed = assemble.build_audio_tracks("ffmpeg", {"scenes": [scene]})

    audio_filter = commands[0][commands[0].index("-af") + 1]
    assert "apad=pad_dur=8" in audio_filter
    assert "atrim=duration=8" in audio_filter
    assert combined.is_file()
    assert mixed.is_file()


def test_subtitle_path_is_escaped_for_ffmpeg_filter():
    from pipeline.assemble import escape_filter_path

    assert escape_filter_path(Path("D:/New folder/O'Brien.srt")) == "D\\:/New folder/O\\'Brien.srt"


def test_landscape_filtergraph_burns_english_captions_on_the_picture():
    from pipeline.assemble import landscape_filtergraph

    graph = landscape_filtergraph(
        24,
        Path("assets/subtitles/meskel.srt"),
        {"subtitles": {"font_size_1080p": 36, "font_name": "Arial", "margin_v": 54}},
    )

    assert "scale=1920:1080:force_original_aspect_ratio=increase" in graph
    assert "crop=1920:1080" in graph
    assert "FontName=Arial,FontSize=36" in graph
    assert "Alignment=2,MarginV=54" in graph
    assert "subtitles=" in graph


def test_portrait_filtergraph_burns_english_captions_on_the_picture():
    from pipeline.assemble import portrait_filtergraph

    graph = portrait_filtergraph(
        24,
        Path("assets/subtitles/meskel.srt"),
        {"subtitles": {"font_size_1080p": 36}},
    )

    assert "scale=1080:1920:force_original_aspect_ratio=increase" in graph
    assert "crop=1080:1920" in graph
    assert "Alignment=2" in graph


def test_subtitles_default_to_english_independently_of_amharic_narration(tmp_path, monkeypatch):
    from pipeline import assemble

    monkeypatch.setattr(assemble, "PROJECT_ROOT", tmp_path)
    (tmp_path / "assets" / "subtitles").mkdir(parents=True)
    english = tmp_path / "assets" / "subtitles" / "meskel.srt"
    english.write_text("1\n", encoding="utf-8")

    assert assemble.subtitle_path({"narration": {"language": "am"}}) == english
    assert assemble.subtitle_path({"subtitles": {"language": "am"}}) == english


def test_default_assembly_renders_and_publishes_both_formats(tmp_path, monkeypatch):
    from pipeline import assemble

    scene = {
        "id": "scene_01",
        "duration": 8,
        "output_paths": {"shot": "assets/shots/scene_01.mp4"},
    }
    shot = tmp_path / scene["output_paths"]["shot"]
    shot.parent.mkdir(parents=True)
    shot.write_bytes(b"shot")
    (tmp_path / "assets" / "subtitles").mkdir(parents=True)
    (tmp_path / "assets" / "subtitles" / "meskel.srt").write_text("1\n", encoding="utf-8")
    commands = []

    def fake_run(command, **_kwargs):
        commands.append(command)
        Path(command[-1]).write_bytes(b"rendered")
        return SimpleNamespace(returncode=0, stderr="")

    config = {
        "narration": {"language": "am"},
        "subtitles": {"language": "en"},
        "paths": {"publish_video_dir": "public/videos"},
        "assembly": {"fps": 24, "crf": 18, "audio_bitrate": "192k"},
    }
    monkeypatch.setattr(assemble, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(assemble, "load_config", lambda: config)
    monkeypatch.setattr(assemble, "load_storyboard", lambda: {"scenes": [scene]})
    monkeypatch.setattr(assemble, "get_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(assemble, "build_audio_tracks", lambda *_args: (tmp_path / "narr.wav", tmp_path / "mix.wav"))
    monkeypatch.setattr(assemble.subprocess, "run", fake_run)
    monkeypatch.setattr(assemble, "log_run", lambda *_args, **_kwargs: None)

    outputs = assemble.assemble(require_generated_video=False)

    assert [Path(output).name for output in outputs] == [
        "meskel_vertical.mp4",
        "meskel_horizontal.mp4",
    ]
    assert len(commands) == 2
    assert all("-map" in command and "1:a:0" in command for command in commands)
    assert (tmp_path / "public" / "videos" / "meskel-am-vertical.mp4").is_file()
    assert (tmp_path / "public" / "videos" / "meskel-amharic.mp4").is_file()


def test_assemble_and_run_default_to_both_aspect_ratios():
    from pipeline.script import build_parser

    parser = build_parser()

    assert parser.parse_args(["assemble"]).aspect == "both"
    assert parser.parse_args(["run"]).aspect == "both"
    assert parser.parse_args(["assemble", "--aspect", "vertical"]).aspect == "vertical"


def test_clip_duration_respects_omni_limits():
    from pipeline.video_providers import clip_duration_seconds

    assert clip_duration_seconds(2) == 3
    assert clip_duration_seconds(10.6) == 11
    assert clip_duration_seconds(20) == 15


def test_character_animation_prompt_rejects_camera_only_motion():
    from pipeline.video_providers import character_animation_prompt

    prompt = character_animation_prompt(
        {
            "title": "Childhood",
            "video_prompt": "Mimi trots and leaps toward butterflies.",
            "character_references": ["MIMI"],
            "environment": "Meadow",
            "lighting": "Daylight",
        },
        {"MIMI": {"name": "Mimi", "appearance": "brown-and-white calf with a white forehead patch"}},
    )

    assert "character animation" in prompt.lower()
    assert "Ken Burns" in prompt
    assert "white forehead patch" in prompt
    assert "Mimi trots" in prompt


def test_gemini_omni_provider_sends_image_and_video_response_format(tmp_path, monkeypatch):
    from pipeline.video_providers import GeminiOmniVideoProvider

    image = tmp_path / "scene.jpg"
    image.write_bytes(b"\xff\xd8\xff fake-jpeg")
    output = tmp_path / "scene.mp4"
    calls = {}
    mp4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 64

    class FakeInteractions:
        def create(self, **payload):
            calls["payload"] = payload
            return SimpleNamespace(
                status="completed",
                output_video=SimpleNamespace(data=base64.b64encode(mp4).decode("ascii")),
            )

    class FakeClient:
        def __init__(self, **options):
            calls["client_options"] = options
            self.interactions = FakeInteractions()

    google_module = ModuleType("google")
    google_module.genai = SimpleNamespace(Client=FakeClient)
    monkeypatch.setitem(sys.modules, "google", google_module)

    provider = GeminiOmniVideoProvider(api_key="test-key", timeout_seconds=30)
    result = provider.generate(str(image), "Animate the calf walking.", str(output), 8)

    assert Path(result).read_bytes().startswith(b"\x00\x00\x00\x18ftyp")
    assert calls["client_options"]["http_options"]["api_version"] == "v1beta"
    assert calls["payload"]["model"] == "gemini-omni-1.2-flash"
    assert calls["payload"]["input"][0]["type"] == "image"
    assert calls["payload"]["input"][1]["text"] == "Animate the calf walking."
    assert calls["payload"]["background"] is True
    assert calls["payload"]["store"] is True
    assert calls["payload"]["generation_config"] == {"video_config": {"task": "image_to_video"}}
    assert calls["payload"]["response_format"] == {
        "type": "video",
        "duration": "8s",
        "resolution": "720p",
        "aspect_ratio": "16:9",
    }


def test_english_subtitles_split_into_timed_phrases(tmp_path, monkeypatch):
    from pipeline import subtitles

    narration_path = tmp_path / "assets" / "audio" / "scene_01.wav"
    narration_path.parent.mkdir(parents=True)
    narration_path.write_bytes(make_wav_bytes(duration=6))
    storyboard = {
        "scenes": [
            {
                "id": "scene_01",
                "duration": 8,
                "narration": "He ran. He played. He chased butterflies.",
                "narration_am": "ሮጠ።",
                "output_paths": {"narration": "assets/audio/scene_01.wav"},
            }
        ]
    }
    monkeypatch.setattr(subtitles, "PROJECT_ROOT", tmp_path)
    (tmp_path / "storyboard.json").write_text(json.dumps(storyboard), encoding="utf-8")

    subtitles.generate_subtitles("en")
    text = (tmp_path / "assets" / "subtitles" / "meskel.srt").read_text(encoding="utf-8")
    assert "He ran." in text
    assert "He played." in text
    assert "He chased butterflies." in text
    assert "ሮጠ" not in text
    assert text.count("-->") == 3
