"""Ek dünyalar: eski tanımlar sabit, yerel kaynaklar ve aynı sahne motoru."""

from __future__ import annotations

import copy
from dataclasses import asdict
import hashlib
import importlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import build  # noqa: E402
import worlds  # noqa: E402
from worlds.extra import EXTRA_WORLDS  # noqa: E402

OLD_IDS = (
    "gece", "terminal", "defter", "neon", "teknik", "gazete", "tuptv",
    "cizgiroman", "uzay", "karatahta", "vaporwave", "piksel", "poster",
    "pano", "papirus", "kraft", "laboratuvar", "sinema", "japon", "grafiti", "okyanus",
)
NEW_IDS = ("sera", "atolye", "muze", "buzul", "kum", "sehir", "dag", "yagmur")


def test_registry_appends_eight_worlds_and_preserves_old_definitions():
    assert tuple(worlds.WORLDS) == OLD_IDS + NEW_IDS
    assert tuple(worlds.ORDER) == OLD_IDS + NEW_IDS
    assert len(worlds.WORLDS) == 29
    for wid in OLD_IDS:
        assert worlds.get(wid) is importlib.import_module(f"worlds.{wid}").WORLD
    # Tanımlar ek seçenekler yazılmadan önce alınmıştır; CSS/dekor/hareket dahil.
    payload = json.dumps([asdict(worlds.get(wid)) for wid in OLD_IDS], sort_keys=True, ensure_ascii=False)
    assert hashlib.sha256(payload.encode()).hexdigest() == "2f28528196cb726abe3890a2acdeb5812f8dbd0fa0a3201608a2307fa8f89ec9"


@pytest.mark.parametrize("w", EXTRA_WORLDS, ids=NEW_IDS)
def test_extra_world_has_local_fonts_decor_and_seek_safe_motion(w):
    assert worlds.get(w.id) is w
    assert w.name and w.desc and w.css.strip()
    assert w.transition in worlds.TRANSITIONS
    assert all(cap >= 8 for cap in w.head_chars)
    assert w.fonts
    for font in w.fonts:
        for subset in ("latin", "latin-ext"):
            assert (ROOT / "assets" / "fonts" / f"{font.stem}-{subset}.woff2").is_file()
    art = ET.fromstring(w.decor)
    assert art.attrib["viewBox"] == "0 0 1080 1920"
    assert art.attrib["aria-hidden"] == "true"
    assert len(art) > 0
    source = w.css + w.decor + "".join(w.motion.values())
    for unsafe in ("Date.now", "Math.random", "fetch(", "setInterval", "setTimeout", "repeat: -1",
                   "animation:", "@keyframes", "<script", "<animate", "<image", "http://", "https://"):
        # SVG namespace is an identifier, not a media/network dependency.
        assert unsafe not in source.replace('xmlns="http://www.w3.org/2000/svg"', "")
    assert set(w.motion) == {"l1", "l2", "card"}
    for motion in w.motion.values():
        assert re.search(r"duration: 0\.\d+", motion)
        for bad in ("width:", "height:", "top:", "left:", "fontSize:"):
            assert bad not in motion
    css = worlds.world_css(w)
    assert ".card { left: 60px; right: 160px;" in css
    assert ".sub { left: 60px; right: 160px; top: 1300px;" in css


def _luminance(color):
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
    return sum(v * weight for v, weight in zip(linear, (.2126, .7152, .0722)))


def _contrast(a, b):
    light, dark = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (light + .05) / (dark + .05)


@pytest.mark.parametrize("w", EXTRA_WORLDS, ids=NEW_IDS)
def test_text_palettes_have_legible_contrast(w):
    colors = dict(re.findall(r"--([a-z0-9-]+):\s*(#[0-9a-f]{6})\s*;", w.css))
    for fg in ("title", "muted"):
        for bg in ("ground", "ground-2"):
            assert _contrast(colors[fg], colors[bg]) >= 4.5, (w.id, fg, bg)
    for fg, bg in (("card-ink", "card"), ("sub-ink", "sub-bg"),
                   ("ok-ink", "card"), ("bad", "card"), ("muted-ink", "card")):
        assert _contrast(colors[fg], colors[bg]) >= 4.5, (w.id, fg, bg)
    for bg in ("accent", "good", "pill-1", "pill-2", "pill-3", "off"):
        assert _contrast("#ffffff", colors[bg]) >= 4.5, (w.id, bg)


@pytest.mark.parametrize("wid", NEW_IDS)
@pytest.mark.parametrize("fixture", ("demo_timed", "anlatim_demo"))
def test_extra_world_build_is_deterministic_in_both_scene_modes(wid, fixture, tmp_path, monkeypatch):
    cfg = json.loads((ROOT / "tests" / "fixtures" / f"{fixture}.json").read_text(encoding="utf-8"))
    cfg["world"] = wid
    original = copy.deepcopy(cfg)
    (tmp_path / ".build").mkdir()
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build, "TMP", tmp_path / ".build")

    def make():
        build.build_html(copy.deepcopy(cfg), cfg["total"])
        return (tmp_path / "index.html").read_text(encoding="utf-8")

    page = make()
    assert page == make()
    assert cfg == original
    assert 'data-width="1080" data-height="1920"' in page
    assert 'id="komur"' in page and 'id="voice"' in page
    assert worlds.get(wid).decor in page
    assert 'window.__timelines["main"] = tl' in page
    assert "Math.random" not in page and "Date.now" not in page
    for scene in cfg["scenes"]:
        assert f'id="sc-{scene["id"]}"' in page


def test_extra_backgrounds_are_distinct():
    assert len({w.decor for w in EXTRA_WORLDS}) == 8
    assert len({w.css for w in EXTRA_WORLDS}) == 8
    assert not {w.decor for w in EXTRA_WORLDS} & {worlds.get(wid).decor for wid in OLD_IDS}
