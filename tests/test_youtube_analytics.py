"""Real measurements, atomic imports and OAuth boundaries (no live account)."""
import base64
import hashlib
import importlib
import json
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engagement

VIDEO = "abcdefghijk"
OTHER = "lmnopqrstuv"
MAPPING = {VIDEO: "01-konu", OTHER: "02-konu"}
START, END = "2026-10-01", "2026-10-31"
REDIRECT = "http://127.0.0.1:8765/oauth/youtube/callback"


@pytest.fixture
def yt():
    return importlib.import_module("youtube_analytics")


def rows(root):
    return engagement.read_records(root / ".engagement" / "metrics.json")


def setup_auth(yt, root, monkeypatch):
    monkeypatch.setattr(yt.webbrowser, "open", lambda url: True)
    yt.configure(root, {"installed": {"client_id": "test.apps.googleusercontent.com", "client_secret": "testdummy"}})
    auth = yt.begin_auth(root, REDIRECT)
    return parse_qs(urlsplit(auth["auth_url"]).query)


def test_csv_period_upsert_and_training_compatibility(yt, tmp_path):
    text = f"Content,Views,Average view duration,Watch time (hours)\n{VIDEO},100,0:30,1.2\n"
    assert yt.import_csv(tmp_path, text, MAPPING, START, END)["imported"] == 1
    first = rows(tmp_path)[0]
    result = yt.import_csv(tmp_path, text.replace(",100,", ",200,"), MAPPING, START, END)
    assert result["updated"] == 1 and len(rows(tmp_path)) == 1
    assert rows(tmp_path)[0]["id"] == first["id"]
    assert rows(tmp_path)[0]["views"] == 200
    assert rows(tmp_path)[0]["avg_watch_seconds"] == 30
    assert rows(tmp_path)[0]["watch_minutes"] == 72
    assert "2026-10-01" in engagement.training_summary(rows(tmp_path))
    assert "completions" not in rows(tmp_path)[0]


def test_identical_reimport_is_noop_even_after_clock_advances_and_changed_metrics_update(yt, tmp_path, monkeypatch):
    from datetime import datetime, timezone

    class Clock(datetime):
        current = datetime(2026, 11, 1, 9, 0, tzinfo=timezone.utc)

        @classmethod
        def now(cls, tz=None):
            return cls.current

    monkeypatch.setattr(engagement, "datetime", Clock)
    text = f"Content,Views,Average view duration\n{VIDEO},100,0:30\n"
    yt.import_csv(tmp_path, text, MAPPING, START, END)
    original = rows(tmp_path)[0]
    path = tmp_path / ".engagement" / "metrics.json"
    original_bytes = path.read_bytes()
    Clock.current = datetime(2026, 11, 2, 10, 0, tzinfo=timezone.utc)
    repeated = yt.import_csv(tmp_path, text, MAPPING, START, END)
    assert repeated["imported"] == 0 and repeated["updated"] == 0
    assert rows(tmp_path) == [original] and path.read_bytes() == original_bytes
    changed = yt.import_csv(tmp_path, text.replace(",100,", ",200,"), MAPPING, START, END)
    saved = rows(tmp_path)
    assert changed["updated"] == 1 and len(saved) == 1
    assert saved[0]["id"] == original["id"] and saved[0]["views"] == 200
    assert saved[0]["recorded_at"] == "2026-11-02T10:00:00+00:00"
    assert saved[0]["recorded_at"] != original["recorded_at"]


def test_turkish_csv_semicolon_decimal_and_missing_metric(yt, tmp_path):
    yt.import_csv(tmp_path, f'İçerik;Görüntüleme;Ortalama görüntüleme süresi;İzlenme süresi (saat)\n{VIDEO};125;00:12;0,5\n{OTHER};0;;\n', MAPPING, START, END)
    a, b = rows(tmp_path)
    assert a["watch_minutes"] == 30 and a["avg_watch_seconds"] == 12
    assert b["views"] == 0 and "avg_watch_seconds" not in b


