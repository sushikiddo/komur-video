"""app/share.py birim testleri (Playwright ve gerçek Chrome'a dokunmadan)."""
from __future__ import annotations

import ast
import threading
from contextlib import contextmanager
from pathlib import Path

import pytest

import output_layout
from app import share


class FakeLocator:
    def __init__(
        self,
        text: str = "",
        aria_label: str | None = None,
        title: str | None = None,
        ancestor_labels: list[str] | None = None,
        *,
        fail_all_reads: bool = False,
    ) -> None:
        self._text = text
        self._aria_label = aria_label
        self._title = title
        self._ancestor_labels = ancestor_labels or []
        self._fail_all_reads = fail_all_reads
        self.clicked = False

    def inner_text(self) -> str:
        if self._fail_all_reads:
            raise RuntimeError("okunamadı")
        return self._text

    def get_attribute(self, name: str) -> str | None:
        if self._fail_all_reads:
            raise RuntimeError("okunamadı")
        if name == "aria-label":
            return self._aria_label
        if name == "title":
            return self._title
        return None

    def evaluate(self, script: str) -> list[str]:
        if self._fail_all_reads:
            raise RuntimeError("okunamadı")
        return list(self._ancestor_labels)

    def click(self) -> None:
        self.clicked = True


class RecordingKeyboard:
    def __init__(self) -> None:
        self.events: list[tuple[str, str]] = []

    def insert_text(self, text: str) -> None:
        self.events.append(("insert_text", text))

    def press(self, key: str) -> None:
        self.events.append(("press", key))

    def type(self, *args, **kwargs) -> None:
        raise AssertionError("keyboard.type asla çağrılmamalı")


class RecordingLocator:
    def __init__(
        self,
        events: list[tuple],
        *,
        selector: str = "",
        label: str = "",
        aria_label: str | None = None,
        present: bool = True,
    ) -> None:
        self._events = events
        self._selector = selector
        self._label = label
        self._aria_label = aria_label
        self._present = present

    @property
    def first(self) -> RecordingLocator:
        return self

    @property
    def last(self) -> RecordingLocator:
        return self

    def is_visible(self) -> bool:
        return self.count() > 0

    def count(self) -> int:
        return 1 if self._present else 0

    def wait_for(self, timeout: int | None = None, state: str | None = None) -> None:
        return None

    def inner_text(self) -> str:
        return self._label

    def get_attribute(self, name: str) -> str | None:
        if name == "aria-label":
            return self._aria_label
        return None

    def evaluate(self, script: str) -> list[str]:
        return []

    def click(self) -> None:
        self._events.append(("raw_click", self._label or self._aria_label or self._selector))

    def set_input_files(self, path: str) -> None:
        self._events.append(("set_input_files", self._selector, path))

    def locator(self, selector: str) -> RecordingLocator:
        return RecordingLocator(self._events, selector=selector)

    def get_by_text(self, text: str, exact: bool = False) -> RecordingLocator:
        return RecordingLocator(self._events, label=text)

    def get_by_role(self, role: str, name: str = "", exact: bool = False) -> RecordingLocator:
        return RecordingLocator(self._events, label=name)


class RecordingPage:
    def __init__(self) -> None:
        self.keyboard = RecordingKeyboard()
        self.events: list[tuple] = []

    def goto(self, url: str, wait_until: str | None = None) -> None:
        self.events.append(("goto", url))

    def bring_to_front(self) -> None:
        self.events.append(("bring_to_front",))

    def set_viewport_size(self, size: dict) -> None:
        self.events.append(("viewport", size))

    def locator(self, selector: str) -> RecordingLocator:
        if "Yeni gönderi" in selector:
            return RecordingLocator(self.events, selector=selector, aria_label="Yeni gönderi")
        if "Kırpmayı seç" in selector:
            return RecordingLocator(self.events, selector=selector, aria_label="Kırpmayı seç")
        return RecordingLocator(self.events, selector=selector)

    def get_by_text(self, text: str, exact: bool = False) -> RecordingLocator:
        return RecordingLocator(self.events, label=text)


class FakePage:
    pass


class FakeContext:
    def __init__(self) -> None:
        self.pages: list[FakePage] = []

    def new_page(self) -> FakePage:
        p = FakePage()
        self.pages.append(p)
        return p


class FakeBrowser:
    def __init__(self) -> None:
        self.contexts = [FakeContext()]


@contextmanager
def _fake_sync_playwright():
    yield object()


