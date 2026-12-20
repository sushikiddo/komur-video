"""Yerel okuma, kalıcı önbellek ve render önizlemesi."""

from __future__ import annotations

import json
import math
from array import array
from pathlib import Path
import sys
import urllib.request
import wave

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import build
import voice_cache
from app import local_voice


def sc(i, text="Merhaba dünya.", **kw):
    return {"id": f"s{i}", "head": ["A"], "text": text, **kw}


def test_spoken_scenes_strip_performance_tags_and_preserve_pronunciation():
    cfg = {
        "scenes": [sc(1, "[excited] API 5.6", tone="heyecanli"), sc(2, "Yine ben.")],
        "pronunciations": {"API": "ey pi ay"},
    }
    assert build.spoken_scenes(cfg) == ["ey pi ay beş nokta altı", "Yine ben."]


def test_legacy_draft_requests_the_mapped_local_voice():
    cfg = preview_cfg()
    legacy = {**cfg, "engine": "elevenlabs", "model": "eleven_v4", "voice": "QKYtglm8EuIgEe3ZmvUj"}
    expected = {"engine": "voicestudio", "model": "omnivoice-q8", "voice": "Alp", "text": "Bir. İki. Üç."}
    assert build.voice_request(legacy) == expected
    assert build.voice_request({**cfg, "voice": "Alp"}) == expected


@pytest.fixture
def fake_local(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "TMP", tmp_path)
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **kw: pytest.fail("Ses üretimi ağa çıkmamalı"))
    calls = []

    def synthesize(voice, text, path):
        calls.append((voice, text))
        with wave.open(str(path), "wb") as wav:
            wav.setparams((1, 2, 44100, 0, "NONE", "not compressed"))
            wav.writeframes(array("h", (int(4000 * math.sin(i*.05)) for i in range(44100 * 2))).tobytes())
        return [{"w": token, "s": i * .5, "e": i * .5 + .4} for i, token in enumerate(text.split())]

    monkeypatch.setattr(local_voice, "synthesize", synthesize)
    return calls


def preview_cfg():
    return {"engine": "voicestudio", "voice": "Duru", "model": "omnivoice-q8",
            "scenes": [sc(1, "Bir.", tone="merakli"), sc(2, "İki.", tone="ciddi"), sc(3, "Üç.", tone="sakin")]}


def test_preview_sends_whole_script_then_crops_locally(fake_local, tmp_path):
    path = build.build_preview(preview_cfg(), start_scene=1, end_scene=2)
    assert path.name == "preview.mp3" and path.is_relative_to(tmp_path) and path.stat().st_size > 100
    assert fake_local == [("Duru", "Bir. İki. Üç.")]


def test_preview_cache_tracks_speech_and_voice_with_fresh_alternatives(fake_local):
    cfg = preview_cfg()
    build.build_preview(cfg)
    build.build_preview(cfg)
    cfg["scenes"][0]["tone"] = "alayci"
    build.build_preview(cfg)
    assert len(fake_local) == 1
    cfg["scenes"][2]["text"] = "Değişti."
    build.build_preview(cfg)
    cfg["voice"] = "Selin"
    build.build_preview(cfg)
    build.build_preview(cfg, new_take=True)
    assert fake_local == [
        ("Duru", "Bir. İki. Üç."), ("Duru", "Bir. İki. Değişti."),
        ("Selin", "Bir. İki. Değişti."), ("Selin", "Bir. İki. Değişti."),
    ]


def test_legacy_recording_is_preserved_and_new_preview_uses_local_voice(fake_local, tmp_path):
    cfg = preview_cfg()
    cfg.update(engine="elevenlabs", model="eleven_v4", voice="QKYtglm8EuIgEe3ZmvUj", voice_take="a" * 32)
    archive_key = voice_cache.request_key(build.legacy_voice_request(cfg))
    old_take = tmp_path / ".voice-cache" / archive_key / cfg["voice_take"]
    old_take.mkdir(parents=True)
    (old_take / "take.json").write_text(json.dumps({"label": "Eski okuma"}), encoding="utf-8")
    (old_take / "raw.mp3").write_bytes(b"old-recording")
    (old_take / "words.json").write_text("[]", encoding="utf-8")
    report = json.loads(build.build_preview(cfg).with_suffix(".json").read_text(encoding="utf-8"))
    assert report["take"] != cfg["voice_take"]
    assert report["request_key"] != archive_key
    assert (old_take / "raw.mp3").read_bytes() == b"old-recording"
    assert fake_local == [("Alp", "Bir. İki. Üç.")]
