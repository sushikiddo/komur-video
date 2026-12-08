"""app/share.py ve paylaşım sunucu uçları birim testleri."""
from __future__ import annotations

import http.client
import json
import re
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

import output_layout
from app import share
from app.server import make_server


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class FakePipeline:
    def __init__(self, root: Path, out: Path) -> None:
        self.root = root
        self._out = out

    def out_dir(self) -> Path:
        return self._out

    def status(self) -> dict:
        return {"state": "idle", "video": None}

    def start_write(self, idea: str) -> bool:
        return True


def _prepare_assets(
    tmp_path: Path,
    slug: str = "25-deneme",
    *,
    video: bool = True,
    cover: bool = True,
    desc_text: str | None = None,
    video_bytes: bytes = b"mp4-video-data",
    cover_bytes: bytes = b"png-cover-data",
) -> tuple[Path, Path]:
    root = tmp_path / "repo"
    root.mkdir(parents=True, exist_ok=True)
    out_dir = tmp_path / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    if video:
        (out_dir / f"{slug}.mp4").write_bytes(video_bytes)
    if cover:
        (out_dir / f"{slug}-kapak.png").write_bytes(cover_bytes)
    if desc_text is not None:
        src_dir = output_layout.sources(out_dir)
        src_dir.mkdir(parents=True, exist_ok=True)
        (src_dir / f"{slug}-aciklama.txt").write_text(desc_text, encoding="utf-8")
    return root, out_dir


FULL_DESC = """

YOUTUBE SHORTS

YouTube başlık
YouTube satır 2

TIKTOK

TikTok açıklama #komur

INSTAGRAM REELS

Instagram açıklama #reels

"""

EXTENSION_ORIGIN = "chrome-extension://aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"


def _extract_token(url: str) -> str:
    assert "#komur=" in url
    return url.split("#komur=", 1)[1]


def test_parse_description_three_sections():
    parsed = share.parse_description(FULL_DESC)
    assert set(parsed.keys()) == {"youtube", "tiktok", "instagram"}
    assert parsed["youtube"] == "YouTube başlık\nYouTube satır 2"
    assert parsed["tiktok"] == "TikTok açıklama #komur"
    assert parsed["instagram"] == "Instagram açıklama #reels"


def test_parse_description_missing_section():
    text = "YOUTUBE SHORTS\nYalnız YT\n\nTIKTOK\nYalnız TT\n"
    parsed = share.parse_description(text)
    assert parsed == {"youtube": "Yalnız YT", "tiktok": "Yalnız TT"}
    assert "instagram" not in parsed


def test_parse_description_trims_outer_whitespace():
    text = "ön söz yok sayılır\n\n  TIKTOK  \n\n   ilk satır\nikinci satır   \n\n\n"
    parsed = share.parse_description(text)
    assert parsed == {"tiktok": "ilk satır\nikinci satır"}


def test_start_rejects_invalid_platform_and_slug(tmp_path):
    root, out_dir = _prepare_assets(tmp_path, desc_text=FULL_DESC)
    sharer = share.Sharer(root, lambda: out_dir)

    res = sharer.start("facebook", "25-deneme")
    assert res["ok"] is False

    for bad_slug in ("../x", "a/b", "a\\b", ""):
        res = sharer.start("tiktok", bad_slug)
        assert res["ok"] is False


def test_start_reports_missing_files_and_sections(tmp_path):
    slug = "25-eksik"

    root, out_dir = _prepare_assets(tmp_path / "v", slug, video=False, cover=True, desc_text=FULL_DESC)
    res = share.Sharer(root, lambda: out_dir).start("tiktok", slug)
    assert res["ok"] is False
    assert f"{slug}.mp4" in res["message"]

    root, out_dir = _prepare_assets(tmp_path / "c", slug, video=True, cover=False, desc_text=FULL_DESC)
    res = share.Sharer(root, lambda: out_dir).start("tiktok", slug)
    assert res["ok"] is False
    assert f"{slug}-kapak.png" in res["message"]

    root, out_dir = _prepare_assets(tmp_path / "d", slug, video=True, cover=True, desc_text=None)
    res = share.Sharer(root, lambda: out_dir).start("tiktok", slug)
    assert res["ok"] is False
    assert f"{slug}-aciklama.txt" in res["message"]

    root, out_dir = _prepare_assets(
        tmp_path / "s", slug, video=True, cover=True, desc_text="YOUTUBE SHORTS\nYalnız YT\n"
    )
    res = share.Sharer(root, lambda: out_dir).start("tiktok", slug)
    assert res["ok"] is False
    assert "TikTok" in res["message"]


