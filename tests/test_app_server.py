from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from app.server import make_server


class FakeAuto:
    def __init__(self) -> None:
        self.started: list[str] = []
        self.approved: list[int | None] = []
        self.cancelled: int = 0
        self.retried: int = 0

    def start(self, idea: str) -> dict:
        if not str(idea).strip():
            return {"ok": False, "message": "Fikir boş."}
        self.started.append(idea)
        return {"ok": True, "message": ""}

    def approve_voice(self, quota_remaining: int | None) -> dict:
        self.approved.append(quota_remaining)
        return {"ok": True, "message": ""}

    def cancel(self) -> dict:
        self.cancelled += 1
        return {"ok": True, "message": ""}

    def retry(self) -> dict:
        self.retried += 1
        return {"ok": True, "message": ""}

    def snapshot(self) -> dict:
        return {
            "state": "idle",
            "step": "",
            "idea": "",
            "history": [],
            "preview_url": "",
            "characters": 0,
            "message": "",
            "stale": False,
        }


class FakePipeline:
    def __init__(self, out: Path, busy: bool = False) -> None:
        self._out = out
        self.busy = busy
        self.ideas: list[str] = []
        self.auto = FakeAuto()

    def out_dir(self) -> Path:
        return self._out

    def status(self) -> dict:
        return {"state": "idle", "video": None}

    def start_write(self, idea: str) -> bool:
        if self.busy:
            return False
        self.ideas.append(idea)
        return True

    def start_rewrite(self) -> bool:
        return not self.busy

    def start_render(self) -> bool:
        return not self.busy

    def save_draft(self, scenes: dict, *, base_revision=None) -> dict:
        return {"ok": True, "errors": [], "warnings": []}


