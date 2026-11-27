"""Anlatım tarzları: styles.py, denetim, son 3 video yasağı, yazar istemi, arayüz."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import layouts  # noqa: E402
import styles  # noqa: E402
from app import core, procs  # noqa: E402
from app.pipeline import Pipeline  # noqa: E402
from check_scenes import check_scenes_file, validate_style  # noqa: E402

PROMPTS = PROJECT_ROOT / "app" / "prompts"


# ---------- styles.py ----------
def test_exact_styles():
    assert list(styles.STYLES) == ["klasik", "geri-sayim", "soru-cevap", "mit-gercek", "hikaye", "once-sonra"]
    for sid, s in styles.STYLES.items():
        assert s.id == sid and s.name and len(s.guide) > 60


def test_get_defaults_to_klasik():
    assert styles.get(None).id == "klasik" and styles.get("yok").id == "klasik"
    assert styles.get("hikaye").id == "hikaye"


# ---------- check_scenes ----------
def test_validate_style_rules():
    assert validate_style({}, []) == []  # eski taslaklar: tarz yok, hata yok
    assert validate_style({"style": "hikaye"}, ["klasik"]) == []
    err = validate_style({"style": "yok"}, [])
    assert err and err[0].startswith("HATA:") and "hikaye" in err[0]
    err = validate_style({"style": "klasik"}, ["klasik", "hikaye"])
    assert err and "son videolarda" in err[0] and "klasik" not in err[0].split("Seçenekler:")[1]
    assert validate_style({"style": ["x"]}, [])


def test_check_file_banned_styles(tmp_path, capsys):
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"title": "t", "slug": "01-x", "style": "klasik",
                             "scenes": [{"id": "a", "head": ["A"], "text": "m", "visual": "none"}]}), encoding="utf-8")
    assert check_scenes_file(p, banned_styles=["klasik"]) == 1
    assert "klasik" in capsys.readouterr().out
    assert check_scenes_file(p) == 0


# ---------- core ----------
def _sc(**kw):
    return json.dumps(kw)


def test_recent_styles_default_and_n():
    entries = [("Video 08: a", _sc(style="hikaye")), ("Video 07: b", None), ("Video 06: c", _sc(style="mit-gercek")),
               ("Video 05: d", _sc(style="once-sonra")), ("app: x", _sc(style="geri-sayim"))]
    assert core.recent_styles(entries) == ["hikaye", "klasik", "mit-gercek"]
    assert core.recent_styles(entries, n=2, exclude_nn=8) == ["klasik", "mit-gercek"]


def test_recent_worlds_unchanged_via_helper():
    assert core.recent_worlds([("Video 05: x", _sc(world="neon")), ("Video 04: y", None)]) == ["neon", "gece"]
    assert core.recent_values([("Video 05: x", _sc(style=3))], "style", "klasik") == ["klasik"]


def test_writer_prompt_fills_styles_and_engine_values():
    out = core.writer_prompt("f", 7, [], "S:{styles}|L:{layouts}|K:{komur}|X:{fx}",
                             styles=[("hikaye", "Hikâye", "küçük senaryo")])
    assert "hikaye: Hikâye — küçük senaryo" in out
    for v in layouts.LAYOUTS + layouts.KOMUR + layouts.FX:
        assert f"{v}:" in out
    assert "{styles}" not in out and "{layouts}" not in out


def test_prompts_mention_rules():
    w = (PROMPTS / "writer.txt").read_text(encoding="utf-8")
    for ph in ("{styles}", "{layouts}", "{komur}", "{fx}"):
        assert ph in w
    for word in ("vs", '"style"', "cta", "post", "world"):
        assert word in w
    for f in ("auditor.txt", "repair.txt"):
        t = (PROMPTS / f).read_text(encoding="utf-8")
        for word in ("layout", "komur", "fx", "vs", "style"):
            assert word in t, (f, word)


# ---------- procs ----------
def test_run_check_passes_banned_styles(monkeypatch):
    seen = []

    class R:
        returncode = 0
        stdout = "0 hata, 0 uyarı"
        stderr = ""

    monkeypatch.setattr(procs.subprocess, "run", lambda cmd, **k: seen.append(cmd) or R())
    procs.run_check("x.json", banned=["neon"], banned_styles=["klasik", "hikaye"], require_world=True)
    assert seen[0][-5:] == ["--banned", "neon", "--banned-styles", "klasik,hikaye", "--require-world"]


# ---------- pipeline ----------
def test_index_html_shows_style_name():
    page = (PROJECT_ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")
    assert '/static/studio.js' in page
    page += (PROJECT_ROOT / 'app/static/studio.js').read_text(encoding='utf-8')
    assert "Anlatım tarzı" in page and "st.styles" in page