def test_start_rejects_over_char_limit(tmp_path):
    slug = "25-uzun"
    long_desc = f"TIKTOK\n{'a' * 4001}\n\nINSTAGRAM REELS\n{'b' * 2201}\n"
    root, out_dir = _prepare_assets(tmp_path, slug, desc_text=long_desc)
    sharer = share.Sharer(root, lambda: out_dir)

    res_tt = sharer.start("tiktok", slug)
    assert res_tt["ok"] is False
    assert "4000" in res_tt["message"]

    res_ig = sharer.start("instagram", slug)
    assert res_ig["ok"] is False
    assert "2200" in res_ig["message"]


def test_start_generates_token_and_opens_chrome_with_expected_urls(tmp_path, monkeypatch):
    root, out_dir = _prepare_assets(tmp_path, desc_text=FULL_DESC)
    clock = FakeClock()
    sharer = share.Sharer(root, lambda: out_dir, clock=clock)
    opened: list[str] = []
    monkeypatch.setattr(share, "_open_in_chrome", opened.append)

    res_tt = sharer.start("tiktok", "25-deneme")
    assert res_tt == {"ok": True}
    assert len(opened) == 1
    assert opened[0].startswith("https://www.tiktok.com/tiktokstudio/upload#komur=")
    tok_tt = _extract_token(opened[0])
    assert len(tok_tt) >= 20

    st_tt = sharer.status()["tiktok"]
    assert st_tt == {
        "state": "working",
        "message": "Chrome'da sekme açılıyor…",
        "slug": "25-deneme",
    }

    res_ig = sharer.start("instagram", "25-deneme")
    assert res_ig == {"ok": True}
    assert len(opened) == 2
    assert opened[1].startswith("https://www.instagram.com/#komur=")
    tok_ig = _extract_token(opened[1])
    assert tok_ig != tok_tt

    res_yt = sharer.start("youtube", "25-deneme")
    assert res_yt == {"ok": True}
    assert len(opened) == 3
    assert opened[2].startswith("https://studio.youtube.com/#komur=")
    tok_yt = _extract_token(opened[2])
    assert tok_yt not in (tok_tt, tok_ig)
    assert sharer.status()["youtube"] == {
        "state": "working",
        "message": "Chrome'da sekme açılıyor…",
        "slug": "25-deneme",
    }


def test_youtube_start_payload_split_limits_and_status(tmp_path, monkeypatch):
    desc = (
        "YOUTUBE SHORTS\n\n"
        "   Kömür Kısa Başlık   \n\n\n"
        "Açıklama ilk satır\n"
        "Açıklama ikinci satır #shorts\n"
    )
    root, out_dir = _prepare_assets(tmp_path / "ok", "29-yt", desc_text=desc)
    sharer = share.Sharer(root, lambda: out_dir, clock=FakeClock())
    opened: list[str] = []
    monkeypatch.setattr(share, "_open_in_chrome", opened.append)

    st_initial = sharer.status()
    assert set(st_initial.keys()) == {"tiktok", "instagram", "youtube"}
    assert st_initial["youtube"] == {"state": "idle", "message": "", "slug": ""}

    assert sharer.start("youtube", "29-yt") == {"ok": True}
    assert len(opened) == 1
    assert opened[0].startswith("https://studio.youtube.com/#komur=")
    tok = _extract_token(opened[0])

    data = sharer.payload(tok)
    assert data == {
        "ok": True,
        "platform": "youtube",
        "slug": "29-yt",
        "label": "YouTube",
        "title": "Kömür Kısa Başlık",
        "text": "Açıklama ilk satır\nAçıklama ikinci satır #shorts",
    }

    assert sharer.report(tok, "done", origin=EXTENSION_ORIGIN) == {"ok": True}
    assert sharer.status()["youtube"] == {
        "state": "ready",
        "message": share.READY_MESSAGES["youtube"],
        "slug": "29-yt",
    }


