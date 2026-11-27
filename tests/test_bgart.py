"""Arka plan görselleri: sorgu adı, doluluk ölçümü, ikon seçimi, önbellek/indirme (sahte komut), HTML/JS."""

from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import bgart  # noqa: E402
import build  # noqa: E402
from check_scenes import validate_bg  # noqa: E402

FIX = PROJECT_ROOT / "tests" / "fixtures"


def test_query_slug():
    assert bgart.query_slug("Rising Chart!") == "rising-chart"
    assert bgart.query_slug("  brick  wall ") == "brick-wall"
    assert bgart.query_slug("a/b_c") == "a-b-c"


def test_pick_thin_icon_first():
    r = bgart.pick([0.6, 0.2, 0.1, 0.5])
    assert r["main"] == 1 and r["sats"] == [0, 2]
    assert r["opacity"] == 0.17


def test_pick_all_filled_least_filled_reduced_opacity():
    r = bgart.pick([0.9, 0.5, 0.7, 0.8])
    assert r["main"] == 1
    assert r["opacity"] == round(0.17 * 0.25 / 0.5, 3)
    assert r["sats"] == [0, 2]


def test_pick_opacity_floor_and_zero_guard():
    assert bgart.pick([1.0])["opacity"] == 0.08
    assert bgart.pick([0.0])["opacity"] == 0.17  # boş ikon: bölme hatası yok


def test_pick_sat_counts():
    assert bgart.pick([0.2])["sats"] == []
    assert bgart.pick([0.2, 0.3])["sats"] == [1]
    assert len(bgart.pick([0.2, 0.3, 0.3])["sats"]) == 2
    assert len(bgart.pick([0.2, 0.3, 0.3, 0.3])["sats"]) == 2


def _ff(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


def test_fill_ratio_real_png(tmp_path):
    full, empty, half = tmp_path / "f.png", tmp_path / "e.png", tmp_path / "h.png"
    _ff("-f", "lavfi", "-i", "color=c=black@1.0:s=10x10", "-vf", "format=rgba", "-frames:v", "1", str(full))
    _ff("-f", "lavfi", "-i", "color=c=black@0.0:s=10x10", "-vf", "format=rgba,colorchannelmixer=aa=0", "-frames:v", "1", str(empty))
    _ff("-f", "lavfi", "-i", "color=c=black@0.0:s=10x10", "-vf",
        "format=rgba,colorchannelmixer=aa=0,drawbox=x=0:y=0:w=10:h=5:color=black@1.0:t=fill:replace=1", "-frames:v", "1", str(half))
    assert bgart.fill_ratio(full) == 1.0
    assert bgart.fill_ratio(empty) == 0.0
    assert bgart.fill_ratio(half) == pytest.approx(0.5, abs=0.01)


# ---- ensure_icons ----

def _cfg(**root):
    return {**root, "scenes": [{"id": "a", "bg": "Rocket"}, {"id": "b"}, {"id": "c", "bg": "  "}]}


def _fills(files, values):
    table = dict(zip(files, values))
    return lambda p: table[Path(p).name]


def test_ensure_icons_downloads_and_sets_art(tmp_path, monkeypatch):
    calls = []

    def fake_run(cmd, **kw):
        calls.append(cmd)
        out = Path(cmd[cmd.index("--out-dir") + 1])
        pre = cmd[cmd.index("--prefix") + 1]
        out.mkdir(parents=True, exist_ok=True)
        files = []
        for i in range(4):
            p = out / f"{pre}-{i}.png"
            p.write_bytes(b"x")
            files.append(str(p))
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"files": files}), "")

    monkeypatch.setattr(bgart, "fill_ratio", _fills([f"rocket-{i}.png" for i in range(4)], [0.6, 0.2, 0.1, 0.5]))
    cfg = _cfg()
    bgart.ensure_icons(cfg, run=fake_run, root=tmp_path)
    assert len(calls) == 1
    assert cfg["scenes"][0]["_bgart"] == {"main": "assets/bg/rocket-1.png",
                                          "sats": ["assets/bg/rocket-0.png", "assets/bg/rocket-2.png"],
                                          "opacity": 0.17}
    assert "_bgart" not in cfg["scenes"][1] and "_bgart" not in cfg["scenes"][2]


def test_ensure_icons_cache_hit_no_run(tmp_path, monkeypatch):
    d = tmp_path / "assets" / "bg"
    d.mkdir(parents=True)
    for i in range(3):
        (d / f"rocket-{i}.png").write_bytes(b"x")

    def boom(*a, **k):
        raise AssertionError("önbellekte varken indirme çağrıldı")

    monkeypatch.setattr(bgart, "fill_ratio", _fills([f"rocket-{i}.png" for i in range(3)], [0.2, 0.3, 0.4]))
    cfg = _cfg()
    bgart.ensure_icons(cfg, run=boom, root=tmp_path)
    assert cfg["scenes"][0]["_bgart"]["main"] == "assets/bg/rocket-0.png"
    assert cfg["scenes"][0]["_bgart"]["sats"] == ["assets/bg/rocket-1.png", "assets/bg/rocket-2.png"]


