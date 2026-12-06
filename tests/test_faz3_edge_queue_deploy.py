"""Faz 3 tests: zero-credit Edge TTS preview, multi-draft queue, and engagement feedback in ideas."""
import copy
import json
from pathlib import Path

import pytest

from app import ideas, procs
from app.pipeline import Pipeline
import draft_queue
import edge_preview
import engagement
from test_app_pipeline import pipeline_env
from test_composition_preview import config
from test_studio_ideas import batch


def test_edge_preview_strips_tags_speaks_numbers_and_uses_zero_credits(tmp_path):
    cfg = config()
    cfg["scenes"][0]["text"] = cfg["scenes"][0]["say"] = "[excited] 1908'de 80 milyon ağaç devrildi!"
    cfg["pronunciations"] = {"API": "ey pi ay"}
    spoken = edge_preview.build_spoken_text(cfg)
    assert "[excited]" not in spoken
    assert "bin dokuz yüz sekiz" in spoken.lower() or "seksen" in spoken.lower()

    def fake_synth(text, voice, rate, mp3_path):
        mp3_path.write_bytes(b"ID3fake-mp3-bytes")
        return [{"w": "bin", "s": 0.0, "e": 0.4}, {"w": "devrildi", "s": 2.1, "e": 2.8}]

    out = tmp_path / "free-preview.mp3"
    res = edge_preview.synthesize(cfg, out, synthesizer=fake_synth)
    assert res["ok"] is True and res["credits_used"] == 0
    assert res["duration"] == 2.8 and out.read_bytes() == b"ID3fake-mp3-bytes"
    assert not (tmp_path / ".voice-cache").exists()


def test_draft_queue_save_list_load_delete_roundtrip(tmp_path):
    d1 = config(); d1["title"] = "İlk Hikâye"; d1["slug"] = "21-ilk-hikaye"
    d2 = config(); d2["title"] = "İkinci Hikâye"; d2["slug"] = "22-ikinci-hikaye"
    r1 = draft_queue.save_slot(tmp_path, d1, idea="Fikir 1")
    r2 = draft_queue.save_slot(tmp_path, d2, idea="Fikir 2")
    assert r1["ok"] and r2["ok"]
    slots = draft_queue.list_slots(tmp_path)
    assert len(slots) == 2
    assert {s["slug"] for s in slots} == {"21-ilk-hikaye", "22-ikinci-hikaye"}
    loaded = draft_queue.load_slot(tmp_path, r1["id"])
    assert loaded["draft"]["slug"] == "21-ilk-hikaye" and loaded["idea"] == "Fikir 1"
    deleted = draft_queue.delete_slot(tmp_path, r1["id"])
    assert deleted["ok"] and len(deleted["slots"]) == 1


def test_draft_queue_rejects_traversal_slot_ids(tmp_path):
    with pytest.raises(ValueError):
        draft_queue.load_slot(tmp_path, "../secrets")


def test_ideas_passes_engagement_summary_when_metrics_exist(pipeline_env, monkeypatch):
    metrics_path = pipeline_env / ".engagement" / "metrics.json"
    engagement.save_record(metrics_path, {
        "slug": "20-tunguska", "platform": "youtube", "test_id": "t1",
        "variant": "paradoks", "views": 12000, "viewed_3s": 9000,
        "completions": 6500, "avg_watch_seconds": 38.5, "duration_seconds": 48.0,
    })
    seen_payload = []

    def fake_gemini(prompt, model, timeout, working_root=None, **kwargs):
        seen_payload.append((working_root / "task.md").read_text(encoding="utf-8"))
        (working_root / "result.json").write_text(json.dumps(batch()), encoding="utf-8")
        return 0, ""

    monkeypatch.setattr(procs, "run_gemini", fake_gemini)
    pipe = Pipeline(pipeline_env, sync=True)
    assert pipe.start_ideas({"category": "mystery", "style": "twist"})["ok"]
    assert seen_payload and "performance_context" in seen_payload[0]
    assert "paradoks" in seen_payload[0]