def test_youtube_rejects_long_title_angle_brackets_and_long_description(tmp_path):
    slug = "29-limit"

    root1, out1 = _prepare_assets(
        tmp_path / "t101", slug, desc_text=f"YOUTUBE SHORTS\n{'a' * 101}\nKısa açıklama\n"
    )
    res1 = share.Sharer(root1, lambda: out1).start("youtube", slug)
    assert res1["ok"] is False
    assert "100" in res1["message"]

    for bad_title in ("Başlık <yasak", "Başlık yasak>"):
        root_ab, out_ab = _prepare_assets(
            tmp_path / f"ab-{len(bad_title)}",
            slug,
            desc_text=f"YOUTUBE SHORTS\n{bad_title}\nAçıklama\n",
        )
        res_ab = share.Sharer(root_ab, lambda: out_ab).start("youtube", slug)
        assert res_ab["ok"] is False
        assert "<" in res_ab["message"] or ">" in res_ab["message"]

    root2, out2 = _prepare_assets(
        tmp_path / "d5001", slug, desc_text=f"YOUTUBE SHORTS\nNormal başlık\n{'x' * 5001}\n"
    )
    res2 = share.Sharer(root2, lambda: out2).start("youtube", slug)
    assert res2["ok"] is False
    assert "5000" in res2["message"]


def test_start_rejects_busy_same_platform_and_allows_after_terminal_or_timeout(tmp_path, monkeypatch):
    root, out_dir = _prepare_assets(tmp_path, desc_text=FULL_DESC)
    clock = FakeClock()
    sharer = share.Sharer(root, lambda: out_dir, clock=clock)
    opened: list[str] = []
    monkeypatch.setattr(share, "_open_in_chrome", opened.append)

    assert sharer.start("tiktok", "25-deneme") == {"ok": True}
    assert sharer.start("instagram", "25-deneme") == {"ok": True}
    tok_tt_old = _extract_token(opened[0])
    tok_ig = _extract_token(opened[1])
    assert sharer.payload(tok_ig)["ok"] is True

    # Aynı platform "working" iken yeni start "meşgul" döner ve eski anahtarı iptal etmez.
    assert sharer.start("tiktok", "25-deneme") == {"ok": False, "message": "meşgul"}
    assert len(opened) == 2
    assert sharer.payload(tok_tt_old)["ok"] is True

    # Eklenti göründükten sonra 2 dk'dan yeniyse yine "meşgul" döner.
    clock.advance(60.0)
    assert sharer.start("tiktok", "25-deneme") == {"ok": False, "message": "meşgul"}
    assert sharer.file_path(tok_tt_old, "video") is not None

    # Eski iş done/error olunca yeni start açılabilir; öteki platform etkilenmez.
    assert sharer.report(tok_tt_old, "error", "deneme hata", origin=EXTENSION_ORIGIN) == {"ok": True}
    assert sharer.start("tiktok", "25-deneme") == {"ok": True}
    tok_tt_new = _extract_token(opened[2])

    assert sharer.payload(tok_tt_old) == {"ok": False}
    assert sharer.payload(tok_tt_new)["ok"] is True
    assert sharer.payload(tok_ig)["ok"] is True

    # Zaman aşımı sonrası da yeni start açılabilir.
    clock.advance(share.STALE_AFTER_SEEN)
    assert sharer.start("tiktok", "25-deneme") == {"ok": True}
    assert sharer.payload(tok_tt_new) == {"ok": False}


