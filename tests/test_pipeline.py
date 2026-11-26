from pathlib import Path

from pipeline.keyframes import generate_keyframes
from pipeline.providers import MockImageProvider, ProviderError, retry_call


def test_mock_keyframe_generation(tmp_path):
    provider = MockImageProvider()
    output = provider.generate("unused", str(tmp_path / "keyframe.png"))
    assert Path(output).is_file()
    assert Path(output).stat().st_size > 0


def test_retry_stops_after_limit():
    attempts = 0

    def fail():
        nonlocal attempts
        attempts += 1
        raise ProviderError("temporary")

    try:
        retry_call(fail, max_attempts=3, base_seconds=0)
    except ProviderError:
        pass
    assert attempts == 3