def _prepare_assets(
    tmp_path: Path,
    slug: str = "25-deneme",
    *,
    video: bool = True,
    cover: bool = True,
    desc_text: str | None = None,
) -> tuple[Path, Path]:
    root = tmp_path / "repo"
    root.mkdir(parents=True, exist_ok=True)
    out_dir = tmp_path / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    if video:
        (out_dir / f"{slug}.mp4").write_bytes(b"mp4")
    if cover:
        (out_dir / f"{slug}-kapak.png").write_bytes(b"png")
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


def test_type_text_multiline_uses_insert_text_and_shift_enter():
    page = RecordingPage()
    share._type_text(page, "a\nb\n\nc")
    assert page.keyboard.events == [
        ("insert_text", "a"),
        ("press", "Shift+Enter"),
        ("insert_text", "b"),
        ("press", "Shift+Enter"),
        ("press", "Shift+Enter"),
        ("insert_text", "c"),
    ]
    assert ("press", "Enter") not in page.keyboard.events


@pytest.mark.parametrize(
    "label",
    [
        "Paylaş",
        " paylaş ",
        "Share",
        "Share now",
        "Post",
        "Gönder",
        "Yayınla",
        "Publish",
        "Paylaşın",
        "Gönderin",
    ],
)
def test_click_blocks_forbidden_text(label):
    loc = FakeLocator(text=label)
    with pytest.raises(RuntimeError):
        share._click(loc)
    assert loc.clicked is False


@pytest.mark.parametrize("aria", ["Paylaş", " Share ", "Post", "Publish"])
def test_click_blocks_forbidden_aria_label(aria):
    loc = FakeLocator(text="", aria_label=aria)
    with pytest.raises(RuntimeError):
        share._click(loc)
    assert loc.clicked is False


def test_click_blocks_forbidden_ancestor_label():
    loc = FakeLocator(text="", ancestor_labels=["", "Share", ""])
    with pytest.raises(RuntimeError):
        share._click(loc)
    assert loc.clicked is False


def test_click_fails_closed_when_unreadable():
    loc = FakeLocator(fail_all_reads=True)
    with pytest.raises(RuntimeError):
        share._click(loc)
    assert loc.clicked is False


def test_click_allows_safe_labels_and_yeni_gonderi():
    loc1 = FakeLocator(text="İleri")
    share._click(loc1)
    assert loc1.clicked is True

    loc2 = FakeLocator(text="", aria_label="Yeni gönderi")
    share._click(loc2)
    assert loc2.clicked is True


def test_click_allow_param_for_post_only_when_explicit():
    loc_blocked = FakeLocator(text="Post")
    with pytest.raises(RuntimeError):
        share._click(loc_blocked)
    assert loc_blocked.clicked is False

    loc_allowed = FakeLocator(text="Post")
    share._click(loc_allowed, allow={"post"})
    assert loc_allowed.clicked is True


def test_flows_multiline_and_all_clicks_guarded(tmp_path, monkeypatch):
    monkeypatch.setattr(share.time, "sleep", lambda *_: None)
    video = tmp_path / "25-deneme.mp4"
    cover = tmp_path / "25-deneme-kapak.png"
    video.write_bytes(b"mp4")
    cover.write_bytes(b"png")
    caption = "Satır 1\nSatır 2\n\n#komur"

    for flow in (share._tiktok_flow, share._instagram_flow):
        page = RecordingPage()
        click_calls = 0
        orig_click = share._click

        def wrapped_click(*args, **kwargs):
            nonlocal click_calls
            click_calls += 1
            return orig_click(*args, **kwargs)

        monkeypatch.setattr(share, "_click", wrapped_click)
        flow(page, video, cover, caption)
        monkeypatch.setattr(share, "_click", orig_click)

        raw_clicks = [ev for ev in page.events if ev[0] == "raw_click"]
        assert click_calls > 0
        assert click_calls == len(raw_clicks)
        assert ("press", "Enter") not in page.keyboard.events
        assert ("press", "Shift+Enter") in page.keyboard.events
        assert ("insert_text", "Satır 1") in page.keyboard.events
        assert ("insert_text", "Satır 2") in page.keyboard.events
        assert ("insert_text", "#komur") in page.keyboard.events


def test_start_rejects_invalid_platform_and_slug(tmp_path):
    root, out_dir = _prepare_assets(tmp_path, desc_text=FULL_DESC)
    sharer = share.Sharer(root, lambda: out_dir)

    res = sharer.start("youtube", "25-deneme")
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