def test_payload_and_file_path_valid_invalid_and_expired(tmp_path, monkeypatch):
    root, out_dir = _prepare_assets(tmp_path, desc_text=FULL_DESC)
    clock = FakeClock()
    sharer = share.Sharer(root, lambda: out_dir, clock=clock)
    opened: list[str] = []
    monkeypatch.setattr(share, "_open_in_chrome", opened.append)

    assert sharer.start("tiktok", "25-deneme") == {"ok": True}
    tok = _extract_token(opened[0])

    data = sharer.payload(tok)
    assert data["ok"] is True
    assert data["platform"] == "tiktok"
    assert data["label"] == "TikTok"
    assert data["text"] == "TikTok açıklama #komur"

    assert sharer.file_path(tok, "video") == (out_dir / "25-deneme.mp4").resolve()
    assert sharer.file_path(tok, "cover") == (out_dir / "25-deneme-kapak.png").resolve()
    assert sharer.file_path(tok, "other") is None
    assert sharer.payload("yanlis-anahtar") == {"ok": False}
    assert sharer.file_path("yanlis-anahtar", "video") is None

    # Arada etkinlik olsa bile toplam 15 dk (TOKEN_TTL) dolunca anahtar geçersizleşir.
    for _ in range(14):
        clock.advance(60)
        assert sharer.payload(tok)["ok"] is True
    clock.advance(61)
    assert sharer.payload(tok) == {"ok": False}
    assert sharer.file_path(tok, "video") is None


def test_file_path_never_returns_other_slug_files(tmp_path, monkeypatch):
    root, out_dir = _prepare_assets(tmp_path, "25-bir", desc_text=FULL_DESC, video_bytes=b"bir-v", cover_bytes=b"bir-c")
    (out_dir / "26-iki.mp4").write_bytes(b"iki-v")
    (out_dir / "26-iki-kapak.png").write_bytes(b"iki-c")
    src_dir = output_layout.sources(out_dir)
    (src_dir / "26-iki-aciklama.txt").write_text(FULL_DESC, encoding="utf-8")

    sharer = share.Sharer(root, lambda: out_dir, clock=FakeClock())
    opened: list[str] = []
    monkeypatch.setattr(share, "_open_in_chrome", opened.append)

    assert sharer.start("tiktok", "25-bir") == {"ok": True}
    assert sharer.start("instagram", "26-iki") == {"ok": True}
    tok_bir = _extract_token(opened[0])
    tok_iki = _extract_token(opened[1])

    assert sharer.file_path(tok_bir, "video").read_bytes() == b"bir-v"
    assert sharer.file_path(tok_bir, "cover").read_bytes() == b"bir-c"
    assert sharer.file_path(tok_iki, "video").read_bytes() == b"iki-v"
    assert sharer.file_path(tok_iki, "cover").read_bytes() == b"iki-c"


def test_report_transitions_sanitizes_and_deletes_token_on_terminal_states(tmp_path, monkeypatch):
    root, out_dir = _prepare_assets(tmp_path, desc_text=FULL_DESC)
    sharer = share.Sharer(root, lambda: out_dir, clock=FakeClock())
    opened: list[str] = []
    monkeypatch.setattr(share, "_open_in_chrome", opened.append)

    assert sharer.start("tiktok", "25-deneme") == {"ok": True}
    tok = _extract_token(opened[0])

    noisy = "Video\nyükleniyor\t" + ("x" * 400)
    assert sharer.report(tok, "working", noisy, origin=EXTENSION_ORIGIN) == {"ok": True}
    st = sharer.status()["tiktok"]
    assert st["state"] == "working"
    assert "\n" not in st["message"]
    assert "\t" not in st["message"]
    assert len(st["message"]) == 300

    bad_state = sharer.report(tok, "unknown", "yok", origin=EXTENSION_ORIGIN)
    assert bad_state == {"ok": False, "message": "Geçersiz durum."}

    assert sharer.report(tok, "done", origin=EXTENSION_ORIGIN) == {"ok": True}
    st_done = sharer.status()["tiktok"]
    assert st_done["state"] == "ready"
    assert st_done["message"] == share.READY_MESSAGES["tiktok"]
    assert st_done["slug"] == "25-deneme"

    # done sonrası anahtar silinmiştir.
    assert sharer.payload(tok) == {"ok": False}
    assert sharer.report(tok, "working", "tekrar", origin=EXTENSION_ORIGIN) == {"ok": False}

    # error sonrası da anahtar silinir.
    assert sharer.start("instagram", "25-deneme") == {"ok": True}
    tok_ig = _extract_token(opened[1])
    assert sharer.report(tok_ig, "error", "Kapak alanı bulunamadı.", origin=EXTENSION_ORIGIN) == {"ok": True}
    st_err = sharer.status()["instagram"]
    assert st_err == {"state": "error", "message": "Kapak alanı bulunamadı.", "slug": "25-deneme"}
    assert sharer.payload(tok_ig) == {"ok": False}