@pytest.fixture
def served(tmp_path: Path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "06-x.mp4").write_bytes(bytes(range(256)) * 4)
    (tmp_path / ".env").write_text("SECRET=1", encoding="utf-8")
    pipe = FakePipeline(out)
    srv = make_server(pipe, port=0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    yield base, pipe, srv
    srv.shutdown()
    srv.server_close()


def _post(url: str, body: dict | None = None):
    data = json.dumps(body or {}).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST", headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req)


def test_status_json(served) -> None:
    base, _, _ = served
    with urllib.request.urlopen(base + "/api/status") as r:
        assert r.status == 200
        assert json.loads(r.read())["state"] == "idle"


def test_write_passes_idea_and_returns_409_when_busy(served) -> None:
    base, pipe, _ = served
    with _post(base + "/api/write", {"idea": "örnek fikir"}) as r:
        assert json.loads(r.read())["ok"] is True
    assert pipe.ideas == ["örnek fikir"]
    pipe.busy = True
    with pytest.raises(urllib.error.HTTPError) as e:
        _post(base + "/api/write", {"idea": "ikinci"})
    assert e.value.code == 409


def test_video_range_returns_206(served) -> None:
    base, _, _ = served
    req = urllib.request.Request(base + "/video/06-x.mp4", headers={"Range": "bytes=10-19"})
    with urllib.request.urlopen(req) as r:
        assert r.status == 206
        assert r.headers["Content-Range"] == "bytes 10-19/1024"
        assert r.read() == bytes(range(10, 20))


def test_video_path_traversal_rejected(served) -> None:
    base, _, _ = served
    for path in ("/video/..%2F.env", "/video/../.env", "/video/..%5C.env"):
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(base + path)
        assert e.value.code == 404


def test_bind_is_localhost(served) -> None:
    _, _, srv = served
    assert srv.server_address[0] == "127.0.0.1"


def test_post_rejects_non_json_content_type(served) -> None:
    base, pipe, _ = served
    req = urllib.request.Request(base + "/api/render", data=b"{}", method="POST", headers={"Content-Type": "text/plain"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req)
    assert e.value.code == 415


def test_post_rejects_foreign_origin(served) -> None:
    base, pipe, _ = served
    req = urllib.request.Request(base + "/api/write", data=b'{"idea": "x"}', method="POST",
                                 headers={"Content-Type": "application/json", "Origin": "http://evil.example"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req)
    assert e.value.code == 403
    assert pipe.ideas == []


def test_media_is_not_cached(served) -> None:
    base, _, _ = served
    with urllib.request.urlopen(base + "/video/06-x.mp4") as r:
        assert r.headers["Cache-Control"] == "no-store"


def test_world_preview_serves_only_bundled_images(served,tmp_path,monkeypatch):
    from app import server
    monkeypatch.setattr(server,'STATIC',tmp_path)
    folder=tmp_path/'worlds';folder.mkdir()
    (folder/'muze.webp').write_bytes(b'webp-fixture')
    base,_,_=served
    with urllib.request.urlopen(base+'/world-preview/muze.webp') as response:
        assert response.headers['Content-Type']=='image/webp'
        assert response.read()==b'webp-fixture'
    for name in ('missing.webp','..%2F.env','..%5C.env'):
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(base+'/world-preview/'+name)
        assert error.value.code==404


def test_foreign_host_cannot_read_local_draft(served):
    base,_,_=served
    req=urllib.request.Request(base+'/api/status',headers={'Host':'attacker.example'})
    with pytest.raises(urllib.error.HTTPError) as error:urllib.request.urlopen(req)
    assert error.value.code==403


def test_studio_has_security_headers(served):
    base,_,_=served
    with urllib.request.urlopen(base+'/') as response:
        assert response.headers['X-Content-Type-Options']=='nosniff'
        assert "script-src 'self'" in response.headers['Content-Security-Policy']
        assert response.headers['X-Frame-Options']=='SAMEORIGIN'


def test_studio_routes_serve_only_scoped_media(served,tmp_path):
    base,pipe,_=served;pipe.root=tmp_path
    key='a'*32
    folder=tmp_path/'.build/visual-previews'/key;folder.mkdir(parents=True)
    (folder/'index.html').write_text('<p>rehearsal</p>')
    assets=tmp_path/'assets/support';assets.mkdir(parents=True)
    (assets/'proof.png').write_bytes(b'png')
    raw=tmp_path/'raw.mp3';raw.write_bytes(b'cached take')
    approved=[]
    def take(ident):
        approved.append(ident)
        return raw if ident==key else None
    pipe.take_file=take
    with urllib.request.urlopen(base+f'/voice-take/{key}.mp3') as response:
        assert response.read()==b'cached take'
    with urllib.request.urlopen(base+f'/draft-preview/{key}/index.html') as response:
        assert response.headers['Content-Type'].startswith('text/html')
    with urllib.request.urlopen(base+f'/draft-preview/{key}/assets/support/proof.png') as response:
        assert response.read()==b'png'
    for path in (f'/voice-take/{"b"*32}.mp3','/voice-take/..%2F.env',
                 f'/draft-preview/{key}/..%2F.env',f'/draft-preview/{key}/assets/%2e%2e/.env',
                 f'/draft-preview/{"b"*32}/index.html',f'/draft-preview/{key}/assets/voice.m4a'):
        with pytest.raises(urllib.error.HTTPError) as error:urllib.request.urlopen(base+path)
        assert error.value.code==404
    assert approved==[key,'b'*32]


def test_studio_actions_preserve_conflict_and_origin_contract(served):
    base,pipe,_=served;calls=[]
    def save(data,base_revision=None):
        calls.append((data,base_revision))
        return {'ok':False,'conflict':True,'message':'changed'}
    pipe.save_draft=save
    with pytest.raises(urllib.error.HTTPError) as error:
        _post(base+'/api/save',{'scenes':{'title':'x'},'base_revision':'old'})
    assert error.value.code==409 and calls==[({'title':'x'},'old')]
    pipe.restore_draft=lambda ident:{'ok':ident=='known'}
    with _post(base+'/api/restore',{'id':'known'}) as response:assert json.loads(response.read())['ok']
    pipe.visual_preview=lambda:{'ok':True,'timing':'estimated'}
    with _post(base+'/api/visual-preview') as response:assert json.loads(response.read())['timing']=='estimated'
    request=urllib.request.Request(base+'/api/restore',data=b'{"id":"known"}',
        headers={'Content-Type':'application/json','Origin':'https://evil.example'})
    with pytest.raises(urllib.error.HTTPError) as error:urllib.request.urlopen(request)
    assert error.value.code==403


def test_dropped_browser_connection_is_not_reported(capsys):
    from app.server import QuietServer
    srv = QuietServer.__new__(QuietServer)
    for exc in (ConnectionAbortedError(), ConnectionResetError(), BrokenPipeError()):
        try:
            raise exc
        except OSError:
            srv.handle_error(None, ('127.0.0.1', 1))
    assert capsys.readouterr().err == ''
    try:
        raise ValueError('gerçek hata')
    except ValueError:
        srv.handle_error(None, ('127.0.0.1', 1))
    assert 'gerçek hata' in capsys.readouterr().err


def _real_pipeline_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import app.procs as procs
    from app.pipeline import Pipeline

    draft_dir = tmp_path / "app" / "draft"
    draft_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(procs, "DRAFT", draft_dir)
    monkeypatch.setattr(procs, "ROOT", tmp_path)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "localappdata"))
    monkeypatch.setattr(procs, "video_commits", lambda: [])
    monkeypatch.setattr(Pipeline, "check_dirty_scenes", lambda self: False)
    monkeypatch.setattr(Pipeline, "out_dir", lambda self: tmp_path / "out")

    pipe = Pipeline(tmp_path, sync=True)
    srv = make_server(pipe, port=0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    return base, pipe, srv


def test_auto_start_route(served) -> None:
    base, pipe, _ = served
    with _post(base + "/api/auto/start", {"idea": "x"}) as r:
        assert r.status == 200
        assert json.loads(r.read())["ok"] is True
    assert pipe.auto.started == ["x"]


def test_auto_start_empty_idea_400(served) -> None:
    base, pipe, _ = served
    with pytest.raises(urllib.error.HTTPError) as e:
        _post(base + "/api/auto/start", {"idea": "   "})
    assert e.value.code == 400
    assert pipe.auto.started == []


def test_approve_passes_quota_remaining(served, monkeypatch: pytest.MonkeyPatch) -> None:
    import build
    import production

    base, pipe, _ = served
    monkeypatch.setattr(build, "_eleven_key", lambda: "fake-key")

    monkeypatch.setattr(
        production,
        "quota",
        lambda key: {"state": "known", "remaining": 700, "limit": 1000, "used": 300, "message": ""},
    )
    with _post(base + "/api/auto/approve-voice", {}) as r:
        assert r.status == 200
        assert json.loads(r.read())["ok"] is True

    monkeypatch.setattr(
        production,
        "quota",
        lambda key: {"state": "unknown", "remaining": None, "limit": None, "used": None, "message": ""},
    )
    with _post(base + "/api/auto/approve-voice", {}) as r:
        assert r.status == 200
        assert json.loads(r.read())["ok"] is True

    assert pipe.auto.approved == [700, None]


def test_manual_write_busy_during_auto(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    base, pipe, srv = _real_pipeline_server(tmp_path, monkeypatch)
    try:
        assert pipe.lock.acquire(blocking=False) is True
        try:
            with pytest.raises(urllib.error.HTTPError) as e:
                _post(base + "/api/write", {"idea": "elle fikir"})
            assert e.value.code == 409
        finally:
            pipe.lock.release()
    finally:
        srv.shutdown()
        srv.server_close()


def test_status_has_auto(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    base, _, srv = _real_pipeline_server(tmp_path, monkeypatch)
    try:
        with urllib.request.urlopen(base + "/api/status") as r:
            assert r.status == 200
            body = json.loads(r.read())
        assert "auto" in body
        assert body["auto"]["state"] == "idle"
    finally:
        srv.shutdown()
        srv.server_close()
