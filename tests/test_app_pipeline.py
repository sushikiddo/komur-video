"""
tests/test_app_pipeline.py - app/pipeline.py için birim testleri (TDD Adım 1 - RED aşaması).
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import pytest

# Proje kökünü sys.path'e ekle
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import app.procs as procs
from app.pipeline import Pipeline


STATUS_KEYS = {
    'auto',
    'ideas', 'assistant', 'queue',
    'brand', 'readiness', 'history', 'draft_revision', 'direction_options', 'studio',
    'story_options',
    'engagement',
    "styles",
    "state",
    "step",
    "started",
    "draft",
    "changes",
    "warnings",
    "errors",
    "reverted",
    "message",
    "log",
    "video",
    "rendered_before",
    "out_ok",
    "dirty_scenes",
    "worlds",
    "tones",
    "preview",
}


@pytest.fixture
def pipeline_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    app_dir = tmp_path / "app"
    draft_dir = app_dir / "draft"
    prompts_dir = app_dir / "prompts"
    draft_dir.mkdir(parents=True, exist_ok=True)
    prompts_dir.mkdir(parents=True, exist_ok=True)

    (prompts_dir / "writer.txt").write_text("writer: {idea} {nn} {previous}", encoding="utf-8")
    (prompts_dir / "auditor.txt").write_text("auditor: {warnings}", encoding="utf-8")
    (prompts_dir / "repair.txt").write_text("repair: {errors}", encoding="utf-8")

    config = {
        "writer_model": "gemini-4-hydrogen-medium",
        "auditor_model": "gemini-4-neon-medium",
        "timeout": 30,
    }
    (app_dir / "config.json").write_text(json.dumps(config), encoding="utf-8")

    monkeypatch.setattr(procs, "DRAFT", draft_dir)
    monkeypatch.setattr(procs, "ROOT", tmp_path)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "localappdata"))

    # procs varsayılan sahteleri
    monkeypatch.setattr(procs, "git_snapshot", lambda: set())
    monkeypatch.setattr(procs, "revert_outside_draft", lambda before: [])
    monkeypatch.setattr(procs, "backup_dirty", lambda: {})
    monkeypatch.setattr(procs, "restore_dirty", lambda backup: [])
    monkeypatch.setattr(procs, "restore_secrets", lambda: True)
    monkeypatch.setattr(procs, "run_render", lambda log: 0)
    monkeypatch.setattr(procs, "commit_video", lambda nn, title: "commit_hash_123")
    monkeypatch.setattr(procs, "run_check", lambda path, **k: {"ok": True, "errors": [], "warnings": [], "text": ""})

    # Pipeline metotları için varsayılan sahteler
    monkeypatch.setattr(
        Pipeline,
        "read_committed",
        lambda self: {
            "engine": "elevenlabs",
            "voice": "komur_v2",
            "model": "eleven_multilingual_v2",
            "cover_at": 3.0,
            "max_pause": 0.4,
            "gap": 0.25,
            "title": "Eski Video",
            "slug": "05-eski-video",
        },
    )
    monkeypatch.setattr(Pipeline, "read_git_log", lambda self: "commit abc\nVideo 05: Eski Video")
    monkeypatch.setattr(Pipeline, "out_dir", lambda self: tmp_path / "out")

    return tmp_path


def test_write_flow_reaches_ready_with_changes(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft_path = pipeline_env / "app" / "draft" / "scenes.json"
    audit_path = pipeline_env / "app" / "draft" / "audit.json"

    expected_audit = [
        {"scene": "s1", "field": "text", "old": "eski metin", "new": "düzeltilmiş metin", "why": "kanıt yok"}
    ]

    def fake_gemini(short_prompt: str, model: str, timeout: int, runner=None):
        if not draft_path.exists():
            draft_path.write_text(
                json.dumps({
                    "slug": "06-yeni-video",
                    "title": "Yeni Video",
                    "scenes": [
                        {"id": "s1", "head": ["Başlık 1", "Başlık 2"], "text": "eski metin", "say": "eski metin"}
                    ],
                }),
                encoding="utf-8",
            )
        else:
            audit_path.write_text(json.dumps(expected_audit), encoding="utf-8")
            draft_path.write_text(
                json.dumps({
                    "slug": "06-yeni-video",
                    "title": "Yeni Video",
                    "scenes": [
                        {
                            "id": "s1",
                            "head": ["Başlık 1", "Başlık 2"],
                            "text": "düzeltilmiş metin",
                            "say": "düzeltilmiş metin",
                        }
                    ],
                }),
                encoding="utf-8",
            )
        return (0, "ok")

    monkeypatch.setattr(procs, "run_gemini", fake_gemini)
    monkeypatch.setattr(
        procs, "run_check", lambda path, **k: {"ok": True, "errors": [], "warnings": ["UYARI: test"], "text": ""}
    )

    pipe = Pipeline(pipeline_env, sync=True)
    res = pipe.start_write("Yeni bir video fikri")
    assert res is True

    status = pipe.status()
    assert set(status.keys()) == STATUS_KEYS
    assert status["state"] == "ready"
    assert status["changes"] == expected_audit
    assert status["draft"] is not None
    assert status["draft"]["slug"] == "06-yeni-video"
    assert status["errors"] == []
    assert status["warnings"] == ["UYARI: test"]


def test_write_retries_repair_once_on_check_errors(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft_path = pipeline_env / "app" / "draft" / "scenes.json"
    gemini_calls: list[tuple[str, str]] = []

    def fake_gemini(short_prompt: str, model: str, timeout: int, runner=None):
        gemini_calls.append((short_prompt, model))
        draft_path.write_text(
            json.dumps({
                "slug": "06-tamir-test",
                "title": "Tamir Test",
                "scenes": [
                    {"id": "s1", "head": ["H1", "H2"], "text": "Metin", "say": "Metin"}
                ],
            }),
            encoding="utf-8",
        )
        return (0, "ok")

    check_calls = 0

    def fake_check(path, **k):
        nonlocal check_calls
        check_calls += 1
        if check_calls == 1:
            return {"ok": False, "errors": ["HATA: kural hatası"], "warnings": [], "text": "HATA: kural hatası"}
        return {"ok": True, "errors": [], "warnings": [], "text": ""}

    monkeypatch.setattr(procs, "run_gemini", fake_gemini)
    monkeypatch.setattr(procs, "run_check", fake_check)

    pipe = Pipeline(pipeline_env, sync=True)
    res = pipe.start_write("Tamir gereken fikir")
    assert res is True

    assert len(gemini_calls) == 3
    status = pipe.status()
    assert status["state"] == "ready"
    assert status["errors"] == []


def test_gemini_failure_restores_previous_draft(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft_path = pipeline_env / "app" / "draft" / "scenes.json"
    initial_bytes = b'{"slug": "05-onceki", "title": "Onceki", "scenes": [{"id": "s0", "text": "onceki"}]}'
    draft_path.write_bytes(initial_bytes)

    def fake_failing_gemini(short_prompt: str, model: str, timeout: int, runner=None):
        draft_path.write_bytes(b'{"bozuk": true,')
        return (3, "gemini failed with exit code 3")

    monkeypatch.setattr(procs, "run_gemini", fake_failing_gemini)

    pipe = Pipeline(pipeline_env, sync=True)
    migrated_bytes = draft_path.read_bytes()
    import draft_store
    older = json.loads(initial_bytes)
    assert draft_store.load(draft_path, draft_store.revision_of(older)) == older
    pipe.start_write("Yeni fikir")

    status = pipe.status()
    assert status["state"] == "error"
    assert draft_path.read_bytes() == migrated_bytes


def test_busy_lock_rejects_second_job(pipeline_env: Path) -> None:
    pipe = Pipeline(pipeline_env, sync=True)
    acquired = pipe.lock.acquire(blocking=False)
    assert acquired is True
    try:
        res = pipe.start_write("İkinci iş")
        assert res is False
        res_render = pipe.start_render()
        assert res_render is False
    finally:
        pipe.lock.release()


def test_render_blocked_when_check_has_errors(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft_path = pipeline_env / "app" / "draft" / "scenes.json"
    draft_path.write_text(
        json.dumps({"slug": "06-hatali", "title": "Hatali", "scenes": []}),
        encoding="utf-8",
    )

    render_called = False

    def fake_render(log):
        nonlocal render_called
        render_called = True
        return 0

    monkeypatch.setattr(procs, "run_render", fake_render)
    monkeypatch.setattr(
        procs,
        "run_check",
        lambda path, **k: {"ok": False, "errors": ["HATA: sahne listesi boş"], "warnings": [], "text": ""},
    )

    pipe = Pipeline(pipeline_env, sync=True)
    pipe.save_draft({"slug": "06-hatali", "title": "Hatali", "scenes": []})

    res = pipe.start_render()
    assert res is False
    assert render_called is False


def test_render_failure_does_not_commit(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft_path = pipeline_env / "app" / "draft" / "scenes.json"
    draft_path.write_text(
        json.dumps({
            "slug": "06-render-hata",
            "title": "Render Hata",
            "scenes": [{"id": "s1", "head": ["A", "B"], "text": "Metin", "say": "Metin"}],
        }),
        encoding="utf-8",
    )

    monkeypatch.setattr(procs, "run_check", lambda path, **k: {"ok": True, "errors": [], "warnings": [], "text": ""})
    monkeypatch.setattr(procs, "restore_secrets", lambda: True)
    monkeypatch.setattr(procs, "run_render", lambda log: 1)

    commit_called = False

    def fake_commit(nn: int, title: str):
        nonlocal commit_called
        commit_called = True
        return "sha123"

    monkeypatch.setattr(procs, "commit_video", fake_commit)

    pipe = Pipeline(pipeline_env, sync=True)
    pipe.save_draft(json.loads(draft_path.read_text(encoding="utf-8")))

    res = pipe.start_render()
    assert res is True
    status = pipe.status()
    assert status["state"] == "error"
    assert commit_called is False


def test_render_works_without_env(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft_path = pipeline_env / "app" / "draft" / "scenes.json"
    draft_path.write_text(
        json.dumps({
            "slug": "06-env-yok",
            "title": "Env Yok",
            "scenes": [{"id": "s1", "head": ["A", "B"], "text": "Metin", "say": "Metin"}],
        }),
        encoding="utf-8",
    )

    monkeypatch.setattr(procs, "run_check", lambda path, **k: {"ok": True, "errors": [], "warnings": [], "text": ""})
    monkeypatch.setattr(procs, "restore_secrets", lambda: False)

    render_called = False

    def fake_render(log):
        nonlocal render_called
        render_called = True
        return 0

    monkeypatch.setattr(procs, "run_render", fake_render)

    pipe = Pipeline(pipeline_env, sync=True)
    pipe.save_draft(json.loads(draft_path.read_text(encoding="utf-8")))

    pipe.start_render()
    status = pipe.status()
    assert status["state"] == "done"
    assert render_called


def test_save_draft_syncs_say_and_keeps_fixed_keys(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft_path = pipeline_env / "app" / "draft" / "scenes.json"

    pipe = Pipeline(pipeline_env, sync=True)

    input_draft = {
        "title": "Kaydedilen Başlık",
        "slug": "06-kayit",
        "voice": "Ece",
        "engine": "yanlis_motor",
        "cover_at": 99.0,
        "scenes": [
            {"id": "s1", "head": ["A", "B"], "text": "Doğru metin", "say": "Eski ses"},
            {"id": "s2", "head": ["C", "D"], "text": "İkinci metin"},
        ],
    }

    res = pipe.save_draft(input_draft)
    assert res.get("ok") is True

    saved = json.loads(draft_path.read_text(encoding="utf-8"))
    assert saved["voice"] == "Ece"
    assert saved["engine"] == "voicestudio"
    assert saved["model"] == "omnivoice-q8"
    assert saved["cover_at"] == 99.0  # editor owns the selected cover frame
    assert saved["max_pause"] == 0.4
    assert saved["gap"] == 0.25
    assert saved["title"] == "Kaydedilen Başlık"
    assert saved["slug"] == "06-kayit"
    assert saved["scenes"][0]["say"] == "Doğru metin"
    assert saved["scenes"][1]["say"] == "İkinci metin"


def test_auditor_model_fallback(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft_path = pipeline_env / "app" / "draft" / "scenes.json"
    models_called: list[str] = []

    def fake_gemini(short_prompt: str, model: str, timeout: int, runner=None):
        models_called.append(model)
        if not draft_path.exists():
            draft_path.write_text(
                json.dumps({
                    "slug": "06-fallback",
                    "title": "Fallback",
                    "scenes": [{"id": "s1", "head": ["A", "B"], "text": "Metin", "say": "Metin"}],
                }),
                encoding="utf-8",
            )
        if model == "gemini-4-neon-medium":
            return (1, "model unsupported or rate limited")
        return (0, "ok")

    monkeypatch.setattr(procs, "run_gemini", fake_gemini)
    monkeypatch.setattr(procs, "run_check", lambda path, **k: {"ok": True, "errors": [], "warnings": [], "text": ""})

    pipe = Pipeline(pipeline_env, sync=True)
    res = pipe.start_write("Fallback testi fikri")
    assert res is True

    assert "gemini-4-neon-medium" in models_called
    assert models_called.count("gemini-4-hydrogen-medium") >= 2
    status = pipe.status()
    assert status["state"] == "ready"
    msg = status["message"].lower()
    assert any(term in msg for term in ["fallback", "düştü", "düşüldü", "dusuldu", "gemini-4-hydrogen-medium", "model"])


def test_render_success_copies_draft_commits_and_sets_done(
    pipeline_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    draft_path = pipeline_env / "app" / "draft" / "scenes.json"
    root_scenes_path = pipeline_env / "scenes.json"

    initial_draft = {
        "slug": "06-basarili-render",
        "title": "Başarılı Render",
        "scenes": [{"id": "s1", "head": ["A", "B"], "text": "Metin", "say": "Metin"}],
    }
    draft_path.write_text(json.dumps(initial_draft), encoding="utf-8")

    monkeypatch.setattr(procs, "run_check", lambda path, **k: {"ok": True, "errors": [], "warnings": [], "text": ""})
    monkeypatch.setattr(procs, "restore_secrets", lambda: True)
    monkeypatch.setattr(procs, "run_render", lambda log: 0)

    commit_args: list[tuple[int, str]] = []

    def fake_commit(nn: int, title: str):
        commit_args.append((nn, title))
        return "sha987654"

    monkeypatch.setattr(procs, "commit_video", fake_commit)

    pipe = Pipeline(pipeline_env, sync=True)
    pipe.save_draft(initial_draft)

    res = pipe.start_render()
    assert res is True

    assert root_scenes_path.exists()
    assert json.loads(root_scenes_path.read_text(encoding="utf-8"))["slug"] == "06-basarili-render"

    assert len(commit_args) == 1
    assert commit_args[0][0] == 6
    assert commit_args[0][1] == "Başarılı Render"

    status = pipe.status()
    assert status["state"] == "done"
    assert status["video"] is not None
    assert "06-basarili-render.mp4" in status["video"]


def _write_draft(env: Path, slug: str = "06-x", title: str = "X") -> None:
    d = env / "app" / "draft"
    d.mkdir(parents=True, exist_ok=True)
    (d / "scenes.json").write_text(
        json.dumps({"slug": slug, "title": title, "scenes": [{"id": "a", "text": "t", "say": "t"}]}),
        encoding="utf-8",
    )


def test_unexpected_write_exception_sets_error(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (pipeline_env / "app" / "prompts" / "writer.txt").unlink()
    pipe = Pipeline(pipeline_env, sync=True)
    assert pipe.start_write("fikir") is True
    st = pipe.status()
    assert st["state"] == "error"
    assert st["message"]
    assert pipe.lock.acquire(blocking=False) is True


def test_commit_failure_after_render_keeps_video_done(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write_draft(pipeline_env)

    def boom(nn, title):
        raise RuntimeError("git yok")

    monkeypatch.setattr(procs, "commit_video", boom)
    pipe = Pipeline(pipeline_env, sync=True)
    assert pipe.start_render() is True
    st = pipe.status()
    assert st["state"] == "done"
    assert st["video"].endswith("06-x.mp4")
    assert "commit" in st["message"].lower() or "kayıt" in st["message"].lower()


def test_new_write_resets_reverted_and_rendered_before(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pipe = Pipeline(pipeline_env, sync=True)
    pipe._status["reverted"] = ["eski.txt"]
    pipe._status["rendered_before"] = True

    def fake_gemini(short_prompt, model, timeout, runner=None):
        _write_draft(pipeline_env, slug="06-yeni")
        return 0, "ok"

    monkeypatch.setattr(procs, "run_gemini", fake_gemini)
    pipe.start_write("fikir")
    st = pipe.status()
    assert st["reverted"] == []
    assert st["rendered_before"] is False


def test_render_rechecks_draft_before_starting(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write_draft(pipeline_env)
    rendered = []
    monkeypatch.setattr(procs, "run_check", lambda path, **k: {"ok": False, "errors": ["HATA: [a] bozuk"], "warnings": [], "text": ""})
    monkeypatch.setattr(procs, "run_render", lambda log: rendered.append(1) or 0)
    pipe = Pipeline(pipeline_env, sync=True)  # yeniden başlatılmış gibi: _status["errors"] boş
    assert pipe.start_render() is False
    assert rendered == []
    assert pipe.status()["errors"] == ["HATA: [a] bozuk"]


def test_rewrite_without_idea_is_rejected_and_idea_survives_restart(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake_gemini(short_prompt, model, timeout, runner=None):
        calls.append(model)
        _write_draft(pipeline_env)
        return 0, "ok"

    monkeypatch.setattr(procs, "run_gemini", fake_gemini)
    assert Pipeline(pipeline_env, sync=True).start_rewrite() is False
    assert calls == []
    Pipeline(pipeline_env, sync=True).start_write("kalıcı fikir")
    restarted = Pipeline(pipeline_env, sync=True)
    assert restarted.last_idea == "kalıcı fikir"


def test_gemini_change_to_preexisting_dirty_file_is_restored(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    restored = []
    monkeypatch.setattr(procs, "backup_dirty", lambda: {"scenes.json": b"onceki"})
    monkeypatch.setattr(procs, "restore_dirty", lambda backup: restored.append(backup) or ["scenes.json"])

    def fake_gemini(short_prompt, model, timeout, runner=None):
        _write_draft(pipeline_env)
        return 0, "ok"

    monkeypatch.setattr(procs, "run_gemini", fake_gemini)
    pipe = Pipeline(pipeline_env, sync=True)
    pipe.start_write("fikir")
    assert restored and restored[0] == {"scenes.json": b"onceki"}
    assert "scenes.json" in pipe.status()["reverted"]


def test_render_waits_while_gemini_runs(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft_path = pipeline_env / "app" / "draft" / "scenes.json"
    draft_path.write_text(
        json.dumps({
            "slug": "06-gemini-mesgul",
            "title": "Gemini Meşgul",
            "scenes": [{"id": "s1", "head": ["A", "B"], "text": "Metin", "say": "Metin"}],
        }),
        encoding="utf-8",
    )
    monkeypatch.setattr(procs, "run_check", lambda path, **k: {"ok": True, "errors": [], "warnings": [], "text": ""})
    monkeypatch.setattr(procs, "gemini_busy", lambda: True)
    touched = []
    monkeypatch.setattr(procs, "restore_secrets", lambda: touched.append("restore") or True)
    monkeypatch.setattr(procs, "run_render", lambda log: touched.append("render") or 0)

    pipe = Pipeline(pipeline_env, sync=True)
    pipe.save_draft(json.loads(draft_path.read_text(encoding="utf-8")))
    pipe.start_render()
    status = pipe.status()
    assert status["state"] == "error"
    assert "Gemini" in status["message"]
    assert touched == []


def test_pipeline_allows_recent_worlds_in_check(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(procs, "video_commits", lambda: [("Video 05: x", '{"world": "neon"}')])
    seen = {}

    def fake_check(path, **k):
        seen.update(k)
        return {"ok": True, "errors": [], "warnings": [], "text": ""}

    monkeypatch.setattr(procs, "run_check", fake_check)
    pipe = Pipeline(pipeline_env, sync=True)
    pipe.save_draft({"slug": "06-x", "title": "X", "world": "defter",
                     "scenes": [{"id": "s1", "head": ["A", "B"], "text": "Metin", "say": "Metin"}]})
    assert seen == {"banned": [], "banned_styles": ["klasik"], "require_world": True, "require_visual_plan": False}


def test_status_lists_worlds(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(procs, "video_commits", lambda: [("Video 05: x", '{"world": "neon"}')])
    st = Pipeline(pipeline_env, sync=True).status()
    by = {w["id"]: w for w in st["worlds"]}
    assert by["neon"]["allowed"] is True and by['neon']['recent'] is True
    assert by["defter"]["allowed"] is True and by["defter"]["name"]


def test_writer_prompt_gets_allowed_worlds(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(procs, "video_commits", lambda: [("Video 05: x", '{"world": "neon"}')])
    (pipeline_env / "app" / "prompts" / "writer.txt").write_text("W {worlds}", encoding="utf-8")
    prompts = []

    def fake_gemini(short_prompt, model, timeout, runner=None):
        prompts.append(short_prompt)
        return 3, "durdu"

    monkeypatch.setattr(procs, "run_gemini", fake_gemini)
    Pipeline(pipeline_env, sync=True).start_write("fikir")
    task = (pipeline_env / "app" / "draft" / "task.md").read_text(encoding="utf-8")
    assert "defter:" in task and "neon:" in task


def test_pipeline_does_not_cache_empty_banned(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}

    def commits():
        calls["n"] += 1
        return [] if calls["n"] == 1 else [("Video 05: x", '{"world": "neon"}')]

    monkeypatch.setattr(procs, "video_commits", commits)
    p = Pipeline(pipeline_env)
    assert p._banned(None) == []
    assert p._banned(None) == ["neon"]


def _style_commits():
    return [("Video 08: a", '{"style": "hikaye"}'), ("Video 07: b", '{"style": "soru-cevap"}'),
            ("Video 06: c", None), ("Video 05: d", '{"style": "once-sonra"}')]


def test_pipeline_bans_last_three_styles_in_check(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(procs, "video_commits", _style_commits)
    seen = {}

    def fake_check(path, **k):
        seen.update(k)
        return {"ok": True, "errors": [], "warnings": [], "text": ""}

    monkeypatch.setattr(procs, "run_check", fake_check)
    pipe = Pipeline(pipeline_env, sync=True)
    pipe.save_draft({"slug": "09-x", "title": "X", "world": "defter", "style": "geri-sayim",
                     "scenes": [{"id": "s1", "head": ["A", "B"], "text": "Metin", "say": "Metin"}]})
    assert seen["banned_styles"] == ["hikaye", "soru-cevap", "klasik"]
    assert seen["require_world"] is True


def test_status_lists_styles(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(procs, "video_commits", lambda: [])
    st = Pipeline(pipeline_env, sync=True).status()
    assert [s["id"] for s in st["styles"]][:2] == ["klasik", "geri-sayim"] and all(s["name"] for s in st["styles"])


def test_writer_prompt_gets_allowed_styles_and_values(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(procs, "video_commits", _style_commits)
    (pipeline_env / "app" / "prompts" / "writer.txt").write_text("S {styles} L {layouts} K {komur}", encoding="utf-8")
    monkeypatch.setattr(procs, "run_gemini", lambda *a, **k: (3, "durdu"))
    Pipeline(pipeline_env, sync=True).start_write("fikir")
    task = (pipeline_env / "app" / "draft" / "task.md").read_text(encoding="utf-8")
    # sıradaki video 06: kendi (Video 06) tarzı yasak sayılmaz; son 3 = 05, 07, 08
    assert "geri-sayim:" in task and "mit-gercek:" in task and "klasik:" in task
    assert "hikaye:" not in task and "soru-cevap:" not in task and "once-sonra:" not in task
    assert "yakin:" in task and "gizli:" in task


def test_warnings_recomputed_after_visuals(pipeline_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import visuals

    draft_path = pipeline_env / "app" / "draft" / "scenes.json"

    def fake_gemini(short_prompt: str, model: str, timeout: int, runner=None):
        draft_path.write_text(
            json.dumps({
                "slug": "06-gorsel-uyari",
                "title": "Görsel Uyarı Testi",
                "world": "gece",
                "scenes": [
                    {
                        "id": "s1",
                        "head": ["Başlık 1", "Başlık 2"],
                        "text": "Kısa bir anlatım metni.",
                        "say": "Kısa bir anlatım metni.",
                    }
                ],
            }),
            encoding="utf-8",
        )
        return (0, "ok")

    def fake_prepare(root, cfg, log, *args, **kwargs):
        cfg["scenes"][0]["support"] = {"src": "assets/support/s1.png"}
        return []

    check_calls: list[bool] = []

    def fake_check(path: Path, *, require_visual_plan: bool = False) -> dict:
        check_calls.append(require_visual_plan)
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        has_src = bool((data["scenes"][0].get("support") or {}).get("src"))
        if has_src:
            return {"ok": True, "errors": [], "warnings": [], "text": ""}
        return {
            "ok": True,
            "errors": [],
            "warnings": ["sinema düzeninin gerçek görseli yok"],
            "text": "",
        }

    monkeypatch.setattr(procs, "run_gemini", fake_gemini)
    monkeypatch.setattr(visuals, "prepare", fake_prepare)

    pipe = Pipeline(pipeline_env, sync=True)
    monkeypatch.setattr(pipe, "_check", fake_check)

    assert pipe.start_write("Görsel sonrası uyarı testi") is True
    assert "sinema düzeninin gerçek görseli yok" not in pipe.status()["warnings"]
    assert len(check_calls) >= 3
