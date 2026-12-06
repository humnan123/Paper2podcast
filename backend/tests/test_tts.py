"""Person 4 tests: voices, checkpoints, saved file. No database or internet needed."""
from pathlib import Path

import pytest

from app.services import tts_gen

SCRIPT = "ALEX: Hi there\nSAM: Hello Alex\nALEX: Tell me more"


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(tts_gen, "RETRY_DELAY", 0)


def recorder(calls, fail_on=None):
    def fake(text, voice, out):
        calls.append((text, voice))
        if fail_on and text == fail_on:
            raise RuntimeError("tts down")
        Path(out).write_bytes(b"ID3" + text.encode())
    return fake


def test_split_turns_by_speaker():
    assert tts_gen.split_turns(SCRIPT) == [
        ("ALEX", "Hi there"), ("SAM", "Hello Alex"), ("ALEX", "Tell me more")]


def test_bad_line_is_rejected():
    with pytest.raises(tts_gen.AudioError):
        tts_gen.split_turns("ALEX: ok\nNARRATOR: no")


def test_each_speaker_uses_their_own_voice(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(tts_gen, "synthesize", recorder(calls))
    tts_gen.build_audio(tts_gen.split_turns(SCRIPT), tmp_path)
    assert calls == [("Hi there", tts_gen.VOICES["ALEX"]),
                     ("Hello Alex", tts_gen.VOICES["SAM"]),
                     ("Tell me more", tts_gen.VOICES["ALEX"])]
    assert tts_gen.VOICES["ALEX"] != tts_gen.VOICES["SAM"]


def test_audio_file_is_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(tts_gen, "synthesize", recorder([]))
    final = tts_gen.build_audio(tts_gen.split_turns(SCRIPT), tmp_path)
    assert final.exists() and final.stat().st_size > 0


def test_failure_resumes_from_the_last_clip(tmp_path, monkeypatch):
    turns = tts_gen.split_turns(SCRIPT)
    monkeypatch.setattr(tts_gen, "synthesize", recorder([], fail_on="Tell me more"))
    with pytest.raises(tts_gen.AudioError):
        tts_gen.build_audio(turns, tmp_path)
    assert len(list(tmp_path.glob("*_*.mp3"))) == 2  # first two clips were kept

    calls = []
    monkeypatch.setattr(tts_gen, "synthesize", recorder(calls))
    final = tts_gen.build_audio(turns, tmp_path)
    assert calls == [("Tell me more", tts_gen.VOICES["ALEX"])]  # only the missing one
    assert final.exists()
