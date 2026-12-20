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
        self.approved: list[str | None] = []
        self.cancelled: int = 0
        self.retried: int = 0

    def start(self, idea: str) -> dict:
        if not str(idea).strip():
            return {"ok": False, "message": "Fikir boş."}
        self.started.append(idea)
        return {"ok": True, "message": ""}

    def approve_voice(self, voice: str | None) -> dict:
        self.approved.append(voice)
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
        self.root = out.parent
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


def test_approve_passes_selected_local_voice(served) -> None:
    base, pipe, _ = served
    with _post(base + "/api/auto/approve-voice", {"voice": "Duru"}) as response:
        assert json.load(response)["ok"]
    assert pipe.auto.approved == ["Duru"]

    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(base + "/api/auto/quota")
    assert error.value.code == 404


def test_voice_preference_persists_after_restart(tmp_path, monkeypatch):
    from app.pipeline import Pipeline

    base, _, server = _real_pipeline_server(tmp_path, monkeypatch)
    try:
        with urllib.request.urlopen(base + "/api/local-voice") as response:
            assert json.load(response)["default_voice"] == "Eric"
        with _post(base + "/api/local-voice/preference", {"voice": "Selin"}) as response:
            assert json.load(response)["voice"] == "Selin"
        assert Pipeline(tmp_path).voice_preference() == "Selin"
        with pytest.raises(urllib.error.HTTPError) as error:
            _post(base + "/api/local-voice/preference", {"voice": ["Duru"]})
        assert error.value.code == 400
    finally:
        server.shutdown()
        server.server_close()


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


@pytest.fixture
def local_voice_worker(tmp_path, monkeypatch):
    from app import local_voice

    script = tmp_path / "voice_worker.py"
    script.write_text(
        """
import sys
import wave

assert sys.argv[1] == '--web'
assert sys.argv[2] in ('Duru', 'Alp')
spoken = sys.stdin.read()
assert 'Kömür' in spoken
assert '12' not in spoken
with wave.open(sys.argv[3], 'wb') as target:
    target.setparams((1, 2, 24000, 0, 'NONE', 'not compressed'))
    target.writeframes(b'\\x01\\x00' * 2400)
""",
        encoding="utf-8",
    )
    monkeypatch.setattr(local_voice, "engine_script", lambda: script)
    return script


def test_local_voice_accepts_free_text_and_current_draft(served, local_voice_worker):
    base, _, _ = served
    with urllib.request.urlopen(base + "/api/local-voice") as response:
        options = json.load(response)
    assert options["available"]
    assert {voice["name"] for voice in options["voices"]} == {
        "Alp", "Eric", "George", "Duru", "Selin", "Ece", "Nermin",
    }
    urls = []
    for body in [
        {"voice": "Duru", "text": "Kömür 12 kez pencereye baktı."},
        {"voice": "Alp", "draft": {"scenes": [{"text": "Yazı", "say": "Kömür 12 kez pencereye baktı."}]}},
    ]:
        with _post(base + "/api/local-voice", body) as response:
            result = json.load(response)
        assert result["ok"]
        urls.append(result["url"])
        req = urllib.request.Request(base + result["url"], headers={"Range": "bytes=0-3"})
        with urllib.request.urlopen(req) as response:
            assert response.status == 206
            assert response.headers["Content-Type"] == "audio/wav"
            assert response.read() == b"RIFF"
    assert len(set(urls)) == 2


@pytest.mark.parametrize("body", [
    {"voice": "../Alp", "text": "metin"},
    {"voice": [], "text": "metin"},
    {"voice": "Alp", "text": "  "},
    {"voice": "Alp", "text": "x" * 5001},
    {"voice": "Alp", "text": "metin", "draft": {"scenes": []}},
    {"voice": "Alp", "draft": {"scenes": [{"text": {}, "say": 12}]}},
])
def test_local_voice_rejects_invalid_input(served, local_voice_worker, body):
    base, _, _ = served
    with pytest.raises(urllib.error.HTTPError) as error:
        _post(base + "/api/local-voice", body)
    assert error.value.code == 400


def test_local_voice_reports_unavailable(served, monkeypatch):
    from app import local_voice

    monkeypatch.setattr(local_voice, "engine_script", lambda: None)
    base, _, _ = served
    with pytest.raises(urllib.error.HTTPError) as error:
        _post(base + "/api/local-voice", {"voice": "Alp", "text": "metin"})
    assert error.value.code == 503


@pytest.mark.parametrize("worker", ["raise SystemExit(5)", "from pathlib import Path; import sys; Path(sys.argv[3]).write_bytes(b'invalid')"])
def test_local_voice_failed_worker_does_not_publish_file(served, local_voice_worker, worker):
    base, pipe, _ = served
    local_voice_worker.write_text(worker, encoding="utf-8")
    with pytest.raises(urllib.error.HTTPError) as error:
        _post(base + "/api/local-voice", {"voice": "Alp", "text": "metin"})
    assert error.value.code == 502
    assert not list((pipe.root / ".studio" / "local-voice").iterdir())


def test_local_voice_files_reject_traversal(served):
    base, _, _ = served
    for target in ("/local-voice/..%2F.env", "/local-voice/..%5C.env"):
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(base + target)
        assert error.value.code == 404

def test_local_voice_serializes_worker_calls(served, local_voice_worker, monkeypatch):
    from app import local_voice

    started, release = threading.Event(), threading.Event()
    run = local_voice.subprocess.run

    def slow_worker(*args, **kwargs):
        started.set()
        assert release.wait(5)
        return run(*args, **kwargs)

    monkeypatch.setattr(local_voice.subprocess, "run", slow_worker)
    base, _, _ = served

    def synthesize():
        with _post(base + "/api/local-voice", {"voice": "Alp", "text": "Kömür bekliyordu."}) as response:
            return json.load(response)

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor() as pool:
        active = pool.submit(synthesize)
        try:
            assert started.wait(5)
            with pytest.raises(urllib.error.HTTPError) as error:
                synthesize()
            assert error.value.code == 409
        finally:
            release.set()
        assert active.result()["ok"]