@pytest.mark.parametrize("origin", [None, "", "  ", "http://127.0.0.1:8765"])
def test_first_report_rejects_missing_or_non_extension_origin(tmp_path, monkeypatch, origin):
    root, out_dir = _prepare_assets(tmp_path, desc_text=FULL_DESC)
    sharer = share.Sharer(root, lambda: out_dir, clock=FakeClock())
    opened: list[str] = []
    monkeypatch.setattr(share, "_open_in_chrome", opened.append)

    assert sharer.start("tiktok", "25-deneme") == {"ok": True}
    tok = _extract_token(opened[0])
    original_state = sharer.status()

    assert sharer.report(tok, "done", origin=origin) == {"ok": False}
    assert sharer.status() == original_state
    assert sharer.report(tok, "done", origin=EXTENSION_ORIGIN) == {"ok": True}


def test_report_binds_token_to_first_origin(tmp_path, monkeypatch):
    root, out_dir = _prepare_assets(tmp_path, desc_text=FULL_DESC)
    sharer = share.Sharer(root, lambda: out_dir, clock=FakeClock())
    opened: list[str] = []
    monkeypatch.setattr(share, "_open_in_chrome", opened.append)

    assert sharer.start("tiktok", "25-deneme") == {"ok": True}
    tok = _extract_token(opened[0])

    origin_a = EXTENSION_ORIGIN
    origin_b = "chrome-extension://bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"

    assert sharer.report(tok, "working", "adım 1", origin=origin_a) == {"ok": True}
    assert sharer.report(tok, "working", "adım 2", origin=origin_a) == {"ok": True}

    # Farklı Origin veya boş Origin reddedilir; durum ve anahtar korunur.
    assert sharer.report(tok, "done", "", origin=origin_b) == {"ok": False}
    assert sharer.report(tok, "error", "sahte", origin=None) == {"ok": False}
    assert sharer.status()["tiktok"] == {
        "state": "working",
        "message": "adım 2",
        "slug": "25-deneme",
    }

    # İlk Origin ile devam edilebilir.
    assert sharer.report(tok, "done", "", origin=origin_a) == {"ok": True}
    assert sharer.status()["tiktok"]["state"] == "ready"


def test_extension_timeout_45s_and_stale_after_seen_2m(tmp_path, monkeypatch):
    root, out_dir = _prepare_assets(tmp_path, desc_text=FULL_DESC)
    clock = FakeClock()
    sharer = share.Sharer(root, lambda: out_dir, clock=clock)
    opened: list[str] = []
    monkeypatch.setattr(share, "_open_in_chrome", opened.append)

    # 1) Eklenti hiç bağlanmazsa 45 sn sonunda zaman aşımı + kurulum adımı.
    assert sharer.start("tiktok", "25-deneme") == {"ok": True}
    tok1 = _extract_token(opened[0])
    clock.advance(44.0)
    assert sharer.status()["tiktok"]["state"] == "working"
    clock.advance(1.5)
    st1 = sharer.status()["tiktok"]
    assert st1["state"] == "error"
    assert "chrome://extensions" in st1["message"]
    assert "tools/komur-chrome-extension" in st1["message"]
    assert sharer.payload(tok1) == {"ok": False}

    # 2) Eklenti bağlandıktan sonra 45 sn'de düşmez, 2 dk (STALE_AFTER_SEEN=120) sessiz kalınca düşer.
    assert sharer.start("instagram", "25-deneme") == {"ok": True}
    tok2 = _extract_token(opened[1])
    clock.advance(5.0)
    assert sharer.payload(tok2)["ok"] is True
    clock.advance(60.0)
    assert sharer.status()["instagram"]["state"] == "working"
    clock.advance(60.0)
    st2 = sharer.status()["instagram"]
    assert st2["state"] == "error"
    assert st2["message"] == "Eklentiden 2 dakikadır haber yok."
    assert sharer.payload(tok2) == {"ok": False}