@pytest.mark.parametrize("text", [
    f"Content,Views\n{VIDEO},10\n{OTHER},bad\n",
    f"Content,Views\n{VIDEO},10\n{VIDEO},20\n",
    f"Content,Views\n{VIDEO},10\nzzzzzzzzzzz,20\n",
    f"Content,Views\n{VIDEO},-1\n",
    f"Content,Views,Average view duration\n{VIDEO},10,NaN\n",
    f"Content,Views\n{VIDEO},10,extra\n",
])
def test_bad_bulk_preserves_existing_bytes(yt, tmp_path, text):
    yt.import_csv(tmp_path, f"Content,Views\n{VIDEO},5\n", MAPPING, START, END)
    path = tmp_path / ".engagement" / "metrics.json"
    before = path.read_bytes()
    with pytest.raises(ValueError):
        yt.import_csv(tmp_path, text, MAPPING, START, END)
    assert path.read_bytes() == before


def test_overlap_rejected_but_disjoint_period_kept(yt, tmp_path):
    text = f"Content,Views\n{VIDEO},5\n"
    yt.import_csv(tmp_path, text, MAPPING, START, END)
    with pytest.raises(ValueError, match="dönem"):
        yt.import_csv(tmp_path, text, MAPPING, "2026-10-15", "2026-11-15")
    yt.import_csv(tmp_path, text, MAPPING, "2026-11-01", "2026-11-02")
    assert len(rows(tmp_path)) == 2 and len(engagement.summarize(rows(tmp_path))) == 2


@pytest.mark.parametrize("mapping,start,end", [({VIDEO: "../escape"}, START, END), ({"../escape": "slug"}, START, END), (MAPPING, END, START), (MAPPING, "2026-02-30", END)])
def test_mapping_and_period_validate_before_any_write(yt, tmp_path, mapping, start, end):
    with pytest.raises(ValueError):
        yt.import_csv(tmp_path, f"Content,Views\n{VIDEO},1", mapping, start, end)
    assert not list(tmp_path.iterdir())


def test_locked_import_cannot_clobber_other_writer(yt, tmp_path):
    directory = tmp_path / ".engagement"
    directory.mkdir()
    lock = directory / "metrics.json.lock"
    lock.write_text("writer")
    with pytest.raises(ValueError, match="kilit"):
        yt.import_csv(tmp_path, f"Content,Views\n{VIDEO},1", MAPPING, START, END)
    assert lock.exists() and not (directory / "metrics.json").exists()


def test_disconnected_status_does_not_launch_browser_or_leak_secrets(yt, tmp_path, monkeypatch):
    monkeypatch.setattr(yt.webbrowser, "open", lambda *a: pytest.fail("implicit browser"))
    assert yt.status(tmp_path)["state"] == "not_configured"
    yt.configure(tmp_path, {"client_id": "test.apps.googleusercontent.com", "client_secret": "testdummy"})
    public = yt.status(tmp_path)
    assert public["configured"] and not public["connected"]
    assert "testdummy" not in json.dumps(public) and "client_id" not in public


def test_oauth_pkce_state_single_use_and_redacted_status(yt, tmp_path, monkeypatch):
    params = setup_auth(yt, tmp_path, monkeypatch)
    pending = json.loads((tmp_path / ".studio/connections/credentials-youtube.json").read_text())["pending"]
    expected = base64.urlsafe_b64encode(hashlib.sha256(pending["verifier"].encode()).digest()).decode().rstrip("=")
    assert params["code_challenge"] == [expected] and params["code_challenge_method"] == ["S256"]
    assert set(params["scope"][0].split()) == set(yt.SCOPES)
    calls = []
    def request(url, data=None, token=None):
        calls.append(data)
        return {"access_token": "test-token", "refresh_token": "dummy-token", "expires_in": 3600, "scope": " ".join(yt.SCOPES), "token_type": "Bearer"}
    monkeypatch.setattr(yt, "_request_json", request)
    assert yt.complete_auth(tmp_path, {"state": params["state"], "code": ["private-code"]}, REDIRECT)["connected"]
    assert calls[0]["code_verifier"] == pending["verifier"]
    with pytest.raises(ValueError):
        yt.complete_auth(tmp_path, {"state": params["state"], "code": ["private-code"]}, REDIRECT)
    assert "private-" not in json.dumps(yt.status(tmp_path))