def test_start_busy_rejects_second_call_and_tracks_slug(tmp_path, monkeypatch):
    root, out_dir = _prepare_assets(tmp_path, desc_text=FULL_DESC)
    sharer = share.Sharer(root, lambda: out_dir)
    assert sharer.status()["tiktok"]["slug"] == ""

    entered = threading.Event()
    release = threading.Event()

    def slow_flow(page, video, cover, text):
        entered.set()
        release.wait(timeout=5)

    monkeypatch.setattr(share, "_ensure_chrome", lambda *a, **kw: None)
    monkeypatch.setattr(share, "_sync_playwright", _fake_sync_playwright)
    monkeypatch.setattr(share, "_connect", lambda p: FakeBrowser())
    monkeypatch.setattr(share, "_tiktok_flow", slow_flow)

    first = sharer.start("tiktok", "25-deneme")
    assert first == {"ok": True}
    assert entered.wait(timeout=5)
    assert sharer.status()["tiktok"]["slug"] == "25-deneme"

    second = sharer.start("tiktok", "25-deneme")
    assert second == {"ok": False, "message": "meşgul"}

    release.set()
    sharer._threads["tiktok"].join(timeout=5)
    st = sharer.status()["tiktok"]
    assert st["state"] == "ready"
    assert st["slug"] == "25-deneme"


def test_start_success_sets_ready_and_slug(tmp_path, monkeypatch):
    root, out_dir = _prepare_assets(tmp_path, desc_text=FULL_DESC)
    sharer = share.Sharer(root, lambda: out_dir)
    captured = {}

    def fake_tiktok(page, video, cover, text):
        captured["page"] = page
        captured["video"] = video
        captured["cover"] = cover
        captured["text"] = text

    monkeypatch.setattr(share, "_ensure_chrome", lambda *a, **kw: None)
    monkeypatch.setattr(share, "_sync_playwright", _fake_sync_playwright)
    monkeypatch.setattr(share, "_connect", lambda p: FakeBrowser())
    monkeypatch.setattr(share, "_tiktok_flow", fake_tiktok)

    res = sharer.start("tiktok", "25-deneme")
    assert res == {"ok": True}
    sharer._threads["tiktok"].join(timeout=5)

    st = sharer.status()["tiktok"]
    assert st["state"] == "ready"
    assert st["slug"] == "25-deneme"
    assert "Paylaş'a sen bas" in st["message"]
    assert captured["video"] == out_dir / "25-deneme.mp4"
    assert captured["cover"] == out_dir / "25-deneme-kapak.png"
    assert captured["text"] == "TikTok açıklama #komur"


def test_start_error_sets_error_status_and_slug(tmp_path, monkeypatch):
    root, out_dir = _prepare_assets(tmp_path, desc_text=FULL_DESC)
    sharer = share.Sharer(root, lambda: out_dir)

    def broken_flow(page, video, cover, text):
        raise RuntimeError("kapak yüklenemedi")

    monkeypatch.setattr(share, "_ensure_chrome", lambda *a, **kw: None)
    monkeypatch.setattr(share, "_sync_playwright", _fake_sync_playwright)
    monkeypatch.setattr(share, "_connect", lambda p: FakeBrowser())
    monkeypatch.setattr(share, "_tiktok_flow", broken_flow)

    res = sharer.start("tiktok", "25-deneme")
    assert res == {"ok": True}
    sharer._threads["tiktok"].join(timeout=5)

    st = sharer.status()["tiktok"]
    assert st["state"] == "error"
    assert st["slug"] == "25-deneme"
    assert "kapak yüklenemedi" in st["message"]


def test_source_code_safety_guards():
    source_path = Path(share.__file__)
    source = source_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    click_fn = next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "_click"
    )

    assert source.count(".click(") == 1
    click_lines = [i for i, line in enumerate(source.splitlines(), start=1) if ".click(" in line]
    assert len(click_lines) == 1
    assert click_fn.lineno <= click_lines[0] <= click_fn.end_lineno

    assert "keyboard.type(" not in source
    assert 'press("Enter")' not in source
    assert "press('Enter')" not in source
    assert ".tap(" not in source
    assert "dispatch_event(" not in source
    assert ".check(" not in source

    eval_lines = [i for i, line in enumerate(source.splitlines(), start=1) if ".evaluate(" in line]
    assert len(eval_lines) == 1
    assert click_fn.lineno <= eval_lines[0] <= click_fn.end_lineno
    assert "click" not in share._ANCESTOR_READ_JS.casefold()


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


def test_connect_passes_cdp_url_and_no_defaults():
    calls: list[tuple[tuple, dict]] = []
    sentinel = FakeBrowser()

    class FakeChromium:
        def connect_over_cdp(self, *args, **kwargs):
            calls.append((args, kwargs))
            return sentinel

    class FakePlaywright:
        chromium = FakeChromium()

    browser = share._connect(FakePlaywright())
    assert browser is sentinel
    assert calls == [((share.CDP_URL,), {"no_defaults": True})]