def test_open_in_chrome_error_sets_error_and_removes_token(tmp_path, monkeypatch):
    root, out_dir = _prepare_assets(tmp_path, desc_text=FULL_DESC)
    sharer = share.Sharer(root, lambda: out_dir, clock=FakeClock())

    def fail_open(url: str) -> None:
        raise RuntimeError("Google Chrome bulunamadı.")

    monkeypatch.setattr(share, "_open_in_chrome", fail_open)
    res = sharer.start("tiktok", "25-deneme")
    assert res["ok"] is False
    assert "Chrome" in res["message"]
    st = sharer.status()["tiktok"]
    assert st["state"] == "error"
    assert "Chrome" in st["message"]
    assert sharer._tokens == {}


def test_open_in_chrome_platform_commands(tmp_path, monkeypatch):
    url = "https://www.tiktok.com/tiktokstudio/upload#komur=testtoken123456789012"

    # macOS
    run_calls: list[tuple] = []
    monkeypatch.setattr(share.sys, "platform", "darwin")
    monkeypatch.setattr(share.subprocess, "run", lambda *a, **kw: run_calls.append((a, kw)))
    share._open_in_chrome(url)
    assert run_calls == [((["open", "-a", "Google Chrome", url],), {"check": True, "timeout": 15})]

    # Windows
    popen_calls: list[tuple] = []
    fake_chrome = tmp_path / "chrome.exe"
    fake_chrome.write_bytes(b"")
    monkeypatch.setattr(share.sys, "platform", "win32")
    monkeypatch.setattr(share, "_find_chrome", lambda: fake_chrome)
    monkeypatch.setattr(share.subprocess, "Popen", lambda *a, **kw: popen_calls.append((a, kw)))
    share._open_in_chrome(url)
    assert len(popen_calls) == 1
    assert popen_calls[0][0] == ([str(fake_chrome), url],)
    assert "creationflags" in popen_calls[0][1]


def test_youtube_text_found_and_missing(tmp_path):
    root, out_dir = _prepare_assets(tmp_path / "ok", "25-yt", desc_text=FULL_DESC)
    res = share.Sharer(root, lambda: out_dir).youtube_text("25-yt")
    assert res == {"ok": True, "text": "YouTube başlık\nYouTube satır 2"}

    root2, out_dir2 = _prepare_assets(tmp_path / "no", "25-no", desc_text="TIKTOK\nYalnız TikTok\n")
    res2 = share.Sharer(root2, lambda: out_dir2).youtube_text("25-no")
    assert res2["ok"] is False
    assert "YouTube" in res2["message"]

    root3, out_dir3 = _prepare_assets(tmp_path / "missing", "25-yok", desc_text=None)
    res3 = share.Sharer(root3, lambda: out_dir3).youtube_text("25-yok")
    assert res3["ok"] is False


