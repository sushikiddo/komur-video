"""build.py: ton etiketi, varsayılan voice_settings, alignment -> kelime zamanı, ses önizleme."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import urllib.request

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import build  # noqa: E402
import tones  # noqa: E402


def sc(i, text="Merhaba dünya.", **kw):
    return {"id": f"s{i}", "head": ["A"], "text": text, **kw}


def test_spoken_scenes_prefix_tag_only_with_tone():
    cfg = {"scenes": [sc(1, "Merhaba 5.6", tone="heyecanli"), sc(2, "Yine ben."), sc(3, "Bitti", tone="yok")]}
    out = build.spoken_scenes(cfg, eleven=True)
    assert out[0].startswith("[excited] Merhaba")
    assert out[1] == "Yine ben."
    assert out[2] == "Bitti"  # bilinmeyen ton: etiket yok


def test_spoken_scenes_no_tag_for_edge_engine():
    cfg = {"scenes": [sc(1, "Merhaba", tone="heyecanli", say="Merhaba")]}
    assert build.spoken_scenes(cfg, eleven=False) == ["Merhaba"]


def test_effective_voice_settings_default_and_override():
    assert build.effective_voice_settings({}) == tones.DEFAULT_VOICE_SETTINGS
    custom = {"stability": 0.9}
    assert build.effective_voice_settings({"voice_settings": custom}) == {**tones.DEFAULT_VOICE_SETTINGS, **custom}


def _alignment(text):
    n = len(text)
    return {"characters": list(text),
            "character_start_times_seconds": [i * 0.1 for i in range(n)],
            "character_end_times_seconds": [i * 0.1 + 0.1 for i in range(n)]}


def test_alignment_words_skip_bracket_tags():
    words = build.alignment_words(_alignment("[excited] Merhaba dünya. Tamam"))
    assert [w["w"] for w in words] == ["Merhaba", "dünya.", "Tamam"]
    assert words[0]["s"] == pytest.approx(1.0)  # "[excited] " 10 karakter


def test_alignment_words_tag_glued_to_word_and_mid_text():
    words = build.alignment_words(_alignment("[whispers]Sır var [sighs] ama"))
    assert [w["w"] for w in words] == ["Sır", "var", "ama"]


# ---------- ElevenLabs gövdesi ve önizleme ----------
class FakeResp:
    def __init__(self, data: bytes):
        self.data = data

    def read(self):
        return self.data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture
def fake_net(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "TMP", tmp_path)
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-key")
    calls = []

    def fake_urlopen(req, timeout=None):
        calls.append((req.full_url, json.loads(req.data.decode())))
        import base64
        import io
        import wave
        from array import array
        text = json.loads(req.data.decode())["text"]
        display = tones.strip_tags(text)
        # Real PCM behind the fake provider: preview/render exercise actual ffmpeg.
        buf = io.BytesIO()
        with wave.open(buf, 'wb') as wav:
            wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(44100)
            wav.writeframes(array('h', [int(4000 * __import__('math').sin(i*.05)) for i in range(max(44100, len(display)*4410))]).tobytes())
        return FakeResp(json.dumps({"audio_base64":base64.b64encode(buf.getvalue()).decode(),
                                   "alignment":_alignment(display)}).encode())

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    return calls


def preview_cfg():
    return {"engine": "elevenlabs", "voice": "VOICE1", "model": "eleven_v4",
            "scenes": [sc(1, "Bir.", tone="merakli"), sc(2, "İki.", tone="ciddi"), sc(3, "Üç.", tone="sakin")]}


def test_preview_uses_first_two_scenes_with_tags(fake_net, tmp_path):
    path = build.build_preview(preview_cfg())
    assert path.name == "preview.mp3" and path.is_relative_to(tmp_path) and path.stat().st_size > 100
    url, body = fake_net[0]
    assert "/text-to-speech/VOICE1" in url and "with-timestamps" in url
    assert body["text"] == "[curious] Bir. [serious] İki. [calm] Üç."
    assert body["model_id"] == "eleven_v4" and body["voice_settings"] == tones.DEFAULT_VOICE_SETTINGS


def test_preview_is_cached_and_invalidated(fake_net):
    cfg = preview_cfg()
    build.build_preview(cfg)
    build.build_preview(cfg)
    assert len(fake_net) == 1
    cfg["scenes"][0]["tone"] = "alayci"
    build.build_preview(cfg)
    assert len(fake_net) == 2
    cfg["scenes"][2]["text"] = "Değişti."  # whole-script context is shared with final render
    build.build_preview(cfg)
    assert len(fake_net) == 3


def test_preview_rejects_non_eleven_engine(fake_net):
    cfg = preview_cfg()
    cfg["engine"] = "edge"
    with pytest.raises(SystemExit):
        build.build_preview(cfg)