@pytest.mark.parametrize("mode", ["rc", "badjson", "raise", "nofiles"])
def test_ensure_icons_failure_warns_and_skips(tmp_path, capsys, mode):
    def fake_run(cmd, **kw):
        if mode == "raise":
            raise subprocess.TimeoutExpired(cmd, 60)
        if mode == "rc":
            return subprocess.CompletedProcess(cmd, 1, "", "giriş yok")
        if mode == "badjson":
            return subprocess.CompletedProcess(cmd, 0, "çöp", "")
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"files": []}), "")

    cfg = _cfg()
    bgart.ensure_icons(cfg, run=fake_run, root=tmp_path)
    assert "_bgart" not in cfg["scenes"][0]
    assert "UYARI: a arka plan görseli alınamadı" in capsys.readouterr().out


def test_ensure_icons_root_false_does_nothing(tmp_path):
    def boom(*a, **k):
        raise AssertionError("çağrılmamalı")

    cfg = _cfg(bg=False)
    bgart.ensure_icons(cfg, run=boom, root=tmp_path)
    assert all("_bgart" not in s for s in cfg["scenes"])


# ---- HTML / JS ----

ART = {"main": "assets/bg/x-1.png", "sats": ["assets/bg/x-0.png", "assets/bg/x-2.png"], "opacity": 0.12}


def test_art_html_full_and_no_sats():
    h = bgart.art_html({"_bgart": ART})
    assert h == ('<div class="bgart" data-layout-allow-overlap>'
                 '<i class="bg-main" style="--img:url(assets/bg/x-1.png);opacity:0.12"></i>'
                 '<i class="bg-sat s1" style="--img:url(assets/bg/x-0.png)"></i>'
                 '<i class="bg-sat s2" style="--img:url(assets/bg/x-2.png)"></i></div>')
    h1 = bgart.art_html({"_bgart": {**ART, "sats": []}})
    assert "bg-sat" not in h1 and h1.endswith("</i></div>")


def test_art_js():
    js = bgart.art_js({"id": "a", "start": 2.5, "dur": 4.0, "_bgart": ART})
    assert js == [
        'tl.fromTo("#sc-a .bg-main", {scale: 0.82, rotation: -5}, {scale: 1.1, rotation: 5, duration: 4.0, '
        'ease: "none", immediateRender: false}, 2.5);',
        'tl.from("#sc-a .bgart i", {opacity: 0, duration: 0.7, ease: "power1.out"}, 2.5);',
        'tl.fromTo("#sc-a .bg-sat", {y: 50}, {y: -50, duration: 4.0, ease: "none", immediateRender: false}, 2.5);']
    assert len(bgart.art_js({"id": "a", "start": 0, "dur": 1, "_bgart": {**ART, "sats": []}})) == 2


# ---- build_html ----

@pytest.fixture
def demo():
    return json.loads((FIX / "demo_timed.json").read_text(encoding="utf-8"))


@pytest.fixture
def out(tmp_path, monkeypatch):
    (tmp_path / ".build").mkdir()
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build, "TMP", tmp_path / ".build")
    return tmp_path


def _make(cfg, out):
    build.build_html(copy.deepcopy(cfg), cfg["total"])
    return (out / "index.html").read_text(encoding="utf-8")


def test_golden_unchanged_without_bg(demo, out):
    page = _make(demo, out)
    assert page == (FIX / "gece_golden.html").read_text(encoding="utf-8")
    assert "bgart" not in page


def test_build_html_with_art(demo, out):
    demo["scenes"][0]["_bgart"] = ART
    page = _make(demo, out)
    sid = demo["scenes"][0]["id"]
    assert page.count('<div class="bgart"') == 1
    assert ".bgart i {" in page and ".bg-sat.s2" in page
    sec = page.split(f'id="sc-{sid}"', 1)[1]
    assert sec.split(">", 1)[1].lstrip().startswith('<div class="bgart"')
    assert f'"#sc-{sid} .bg-main"' in page


# ---- validate_bg ----

def _sc(n=3, **first):
    return [{"id": str(i), **(first if i == 0 else {})} for i in range(n)]


def test_validate_bg_ok():
    assert validate_bg({"scenes": _sc(bg="rising chart")}) == ([], [])
    assert validate_bg({"bg": False, "scenes": _sc()}) == ([], [])


def test_validate_bg_missing_warns_only_with_three_scenes():
    _, w = validate_bg({"scenes": _sc()})
    assert w and w[0].startswith("UYARI") and "arka plan görseli yok" in w[0]
    assert validate_bg({"scenes": _sc(2)}) == ([], [])


@pytest.mark.parametrize("bad", ["", "  ", 5, ["x"], "one two three four five", "kalp ❤", "güneş"])
def test_validate_bg_bad_scene_value(bad):
    e, _ = validate_bg({"scenes": _sc(bg=bad)})
    assert e and e[0].startswith("HATA") and "bg" in e[0]


@pytest.mark.parametrize("bad", [True, "rocket", {}])
def test_validate_bg_bad_root(bad):
    e, _ = validate_bg({"bg": bad, "scenes": _sc()})
    assert e and e[0].startswith("HATA")


# ---- istemler ve arayüz ----

def test_prompts_know_bg():
    for name in ("writer.txt", "auditor.txt", "repair.txt"):
        assert '"bg"' in (PROJECT_ROOT / "app" / "prompts" / name).read_text(encoding="utf-8"), name


def test_review_screen_has_bg_field():
    html = (PROJECT_ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")
    assert '/static/studio.js' in html
    html += (PROJECT_ROOT / 'app/static/studio.js').read_text(encoding='utf-8')
    assert "Arka plan görseli (İngilizce)" in html and "s.bg" in html