@pytest.mark.parametrize("query", [{"state": "wrong", "code": "secret"}, {"state": ["a", "b"], "code": "secret"}, {"state": None, "code": "secret"}])
def test_bad_callback_never_exchanges_code(yt, tmp_path, monkeypatch, query):
    setup_auth(yt, tmp_path, monkeypatch)
    monkeypatch.setattr(yt, "_request_json", lambda *a, **k: pytest.fail("exchange"))
    with pytest.raises(ValueError):
        yt.complete_auth(tmp_path, query, REDIRECT)


def test_expired_callback_and_nonloopback_redirect_rejected(yt, tmp_path, monkeypatch):
    params = setup_auth(yt, tmp_path, monkeypatch)
    monkeypatch.setattr(yt.time, "time", lambda: 10**12)
    with pytest.raises(ValueError):
        yt.complete_auth(tmp_path, {"state": params["state"], "code": "secret"}, REDIRECT)
    for url in ("http://evil.example/oauth/youtube/callback", REDIRECT + "?x=1", "http://127.0.0.1:8765/../callback"):
        with pytest.raises(ValueError):
            yt.begin_auth(tmp_path, url)


def test_sync_refresh_real_metrics_and_no_rows_not_zero(yt, tmp_path, monkeypatch):
    params = setup_auth(yt, tmp_path, monkeypatch)
    monkeypatch.setattr(yt, "_request_json", lambda *a, **k: {"access_token": "test-token", "refresh_token": "dummy-token", "expires_in": 1})
    yt.complete_auth(tmp_path, {"state": params["state"], "code": "secret"}, REDIRECT)
    calls = []
    def request(url, data=None, token=None):
        calls.append((url, data, token))
        if data:
            return {"access_token": "fake-token", "expires_in": 3600}
        return {"columnHeaders": [{"name": n} for n in ("video", "views", "averageViewDuration", "estimatedMinutesWatched")], "rows": [[VIDEO, 50, 12.5, 11]]}
    monkeypatch.setattr(yt, "_request_json", request)
    result = yt.sync(tmp_path, START, END, MAPPING)
    assert result["imported"] == 1 and calls[0][1]["grant_type"] == "refresh_token"
    query = parse_qs(urlsplit(calls[1][0]).query)
    assert query["ids"] == ["channel==MINE"] and query["dimensions"] == ["video"]
    assert rows(tmp_path)[0]["avg_watch_seconds"] == 12.5
    assert len(rows(tmp_path)) == 1 and rows(tmp_path)[0]["watch_minutes"] == 11