@pytest.fixture
def share_server(tmp_path: Path, monkeypatch):
    root, out_dir = _prepare_assets(
        tmp_path,
        "28-test",
        desc_text=FULL_DESC,
        video_bytes=b"FAKE-MP4-BYTES",
        cover_bytes=b"FAKE-PNG-BYTES",
    )
    opened: list[str] = []
    monkeypatch.setattr(share, "_open_in_chrome", opened.append)

    pipe = FakePipeline(root, out_dir)
    srv = make_server(pipe, port=0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    yield base, opened, srv
    srv.shutdown()
    srv.server_close()


def _post_json(url: str, body: dict, headers: dict[str, str] | None = None):
    hdrs = {"Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers=hdrs,
    )
    return urllib.request.urlopen(req)


def test_server_share_payload_file_and_report_endpoints(share_server):
    base, opened, _ = share_server

    with _post_json(base + "/api/share/start", {"platform": "tiktok", "slug": "28-test"}) as r:
        assert r.status == 200
        assert json.loads(r.read()) == {"ok": True}
    assert len(opened) == 1
    tok = _extract_token(opened[0])

    # Aynı platform meşgulken ikinci start 409 döner
    with pytest.raises(urllib.error.HTTPError) as e_busy:
        _post_json(base + "/api/share/start", {"platform": "tiktok", "slug": "28-test"})
    assert e_busy.value.code == 409
    assert json.loads(e_busy.value.read()) == {"ok": False, "message": "meşgul"}

    # Payload GET
    with urllib.request.urlopen(f"{base}/api/share/payload?token={tok}") as r:
        assert r.status == 200
        body = json.loads(r.read())
        assert body["ok"] is True
        assert body["platform"] == "tiktok"
        assert body["text"] == "TikTok açıklama #komur"

    # File GET Range probe (bytes=0-0) ve tam indirme (video ve cover)
    req_range = urllib.request.Request(
        f"{base}/api/share/file?token={tok}&kind=video",
        headers={"Range": "bytes=0-0"},
    )
    with urllib.request.urlopen(req_range) as r:
        assert r.status == 206
        assert r.headers.get("Content-Range") == f"bytes 0-0/{len(b'FAKE-MP4-BYTES')}"
        assert r.read() == b"F"

    with urllib.request.urlopen(f"{base}/api/share/file?token={tok}&kind=video") as r:
        assert r.status == 200
        assert r.headers.get("Content-Type") == "video/mp4"
        assert r.headers.get("Cache-Control") == "no-store"
        assert r.read() == b"FAKE-MP4-BYTES"

    with urllib.request.urlopen(f"{base}/api/share/file?token={tok}&kind=cover") as r:
        assert r.status == 200
        assert r.headers.get("Content-Type") == "image/png"
        assert r.headers.get("Cache-Control") == "no-store"
        assert r.read() == b"FAKE-PNG-BYTES"

    # Geçersiz token 404 JSON
    with pytest.raises(urllib.error.HTTPError) as e_payload:
        urllib.request.urlopen(f"{base}/api/share/payload?token=gecersiz")
    assert e_payload.value.code == 404
    assert json.loads(e_payload.value.read())["ok"] is False

    with pytest.raises(urllib.error.HTTPError) as e_file:
        urllib.request.urlopen(f"{base}/api/share/file?token=gecersiz&kind=video")
    assert e_file.value.code == 404
    assert json.loads(e_file.value.read())["ok"] is False

    # Origin'siz ilk rapor belirteci tüketmez.
    with pytest.raises(urllib.error.HTTPError) as e_no_origin:
        _post_json(base + "/api/share/report", {"token": tok, "state": "done"})
    assert e_no_origin.value.code == 404
    assert json.loads(e_no_origin.value.read()) == {"ok": False}

    # POST /api/share/report ilk chrome-extension:// Origin'e bağlanır, farklı Origin reddedilir
    ext_origin = "chrome-extension://abcdefghijklmnopabcdefghijklmnop"
    other_ext_origin = "chrome-extension://zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz"
    with _post_json(
        base + "/api/share/report",
        {"token": tok, "state": "working", "message": "Hazırlanıyor…"},
        headers={"Origin": ext_origin},
    ) as r:
        assert r.status == 200
        assert json.loads(r.read()) == {"ok": True}

    with pytest.raises(urllib.error.HTTPError) as e_other_origin:
        _post_json(
            base + "/api/share/report",
            {"token": tok, "state": "done", "message": ""},
            headers={"Origin": other_ext_origin},
        )
    assert e_other_origin.value.code == 404
    assert json.loads(e_other_origin.value.read()) == {"ok": False}

    with _post_json(
        base + "/api/share/report",
        {"token": tok, "state": "done", "message": ""},
        headers={"Origin": ext_origin},
    ) as r:
        assert r.status == 200
        assert json.loads(r.read()) == {"ok": True}

    with urllib.request.urlopen(base + "/api/share/status") as r:
        st = json.loads(r.read())
        assert st["tiktok"]["state"] == "ready"
        assert st["tiktok"]["message"] == share.READY_MESSAGES["tiktok"]

    # done sonrası token artık 404
    with pytest.raises(urllib.error.HTTPError) as e_after:
        urllib.request.urlopen(f"{base}/api/share/payload?token={tok}")
    assert e_after.value.code == 404


def test_server_origin_and_local_host_restrictions(share_server):
    base, _, srv = share_server
    ext_origin = "chrome-extension://abcdefghijklmnopabcdefghijklmnop"

    # Başka uçlarda chrome-extension:// Origin reddedilir
    with pytest.raises(urllib.error.HTTPError) as e_start:
        _post_json(
            base + "/api/share/start",
            {"platform": "tiktok", "slug": "28-test"},
            headers={"Origin": ext_origin},
        )
    assert e_start.value.code == 403

    with pytest.raises(urllib.error.HTTPError) as e_write:
        _post_json(base + "/api/write", {"idea": "test"}, headers={"Origin": ext_origin})
    assert e_write.value.code == 403

    # /api/share/report'ta rastgele web Origin reddedilir
    with pytest.raises(urllib.error.HTTPError) as e_evil:
        _post_json(
            base + "/api/share/report",
            {"token": "abc", "state": "working", "message": "x"},
            headers={"Origin": "https://evil.example"},
        )
    assert e_evil.value.code == 403

    # /api/share/report'ta JSON olmayan Content-Type 415 reddedilir
    req_plain = urllib.request.Request(
        base + "/api/share/report",
        data=b"not-json",
        method="POST",
        headers={"Content-Type": "text/plain", "Origin": ext_origin},
    )
    with pytest.raises(urllib.error.HTTPError) as e_ct:
        urllib.request.urlopen(req_plain)
    assert e_ct.value.code == 415

    # Yeni GET uçları da _local_host şartına tabi
    conn = http.client.HTTPConnection("127.0.0.1", srv.server_address[1])
    try:
        conn.request("GET", "/api/share/payload?token=abc", headers={"Host": "evil.example"})
        resp = conn.getresponse()
        assert resp.status == 403
    finally:
        conn.close()


def test_extension_manifest_and_safety_sync():
    repo_root = Path(__file__).resolve().parent.parent
    ext_dir = repo_root / "tools" / "komur-chrome-extension"
    manifest = json.loads((ext_dir / "manifest.json").read_text(encoding="utf-8"))

    assert manifest["manifest_version"] == 3
    assert set(manifest["host_permissions"]) == {
        "https://www.tiktok.com/*",
        "https://www.instagram.com/*",
        "https://studio.youtube.com/*",
        "http://127.0.0.1:8765/*",
    }
    assert len(manifest["host_permissions"]) == 4
    assert not manifest.get("permissions")

    gate_src = (ext_dir / "gate.js").read_text(encoding="utf-8")
    m = re.search(r"FORBIDDEN_WORDS\s*=\s*Object\.freeze\(\[(.*?)\]\)", gate_src, re.S)
    assert m is not None
    js_words = set(re.findall(r'"([^"]+)"', m.group(1)))
    assert js_words == set(share.FORBIDDEN_WORDS)

    share_src = Path(share.__file__).read_text(encoding="utf-8")
    assert "playwright" not in share_src.lower()
    assert "connect_over_cdp" not in share_src
    assert "9333" not in share_src
