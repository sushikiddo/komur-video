"""Ses önizleme ve özgünlük uyarısı: Pipeline ve sunucu uçları."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import app.procs as procs
from app.pipeline import Pipeline
from app.server import make_server
import tones
from test_app_pipeline import pipeline_env  # noqa: F401  (fixture)


def _write_draft(env: Path, title: str = "Yeni Video", slug: str = "06-yeni-video") -> Path:
    p = env / "app" / "draft" / "scenes.json"
    p.write_text(json.dumps({"slug": slug, "title": title, "scenes": [
        {"id": "s1", "head": ["A", "B"], "text": "Merhaba", "say": "Merhaba", "tone": "merakli"}]}),
        encoding="utf-8")
    return p


# ---------- konu benzerliği uyarısı ----------
def test_save_draft_warns_when_title_similar_to_previous(pipeline_env, monkeypatch):  # noqa: F811
    monkeypatch.setattr(procs, "video_commits", lambda: [
        ("Video 05: Eski", json.dumps({"title": "Claude Code Kotası Nasıl Kurtarılır"})),
        ("Video 04: Başka", json.dumps({"title": "Tamamen Alakasız Bir Konu Burada"})),
    ])
    pipe = Pipeline(pipeline_env, sync=True)
    data=json.loads(_write_draft(pipeline_env,"Claude Code Kotası Nasıl Kurtarılır?","06-x").read_text(encoding='utf-8'))
    res = pipe.save_draft(data)
    assert any("Konu son videolardan birine çok benziyor: 'Claude Code Kotası Nasıl Kurtarılır'" in w
               for w in res["warnings"])
    assert res["warnings"] == pipe.status()["warnings"]
    data['title']='Bambaşka Bir Hikâye'
    res = pipe.save_draft(data)
    assert not any("benziyor" in w for w in res["warnings"])


def test_similar_title_excludes_current_video_itself(pipeline_env, monkeypatch):  # noqa: F811
    monkeypatch.setattr(procs, "video_commits", lambda: [
        ("Video 06: Aynı", json.dumps({"title": "Aynı Başlık Yeniden Render"}))])
    pipe = Pipeline(pipeline_env, sync=True)
    data=json.loads(_write_draft(pipeline_env,"Aynı Başlık Yeniden Render","06-x").read_text(encoding='utf-8'))
    res = pipe.save_draft(data)
    assert not any("benziyor" in w for w in res["warnings"])


# ---------- önizleme ----------
def test_status_has_tones_and_preview(pipeline_env):  # noqa: F811
    st = Pipeline(pipeline_env, sync=True).status()
    assert [t["id"] for t in st["tones"]] == list(tones.TONES)
    assert st["tones"][0]["desc"] == tones.TONE_DESC["heyecanli"]
    assert st["preview"]["state"] == "idle"


def test_start_preview_only_when_ready(pipeline_env, monkeypatch):  # noqa: F811
    called = []
    monkeypatch.setattr(procs, "run_preview", lambda path, log, options=None, **kw: called.append(path) or 0)
    pipe = Pipeline(pipeline_env, sync=True)
    _write_draft(pipeline_env)
    assert pipe.start_preview() is False  # state idle
    assert called == []
    pipe._status["state"] = "ready"
    assert pipe.start_preview() is True
    assert called == [pipeline_env / "app" / "draft" / "scenes.json"]
    st = pipe.status()
    assert st["state"] == "ready" and st["preview"]["state"] == "ready" and st["preview"]["version"] == 1
    pipe._status['state']='done'
    assert pipe.start_preview() is True  # a finished video can still audition its cached take
    assert pipe.status()['state']=='done'


def test_preview_failure_sets_error_not_state(pipeline_env, monkeypatch):  # noqa: F811
    monkeypatch.setattr(procs, "run_preview", lambda path, log, options=None, **kw: 1)
    pipe = Pipeline(pipeline_env, sync=True)
    _write_draft(pipeline_env)
    pipe._status["state"] = "ready"
    assert pipe.start_preview() is True
    st = pipe.status()
    assert st["state"] == "ready" and st["preview"]["state"] == "error" and st["preview"]["message"]


def test_preview_refused_without_env_or_busy_gemini(pipeline_env, monkeypatch):  # noqa: F811
    monkeypatch.setattr(procs, "run_preview", lambda path, log, options=None, **kw: 0)
    pipe = Pipeline(pipeline_env, sync=True)
    _write_draft(pipeline_env)
    pipe._status["state"] = "ready"
    monkeypatch.setattr(procs, "restore_secrets", lambda: False)
    pipe.start_preview()
    assert pipe.status()["preview"]["state"] == "error"
    monkeypatch.setattr(procs, "restore_secrets", lambda: True)
    monkeypatch.setattr(procs, "gemini_busy", lambda: True)
    pipe.start_preview()
    assert pipe.status()["preview"]["state"] == "error"


def test_preview_file_path(pipeline_env):  # noqa: F811
    pipe = Pipeline(pipeline_env, sync=True)
    assert pipe.preview_file() is None
    f = pipeline_env / ".build" / "preview.mp3"
    f.parent.mkdir()
    f.write_bytes(b"abc")
    assert pipe.preview_file() == f


# ---------- sunucu ----------
class FakePipe:
    def __init__(self, out: Path, mp3: Path | None):
        self._out, self.mp3, self.busy, self.previews = out, mp3, False, 0

    def out_dir(self):
        return self._out

    def status(self):
        return {"state": "ready"}

    def start_preview(self):
        if self.busy:
            return False
        self.previews += 1
        return True

    def preview_file(self):
        return self.mp3


@pytest.fixture
def served_preview(tmp_path):
    mp3 = tmp_path / "preview.mp3"
    mp3.write_bytes(bytes(range(100)))
    pipe = FakePipe(tmp_path, mp3)
    srv = make_server(pipe, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", pipe
    srv.shutdown()
    srv.server_close()


def _post(url):
    req = urllib.request.Request(url, data=b"{}", method="POST", headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req)


def test_api_preview_starts_and_409_when_busy(served_preview):
    base, pipe = served_preview
    with _post(base + "/api/preview") as r:
        assert json.loads(r.read())["ok"] is True
    assert pipe.previews == 1
    pipe.busy = True
    with pytest.raises(urllib.error.HTTPError) as e:
        _post(base + "/api/preview")
    assert e.value.code == 409


def test_get_preview_mp3_serves_audio_with_range(served_preview):
    base, _ = served_preview
    with urllib.request.urlopen(base + "/preview.mp3") as r:
        assert r.headers["Content-Type"] == "audio/mpeg" and r.read() == bytes(range(100))
    req = urllib.request.Request(base + "/preview.mp3?v=2", headers={"Range": "bytes=5-9"})
    with urllib.request.urlopen(req) as r:
        assert r.status == 206 and r.read() == bytes(range(5, 10))


def test_get_preview_mp3_404_when_missing(served_preview):
    base, pipe = served_preview
    pipe.mp3 = None
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(base + "/preview.mp3")
    assert e.value.code == 404