def test_private_store_symlink_escape_rejected(yt, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    root = tmp_path / "project"
    root.mkdir()
    try:
        (root / ".studio").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symlink privilege unavailable")
    with pytest.raises(ValueError):
        yt.configure(root, {"client_id": "test.apps.googleusercontent.com"})
    assert not list(outside.iterdir())


@pytest.mark.parametrize("bad", ["1,2", "1,23,456", "1_000", "1e3", "+3"])
def test_ambiguous_count_formats_are_rejected(yt, tmp_path, bad):
    with pytest.raises(ValueError):
        yt.import_csv(tmp_path, f'Content,Views\n{VIDEO},"{bad}"\n', MAPPING, START, END)
    assert not (tmp_path / ".engagement" / "metrics.json").exists()


def test_bulk_replace_failure_keeps_old_bytes(yt, tmp_path, monkeypatch):
    text = f"Content,Views\n{VIDEO},5\n"
    yt.import_csv(tmp_path, text, MAPPING, START, END)
    path = tmp_path / ".engagement" / "metrics.json"
    before = path.read_bytes()
    def denied(*args):
        raise OSError("disk failure")
    monkeypatch.setattr(engagement.os, "replace", denied)
    with pytest.raises(OSError):
        yt.import_csv(tmp_path, text.replace(",5", ",10"), MAPPING, START, END)
    assert path.read_bytes() == before and list(path.parent.iterdir()) == [path]


def test_refresh_expiry_never_contacts_google(yt, tmp_path, monkeypatch):
    params = setup_auth(yt, tmp_path, monkeypatch)
    now = yt.time.time()
    monkeypatch.setattr(yt, "_request_json", lambda *a, **k: {"access_token": "test-token", "refresh_token": "dummy-token", "expires_in": 1, "refresh_token_expires_in": 1})
    yt.complete_auth(tmp_path, {"state": params["state"], "code": "code-secret"}, REDIRECT)
    monkeypatch.setattr(yt.time, "time", lambda: now + 100)
    monkeypatch.setattr(yt, "_request_json", lambda *a, **k: pytest.fail("expired refresh contacted Google"))
    assert yt.status(tmp_path)["state"] == "expired"
    with pytest.raises(ValueError, match="süresi"):
        yt.sync(tmp_path, START, END, MAPPING)


def test_concurrent_callback_cannot_exchange_twice(yt, tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    params = setup_auth(yt, tmp_path, monkeypatch)
    entered, release = Event(), Event()
    calls = []
    def request(*args, **kwargs):
        calls.append(1)
        entered.set()
        assert release.wait(5)
        return {"access_token": "test-token", "expires_in": 3600}
    monkeypatch.setattr(yt, "_request_json", request)
    query = {"state": params["state"], "code": "private-code"}
    with ThreadPoolExecutor(max_workers=1) as executor:
        first = executor.submit(yt.complete_auth, tmp_path, query, REDIRECT)
        assert entered.wait(5)
        try:
            with pytest.raises(ValueError, match="kilit"):
                yt.complete_auth(tmp_path, query, REDIRECT)
        finally:
            release.set()
        assert first.result()["connected"]
    assert len(calls) == 1


def test_transport_timeout_redacts_provider_error(yt, monkeypatch):
    class BrokenOpener:
        def open(self, request, timeout):
            assert timeout == 20
            assert request.get_header("Authorization") == "Bearer test-token"
            raise OSError("test-token dummy-token testdummy")
    monkeypatch.setattr(yt, "build_opener", lambda *args: BrokenOpener())
    with pytest.raises(ValueError) as error:
        yt._request_json(yt.REPORT_ENDPOINT, token="test-token")
    assert "private-" not in str(error.value)


def test_sync_malformed_later_row_is_transactional(yt, tmp_path, monkeypatch):
    params = setup_auth(yt, tmp_path, monkeypatch)
    monkeypatch.setattr(yt, "_request_json", lambda *a, **k: {"access_token": "test-token", "expires_in": 3600})
    yt.complete_auth(tmp_path, {"state": params["state"], "code": "code-secret"}, REDIRECT)
    monkeypatch.setattr(yt, "_request_json", lambda *a, **k: {"columnHeaders": [{"name": n} for n in ("video", "views", "averageViewDuration", "estimatedMinutesWatched")], "rows": [[VIDEO, 50, 12, 11], [OTHER, True, 12, 11]]})
    with pytest.raises(ValueError):
        yt.sync(tmp_path, START, END, MAPPING)
    assert not (tmp_path / ".engagement" / "metrics.json").exists()


def test_empty_api_report_does_not_invent_zero_records(yt, tmp_path, monkeypatch):
    params = setup_auth(yt, tmp_path, monkeypatch)
    monkeypatch.setattr(yt, "_request_json", lambda *a, **k: {"access_token": "test-token", "expires_in": 3600})
    yt.complete_auth(tmp_path, {"state": params["state"], "code": "code-secret"}, REDIRECT)
    monkeypatch.setattr(yt, "_request_json", lambda *a, **k: {"columnHeaders": [{"name": n} for n in ("video", "views", "averageViewDuration", "estimatedMinutesWatched")]})
    assert yt.sync(tmp_path, START, END, MAPPING)["imported"] == 0
    assert rows(tmp_path) == []


def test_watch_time_only_import_remains_measured_training_context(yt, tmp_path):
    yt.import_csv(tmp_path, f"Content,Views,Watch time (hours)\n{VIDEO},60,0.5\n", MAPPING, START, END)
    group = engagement.summarize(rows(tmp_path))[0]
    assert group["watch_minutes"] == 30 and group["watch_minutes_records"] == 1
    text = engagement.training_summary(rows(tmp_path))
    assert "30.0 dk" in text and "ortalama izleme" not in text


def test_duplicate_import_identity_is_corrupt_storage(yt, tmp_path):
    yt.import_csv(tmp_path, f"Content,Views\n{VIDEO},5\n", MAPPING, START, END)
    path = tmp_path / ".engagement" / "metrics.json"
    first = rows(tmp_path)[0]
    path.write_text(json.dumps([first, {**first, "id": "f" * 32}]), encoding="utf-8")
    with pytest.raises(ValueError):
        engagement.read_records(path)
