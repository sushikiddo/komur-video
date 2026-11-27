from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from app.server import make_server


class FakePipeline:
    def __init__(self, out: Path, busy: bool = False) -> None:
        self._out = out
        self.busy = busy
        self.ideas: list[str] = []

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

    def save_draft(self, scenes: dict) -> dict:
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
