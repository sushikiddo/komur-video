import http.client
import socket
import threading
from contextlib import closing, contextmanager

import pytest

import output_layout
import production
from app import procs, server, share
from app.pipeline import Pipeline


@pytest.fixture
def idle_server(tmp_path, monkeypatch):
    monkeypatch.delenv("KOMUR_IDLE_MINUTES", raising=False)
    monkeypatch.delenv("KOMUR_OUT", raising=False)
    monkeypatch.setattr(procs, "DRAFT", tmp_path / "app" / "draft")
    monkeypatch.setattr(procs, "gemini_busy", lambda: False)
    clock = [0]
    monkeypatch.setattr(server, "monotonic", lambda: clock[0], raising=False)
    monkeypatch.setattr(server.QuietServer, "server_bind", lambda self: None)
    monkeypatch.setattr(server.QuietServer, "server_activate", lambda self: None)

    @contextmanager
    def serve():
        pipeline = Pipeline(tmp_path)
        with server.make_server(pipeline, port=0) as srv:
            thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.005}, daemon=True)
            thread.start()
            try:
                yield pipeline, srv, thread, clock
            finally:
                srv.shutdown()
                thread.join(timeout=2)

    return serve


def status_request(srv):
    # Run the real HTTP handler over a socket pair without opening a listening port.
    client_socket, request_socket = socket.socketpair()
    client_socket.settimeout(2)
    client = http.client.HTTPConnection("127.0.0.1", 0)
    client.sock = client_socket
    srv.process_request(request_socket, ("127.0.0.1", 1))
    client.request("GET", "/api/status", headers={"Host": "127.0.0.1:0"})
    return client


def assert_serving(thread):
    thread.join(timeout=0.1)
    assert thread.is_alive()


def assert_stopped(thread):
    thread.join(timeout=2)
    assert not thread.is_alive()


def test_default_idle_shutdown_after_fifteen_minutes(idle_server, capsys, monkeypatch):
    def unexpected_status():
        raise AssertionError("Boşta kontrolü /api/status verisini hesaplamamalı")

    with idle_server() as (pipe, _, thread, clock):
        monkeypatch.setattr(pipe, "status", unexpected_status)
        clock[0] = 899
        assert_serving(thread)
        clock[0] = 900
        assert_stopped(thread)
        assert capsys.readouterr().out.splitlines() == ["Kömür Video boşta kaldığı için kapanıyor."]


def test_status_request_resets_idle_deadline(idle_server, monkeypatch):
    monkeypatch.setenv("KOMUR_IDLE_MINUTES", "2")
    with idle_server() as (pipe, srv, thread, clock):
        monkeypatch.setattr(pipe, "status", lambda: {"state": "idle"})
        clock[0] = 100
        with closing(status_request(srv)) as client:
            response = client.getresponse()
            assert response.status == 200
            response.read()
        clock[0] = 120
        assert_serving(thread)
        clock[0] = 220
        assert_stopped(thread)


def test_active_request_can_finish_after_deadline(idle_server, monkeypatch):
    started = threading.Event()
    release = threading.Event()
    finished = threading.Event()

    def slow_status():
        started.set()
        assert release.wait(timeout=2)
        return {"state": "idle"}

    with idle_server() as (pipe, srv, thread, clock):
        monkeypatch.setattr(pipe, "status", slow_status)
        process_request = srv.process_request_thread

        def track_completion(*args):
            try:
                process_request(*args)
            finally:
                finished.set()

        monkeypatch.setattr(srv, "process_request_thread", track_completion)
        client = status_request(srv)
        try:
            assert started.wait(timeout=2)
            clock[0] = 900
            assert_serving(thread)
            release.set()
            assert client.getresponse().read()
        finally:
            release.set()
            client.close()
        assert finished.wait(timeout=2)
        clock[0] += 60
        assert_stopped(thread)


@pytest.mark.parametrize(("state_path", "state"), [
    ("preview", "running"),
    ("ideas", "running"),
    ("assistant", "running"),
    ("auto", "writing"),
    ("auto", "preview"),
    ("auto", "rendering"),
])
def test_active_state_delays_shutdown(idle_server, monkeypatch, state_path, state):
    with idle_server() as (pipe, _, thread, clock):
        states = {
            "preview": pipe._status["preview"],
            "ideas": pipe.helpers.job,
            "assistant": pipe.helpers.assistant,
            "auto": pipe.auto._state,
        }
        with monkeypatch.context() as patch:
            patch.setitem(states[state_path], "state", state)
            clock[0] = 900
            assert_serving(thread)
        clock[0] += 60
        assert_stopped(thread)


def test_pipeline_worker_delays_shutdown(idle_server):
    with idle_server() as (pipe, _, thread, clock):
        with pipe.lock:
            clock[0] = 900
            assert_serving(thread)
        clock[0] += 60
        assert_stopped(thread)


def test_production_lock_delays_shutdown(idle_server):
    with idle_server() as (pipe, _, thread, clock):
        lock = production._lock(pipe.root)
        try:
            clock[0] = 900
            assert_serving(thread)
        finally:
            production._unlock(lock)
        clock[0] += 60
        assert_stopped(thread)


def test_gemini_worker_delays_shutdown(idle_server, monkeypatch):
    with idle_server() as (_, _, thread, clock):
        with monkeypatch.context() as patch:
            patch.setattr(procs, "gemini_busy", lambda: True)
            clock[0] = 900
            assert_serving(thread)
        clock[0] += 60
        assert_stopped(thread)


def test_unknown_work_status_delays_shutdown(idle_server, monkeypatch):
    def unreadable_lock(root):
        raise OSError("Kilit okunamadı")

    with idle_server() as (_, _, thread, clock):
        with monkeypatch.context() as patch:
            patch.setattr(production, "busy", unreadable_lock)
            clock[0] = 900
            assert_serving(thread)
        clock[0] += 60
        assert_stopped(thread)


def test_share_session_delays_shutdown_until_it_expires(idle_server, monkeypatch):
    monkeypatch.setattr(share, "_open_in_chrome", lambda url: None)
    with idle_server() as (pipe, srv, thread, clock):
        out = pipe.out_dir()
        out.mkdir()
        sources = output_layout.sources(out)
        sources.mkdir(parents=True)
        (out / "25-test.mp4").touch()
        (out / "25-test-kapak.png").touch()
        (sources / "25-test-aciklama.txt").write_text("TIKTOK\n\nAçıklama", encoding="utf-8")
        monkeypatch.setattr(srv.sharer, "_clock", lambda: 0)
        assert srv.sharer.start("tiktok", "25-test")["ok"]
        clock[0] = 900
        assert_serving(thread)
        monkeypatch.setattr(srv.sharer, "_clock", lambda: share.EXTENSION_TIMEOUT)
        clock[0] += 60
        assert_stopped(thread)


def test_saved_voice_approval_can_wait_through_shutdown(idle_server):
    with idle_server() as (pipe, _, thread, clock):
        pipe.auto._set_state("awaiting_voice", "awaiting_voice")
        clock[0] = 900
        assert_stopped(thread)
        assert Pipeline(pipe.root).auto.snapshot()["state"] == "awaiting_voice"


def test_zero_disables_idle_shutdown(idle_server, monkeypatch):
    monkeypatch.setenv("KOMUR_IDLE_MINUTES", "0")
    with idle_server() as (_, _, thread, clock):
        clock[0] = 24 * 60 * 60
        assert_serving(thread)
