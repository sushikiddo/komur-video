"""tests/test_app_auto.py - app/auto.py (AutoFlow durum makinesi) birim testleri."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import app.procs as procs
from app.auto import AutoFlow
from app.pipeline import Pipeline
import composition_preview


def _make_draft(text: str = "Kısa bir deneme metni.", slug: str = "06-otomatik") -> dict:
    return {
        "slug": slug,
        "title": "Otomatik Test Videosu",
        "world": "gece",
        "engine": "elevenlabs",
        "voice": "komur_v2",
        "model": "eleven_v4",
        "scenes": [
            {
                "id": "s1",
                "head": ["Başlık 1", "Başlık 2"],
                "text": text,
                "say": text,
            }
        ],
    }


@pytest.fixture
def auto_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    app_dir = tmp_path / "app"
    draft_dir = app_dir / "draft"
    prompts_dir = app_dir / "prompts"
    draft_dir.mkdir(parents=True, exist_ok=True)
    prompts_dir.mkdir(parents=True, exist_ok=True)

    (prompts_dir / "writer.txt").write_text("writer: {idea} {nn} {previous}", encoding="utf-8")
    (prompts_dir / "auditor.txt").write_text("auditor: {warnings}", encoding="utf-8")
    (prompts_dir / "repair.txt").write_text("repair: {errors}", encoding="utf-8")

    monkeypatch.setattr(procs, "DRAFT", draft_dir)
    monkeypatch.setattr(procs, "ROOT", tmp_path)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "localappdata"))
    monkeypatch.setattr(procs, "video_commits", lambda: [])
    monkeypatch.setattr(procs, "restore_secrets", lambda: True)
    monkeypatch.setattr(procs, "run_check", lambda path, **k: {"ok": True, "errors": [], "warnings": [], "text": ""})

    monkeypatch.setattr(
        Pipeline,
        "read_committed",
        lambda self: {
            "engine": "elevenlabs",
            "voice": "komur_v2",
            "model": "eleven_v4",
            "cover_at": 3.0,
            "max_pause": 0.4,
            "gap": 0.25,
            "title": "Eski Video",
            "slug": "05-eski-video",
        },
    )
    monkeypatch.setattr(Pipeline, "read_git_log", lambda self: "commit abc\nVideo 05: Eski Video")
    monkeypatch.setattr(Pipeline, "out_dir", lambda self: tmp_path / "out")
    monkeypatch.setattr(Pipeline, "check_dirty_scenes", lambda self: False)
    return tmp_path


def _wire_fakes(
    pipe: Pipeline,
    monkeypatch: pytest.MonkeyPatch,
    *,
    draft_text: str = "Kısa bir deneme metni.",
    write_errors: list[str] | None = None,
    render_cancelled: bool = False,
) -> dict:
    calls = {"write": [], "preview": [], "render": [], "check": []}

    def fake_write(idea: str) -> None:
        calls["write"].append(idea)
        draft = _make_draft(text=draft_text)
        pipe.draft_dir.mkdir(parents=True, exist_ok=True)
        (pipe.draft_dir / "scenes.json").write_text(
            json.dumps(draft, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        pipe._status["draft"] = draft
        pipe._status["errors"] = list(write_errors or [])
        pipe._status["warnings"] = []
        pipe._status["changes"] = []
        pipe._status["state"] = "ready"
        pipe._status["step"] = "Hazır"

    def fake_preview(cfg: dict, root: Path) -> dict:
        calls["preview"].append(cfg)
        key = f"{len(calls['preview']):032x}"
        return {
            "ok": True,
            "url": f"/draft-preview/{key}/index.html",
            "duration": 10.0,
            "timing": "estimated",
            "frames": [],
            "warnings": [],
        }

    def fake_render() -> None:
        calls["render"].append(1)
        if render_cancelled:
            pipe._status.update(
                state="ready",
                step="Durduruldu",
                message="Üretim durduruldu; tamamlanan aşamalar korundu.",
            )
            return
        slug = (pipe._status.get("draft") or {}).get("slug", "06-otomatik")
        pipe._status.update(
            state="done",
            step="Tamamlandı",
            video=str(pipe.out_dir() / f"{slug}.mp4"),
            message="Render ve kayıt tamamlandı.",
        )

    def fake_check(path: Path, *, require_visual_plan: bool = False) -> dict:
        calls["check"].append((Path(path), require_visual_plan))
        return {"ok": True, "errors": [], "warnings": [], "text": ""}

    monkeypatch.setattr(pipe, "_run_write", fake_write)
    monkeypatch.setattr(pipe, "_run_render", fake_render)
    monkeypatch.setattr(pipe, "_check", fake_check)
    monkeypatch.setattr(composition_preview, "create", fake_preview)
    return calls


def test_happy_path_stops_at_awaiting_voice(auto_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pipe = Pipeline(auto_env, sync=True)
    assert isinstance(pipe.auto, AutoFlow)
    calls = _wire_fakes(pipe, monkeypatch)

    res = pipe.auto.start("x")
    assert res["ok"] is True

    snap = pipe.auto.snapshot()
    assert snap["state"] == "awaiting_voice"
    assert snap["idea"] == "x"
    assert snap["preview_url"].startswith("/draft-preview/")
    assert snap["characters"] > 0
    assert snap["stale"] is False
    assert len(calls["write"]) == 1
    assert len(calls["preview"]) == 1
    assert len(calls["render"]) == 0
    assert (pipe.draft_dir / "auto.json").is_file()


def test_errors_block_before_preview(auto_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pipe = Pipeline(auto_env, sync=True)
    calls = _wire_fakes(pipe, monkeypatch, write_errors=["HATA: x"])

    pipe.auto.start("x")

    snap = pipe.auto.snapshot()
    assert snap["state"] == "blocked"
    assert "HATA: x" in snap["message"]
    assert len(calls["preview"]) == 0
    assert len(calls["render"]) == 0


def test_approve_runs_render_and_done(auto_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pipe = Pipeline(auto_env, sync=True)
    calls = _wire_fakes(pipe, monkeypatch)

    pipe.auto.start("x")
    assert pipe.auto.snapshot()["state"] == "awaiting_voice"

    res = pipe.auto.approve_voice(None)
    assert res["ok"] is True
    assert pipe.auto.snapshot()["state"] == "done"
    assert len(calls["render"]) == 1


def test_approve_rechecks_errors(auto_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pipe = Pipeline(auto_env, sync=True)
    calls = _wire_fakes(pipe, monkeypatch)

    pipe.auto.start("x")
    assert pipe.auto.snapshot()["state"] == "awaiting_voice"

    monkeypatch.setattr(
        pipe,
        "_check",
        lambda path, *, require_visual_plan=False: {
            "ok": False,
            "errors": ["HATA: onay anında bozuldu"],
            "warnings": [],
            "text": "",
        },
    )

    res = pipe.auto.approve_voice(None)
    assert res["ok"] is False
    assert pipe.auto.snapshot()["state"] == "blocked"
    assert len(calls["render"]) == 0


def test_approve_refused_when_quota_short(auto_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pipe = Pipeline(auto_env, sync=True)
    calls = _wire_fakes(pipe, monkeypatch, draft_text="a" * 1000)

    pipe.auto.start("x")
    snap = pipe.auto.snapshot()
    assert snap["state"] == "awaiting_voice"
    assert snap["characters"] == 1000

    res = pipe.auto.approve_voice(500)
    assert res["ok"] is False
    assert pipe.auto.snapshot()["state"] == "awaiting_voice"
    assert len(calls["render"]) == 0


def test_quota_unknown_allows(auto_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pipe = Pipeline(auto_env, sync=True)
    calls = _wire_fakes(pipe, monkeypatch, draft_text="a" * 1000)

    pipe.auto.start("x")
    res = pipe.auto.approve_voice(None)
    assert res["ok"] is True
    assert pipe.auto.snapshot()["state"] == "done"
    assert len(calls["render"]) == 1


def test_stale_draft_rebuilds_preview(auto_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pipe = Pipeline(auto_env, sync=True)
    calls = _wire_fakes(pipe, monkeypatch)

    pipe.auto.start("x")
    assert pipe.auto.snapshot()["state"] == "awaiting_voice"
    assert pipe.auto.snapshot()["stale"] is False

    draft_path = pipe.draft_dir / "scenes.json"
    edited = _make_draft(text="Düzenlenmiş yeni sahne metni.")
    draft_path.write_text(json.dumps(edited, ensure_ascii=False, indent=2), encoding="utf-8")

    assert pipe.auto.snapshot()["stale"] is True

    res = pipe.auto.approve_voice(None)
    assert res["ok"] is False
    assert len(calls["preview"]) == 2
    assert len(calls["render"]) == 0


def test_restore_awaiting_voice(auto_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pipe = Pipeline(auto_env, sync=True)
    calls = _wire_fakes(pipe, monkeypatch)

    pipe.auto.start("x")
    assert pipe.auto.snapshot()["state"] == "awaiting_voice"

    restarted = Pipeline(auto_env, sync=True)
    assert restarted.auto.snapshot()["state"] == "awaiting_voice"
    assert len(calls["render"]) == 0


def test_restore_midway_marks_error(auto_env: Path) -> None:
    auto_path = auto_env / "app" / "draft" / "auto.json"
    auto_path.write_text(
        json.dumps({
            "state": "writing",
            "step": "writing",
            "idea": "yarıda kalan fikir",
            "history": [{"step": "writing", "at": "11:00", "note": "başladı"}],
            "preview_url": "",
            "characters": 0,
            "message": "",
            "stale": False,
            "draft_hash": "",
        }),
        encoding="utf-8",
    )

    restarted = Pipeline(auto_env, sync=True)
    snap = restarted.auto.snapshot()
    assert snap["state"] == "error"
    assert snap["message"]


def test_render_cancel_maps_to_cancelled(auto_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pipe = Pipeline(auto_env, sync=True)
    calls = _wire_fakes(pipe, monkeypatch, render_cancelled=True)

    pipe.auto.start("x")
    pipe.auto.approve_voice(None)

    assert len(calls["render"]) == 1
    assert pipe.auto.snapshot()["state"] == "cancelled"


def test_retry_from_blocked_rewrites(auto_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pipe = Pipeline(auto_env, sync=True)
    calls = _wire_fakes(pipe, monkeypatch, write_errors=["HATA: x"])

    pipe.auto.start("x")
    assert pipe.auto.snapshot()["state"] == "blocked"
    assert len(calls["write"]) == 1

    def clean_write(idea: str) -> None:
        calls["write"].append(idea)
        draft = _make_draft()
        (pipe.draft_dir / "scenes.json").write_text(
            json.dumps(draft, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        pipe._status["draft"] = draft
        pipe._status["errors"] = []
        pipe._status["warnings"] = []
        pipe._status["changes"] = []
        pipe._status["state"] = "ready"
        pipe._status["step"] = "Hazır"

    monkeypatch.setattr(pipe, "_run_write", clean_write)

    res = pipe.auto.retry()
    assert res["ok"] is True
    assert len(calls["write"]) == 2
    assert pipe.auto.snapshot()["state"] == "awaiting_voice"


def test_start_busy_when_locked(auto_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pipe = Pipeline(auto_env, sync=True)
    _wire_fakes(pipe, monkeypatch)

    assert pipe.lock.acquire(blocking=False) is True
    try:
        res = pipe.auto.start("x")
        assert res == {"ok": False, "message": "meşgul"}
    finally:
        pipe.lock.release()


def _planless_image_draft() -> dict:
    draft = _make_draft()
    draft["scenes"][0]["visual_plan"] = {"at_word": 1, "mode": "realistic", "prompt": "red kayak"}
    return draft


def test_missing_visuals_block_before_voice_and_retry_regenerates(auto_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import visuals

    pipe = Pipeline(auto_env, sync=True)
    calls = _wire_fakes(pipe, monkeypatch)
    plain_write = pipe._run_write

    def write_with_plan(idea: str) -> None:
        plain_write(idea)
        draft = _planless_image_draft()
        (pipe.draft_dir / "scenes.json").write_text(json.dumps(draft, ensure_ascii=False), encoding="utf-8")
        pipe._status["draft"] = draft

    monkeypatch.setattr(pipe, "_run_write", write_with_plan)
    prepared = []

    def fake_prepare(root, cfg, log=lambda m: None, *, force_retry=False):
        prepared.append(force_retry)
        for s in cfg["scenes"]:
            s["support"] = {"kind": "image", "src": "assets/support/x.png"}
        return []

    monkeypatch.setattr(visuals, "prepare", fake_prepare)

    def fake_save(draft: dict) -> dict:
        (pipe.draft_dir / "scenes.json").write_text(json.dumps(draft, ensure_ascii=False), encoding="utf-8")
        return {"ok": True}

    monkeypatch.setattr(pipe, "_save_draft_locked", fake_save)

    pipe.auto.start("x")
    snap = pipe.auto.snapshot()
    assert snap["state"] == "blocked"
    assert "görsel" in snap["message"].lower()
    assert len(calls["preview"]) == 0

    assert pipe.auto.retry()["ok"] is True
    assert prepared == [True]
    assert pipe.auto.snapshot()["state"] == "awaiting_voice", pipe.auto.snapshot()["message"]
    saved = json.loads((pipe.draft_dir / "scenes.json").read_text(encoding="utf-8"))
    assert saved["scenes"][0]["support"]["kind"] == "image"
