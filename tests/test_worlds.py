"""Görsel dünyalar: build.py'nin dünya seçimiyle HTML üretmesi."""

from __future__ import annotations

import copy
import json
from pathlib import Path
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import build  # noqa: E402

FIX = PROJECT_ROOT / "tests" / "fixtures"


@pytest.fixture
def demo() -> dict:
    return json.loads((FIX / "demo_timed.json").read_text(encoding="utf-8"))


@pytest.fixture
def out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / ".build").mkdir()
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build, "TMP", tmp_path / ".build")
    return tmp_path


def make(cfg: dict, out: Path) -> str:
    build.build_html(copy.deepcopy(cfg), cfg["total"])
    return (out / "index.html").read_text(encoding="utf-8")


def test_gece_output_unchanged(demo, out):
    assert make(demo, out) == (FIX / "gece_golden.html").read_text(encoding="utf-8")


def test_world_gece_explicit_same(demo, out):
    demo["world"] = "gece"
    assert make(demo, out) == (FIX / "gece_golden.html").read_text(encoding="utf-8")


def test_unknown_world_raises(demo, out):
    demo["world"] = "yok"
    with pytest.raises(KeyError):
        make(demo, out)


import worlds  # noqa: E402
from worlds import Font, World  # noqa: E402


def test_font_face_css_two_subsets():
    css = worlds.font_face_css((Font("Deneme Sans", "deneme", "400 900"),))
    assert css.count("@font-face") == 2
    assert 'url("assets/fonts/deneme-latin.woff2")' in css
    assert 'url("assets/fonts/deneme-latin-ext.woff2")' in css
    assert 'font-family: "Deneme Sans"' in css and "font-weight: 400 900" in css
    assert "U+0131" in css  # ı latin alt kümesinde


def test_transition_js_skips_first_scene():
    js = worlds.transition_js("flash", [(0.0, "#sc-a"), (4.0, "#sc-b"), (8.0, "#sc-c")])
    assert "3.92" in js and "7.92" in js
    assert "-0.08" not in js


@pytest.mark.parametrize("kind", ["flash", "wipe", "static", "glitch", "iris", "page", "zoom"])
def test_every_transition_emits_js(kind):
    assert worlds.transition_js(kind, [(0.0, "#sc-a"), (4.0, "#sc-b")]).strip()


def test_none_transition_empty():
    assert worlds.transition_js("none", [(0.0, "#sc-a"), (4.0, "#sc-b")]) == ""


def test_unknown_transition_raises():
    with pytest.raises(KeyError):
        worlds.transition_js("yok", [(0.0, "#sc-a"), (4.0, "#sc-b")])


def _with_world(monkeypatch, w: World) -> None:
    monkeypatch.setitem(worlds.WORLDS, w.id, w)


def test_accessory_decor_fx_and_fonts_applied(demo, out, monkeypatch):
    _with_world(monkeypatch, World(
        id="deneme", name="Deneme", desc="d", fonts=(Font("Deneme Sans", "deneme"),),
        css=".head { top: 300px; }", transition="flash",
        decor='<div class="deco-x"></div>', accessory='<circle id="t"/>'))
    demo["world"] = "deneme"
    page = make(demo, out)
    assert '<g id="acc"><circle id="t"/></g></svg>' in page
    assert '<div class="dots"></div><div class="deco-x"></div>' in page
    assert '<div id="fx"></div>' in page
    assert "deneme-latin.woff2" in page and ".head { top: 300px; }" in page
    assert page.index(".head { top: 300px; }") > page.index("#komur { position")


def test_build_deterministic(demo, out, monkeypatch):
    _with_world(monkeypatch, World(id="deneme", name="D", desc="d", transition="glitch"))
    demo["world"] = "deneme"
    assert make(demo, out) == make(demo, out)


def test_new_worlds_get_safe_layout_base():
    css = worlds.world_css(World(id="deneme", name="D", desc="d"))
    assert ".card { left: 60px; right: 160px;" in css
    assert "--bubble:" in css
    assert worlds.world_css(worlds.get("gece")) == ""


@pytest.mark.parametrize("wid", list(worlds.WORLDS))
def test_every_world_builds_all_kinds(wid, demo, out):
    demo["world"] = wid
    page = make(demo, out)
    for s in demo["scenes"]:
        assert f'id="sc-{s["id"]}"' in page
    assert 'id="komur"' in page
    w = worlds.get(wid)
    for f in w.fonts:
        for sub in ("latin", "latin-ext"):
            assert (PROJECT_ROOT / "assets" / "fonts" / f"{f.stem}-{sub}.woff2").is_file()
    assert w.transition in worlds.TRANSITIONS


def test_world_ids_match_files():
    for wid, w in worlds.WORLDS.items():
        assert w.id == wid and w.name and w.desc


@pytest.mark.parametrize("wid", list(worlds.WORLDS))
def test_motion_uses_only_smooth_properties(wid):
    # HyperFrames: yerleşim özellikleri piksele oturur ve render'da titrer
    for v in worlds.get(wid).motion.values():
        for bad in ("letterSpacing", "width", "height", "top:", "left:", "fontSize", "padding", "margin"):
            assert bad not in v, (wid, bad)


def test_clipped_cards_do_not_clip_lie_stamp():
    import re
    for w in worlds.WORLDS.values():
        for sel, body in re.findall(r"([^{}]+)\{([^}]*)\}", w.css):
            if "clip-path" in body and re.search(r"(^|[\s,])\.card\s*$", sel.strip()):
                assert re.search(r"\.card\.lie\s*\{[^}]*clip-path:\s*none", w.css), w.id


def test_load_config_rejects_unknown_world_before_voice(tmp_path):
    import build
    p = tmp_path / "scenes.json"
    p.write_text('{"title":"Test", "slug":"99-test", "world": "termnial", "scenes": [{"id":"one", "head":["A","B"], "text":"Merhaba."}]}', encoding="utf-8")
    with pytest.raises(SystemExit):
        build.load_config(p)


def test_long_head_line_is_zoomed_to_fit():
    w = worlds.get("neon")
    s = {"id": "a", "start": 0, "dur": 1, "head": ["KISA", "AJANLARA DEVRET"], "visual": "none"}
    html = build.scene_html(s, w)
    assert '<span class="l1">KISA</span>' in html
    cap = w.head_chars[1]
    assert f'<span class="l2" style="zoom:{cap / 15:.3f}">AJANLARA DEVRET</span>' in html


def test_every_world_has_head_capacity():
    for w in worlds.WORLDS.values():
        assert len(w.head_chars) == 2 and all(isinstance(c, int) and c >= 8 for c in w.head_chars), w.id
