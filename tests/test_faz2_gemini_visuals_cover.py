"""Faz 2 tests: pure Gemini (agy) parallel visuals, visual_bible consistency, and dedicated cover."""
import base64
import copy
import json
import threading
import time
from types import SimpleNamespace

import pytest

import cover
import visuals
from test_automatic_visuals import PNG, art, importer
from test_composition_preview import config

JPG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


def test_detect_image_ext_supports_png_jpg_webp():
    assert visuals.detect_image_ext(PNG) == ".png"
    assert visuals.detect_image_ext(JPG) == ".jpg"
    assert visuals.detect_image_ext(b"RIFF1234WEBPdata") == ".webp"
    assert visuals.detect_image_ext(b"<html>nope</html>") is None


def test_visual_bible_changes_prompt_and_cache_key():
    k_plain = visuals.key_for("Sibirya ormanı")
    k_bible = visuals.key_for("Sibirya ormanı", "Warm amber cinematic 35mm film look")
    assert k_plain != k_bible
    assert "Warm amber cinematic" in visuals.full_prompt("Sibirya ormanı", "Warm amber cinematic 35mm film look")


def test_parallel_visual_generation_runs_unique_shots_concurrently(tmp_path, monkeypatch, importer):
    active = 0
    peak = 0
    lock = threading.Lock()
    seen_bibles = []

    def fake_gen(root, prompt, *, bible=""):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
            seen_bibles.append((prompt, bible))
        time.sleep(0.08)
        with lock:
            active -= 1
        return PNG

    monkeypatch.setattr(visuals, "generate", fake_gen)
    cfg = config()
    cfg["visual_bible"] = "Moody cold Nordic documentary lighting, 35mm grain"
    cfg["scenes"] = [
        {**copy.deepcopy(cfg["scenes"][0]), "id": "s1", "layout": "sinema", "visual_plan": {"mode": "realistic", "prompt": "Shot one forest", "animation": art()}},
        {**copy.deepcopy(cfg["scenes"][0]), "id": "s2", "layout": "sinema", "visual_plan": {"mode": "realistic", "prompt": "Shot two cabin", "animation": art()}},
        {**copy.deepcopy(cfg["scenes"][0]), "id": "s3", "layout": "sinema", "visual_plan": {"mode": "realistic", "prompt": "Shot one forest", "animation": art()}},
    ]
    warnings = visuals.prepare(tmp_path, cfg)
    assert not warnings
    assert peak >= 2
    assert len(seen_bibles) == 2
    assert all(b == "Moody cold Nordic documentary lighting, 35mm grain" for _, b in seen_bibles)
    assert cfg["scenes"][0]["support"]["src"] == cfg["scenes"][2]["support"]["src"]
    assert "Gemini" in cfg["scenes"][0]["support"]["source"]


def test_force_retry_bypasses_six_hour_cooldown(tmp_path, monkeypatch, importer):
    monkeypatch.setenv("KOMUR_IMAGE_FALLBACK", "off")
    calls = 0

    def flaky(root, prompt, *, bible=""):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ValueError("temporary")
        return PNG

    monkeypatch.setattr(visuals, "generate", flaky)
    cfg = config()
    cfg["scenes"][0]["visual_plan"] = {"mode": "realistic", "prompt": "Unique canyon shot", "animation": art()}
    cfg["scenes"][0]["layout"] = "sinema"
    cfg["scenes"] = [cfg["scenes"][0]]
    w1 = visuals.prepare(tmp_path, copy.deepcopy(cfg))
    assert len(w1) == 1 and calls == 1
    # Normal retry respects cooldown
    w2 = visuals.prepare(tmp_path, copy.deepcopy(cfg))
    assert len(w2) == 1 and calls == 1
    # Explicit force_retry regenerates immediately
    out_cfg = copy.deepcopy(cfg)
    w3 = visuals.prepare(tmp_path, out_cfg, force_retry=True)
    assert not w3 and calls == 2 and out_cfg["scenes"][0]["support"]["kind"] == "image"


def test_cover_html_is_subtitle_free_and_uses_expressive_komur():
    cfg = config()
    cfg["world"] = "gece"
    cfg["scenes"][0]["head"] = ["KRATERİ OLMAYAN", "DEV PATLAMA"]
    cfg["scenes"][0]["tone"] = "merakli"
    cfg["scenes"][0]["support"] = {"kind": "image", "src": "assets/support/sample.png", "alt": "Sibirya tayga"}
    html_out = cover.build_cover_html(cfg)
    assert 'data-composition-id="cover"' in html_out
    assert "KRATERİ OLMAYAN" in html_out and "DEV PATLAMA" in html_out
    assert "assets/support/sample.png" in html_out
    assert "#brow-left" in html_out and "#tail" in html_out
    assert 'class="clip sub' not in html_out
