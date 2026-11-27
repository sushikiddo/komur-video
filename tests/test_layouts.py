"""Anlatım çeşitliliği motoru: sahne düzenleri, Kömür konumu, efektler, çıkışlar, vs görseli."""

from __future__ import annotations

import copy
import json
from pathlib import Path
import re
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import build  # noqa: E402
import layouts  # noqa: E402
import worlds  # noqa: E402

FIX = PROJECT_ROOT / "tests" / "fixtures"


@pytest.fixture
def demo() -> dict:
    return json.loads((FIX / "demo_timed.json").read_text(encoding="utf-8"))


@pytest.fixture
def out(tmp_path, monkeypatch):
    (tmp_path / ".build").mkdir()
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build, "TMP", tmp_path / ".build")
    return tmp_path


def make(cfg, out):
    build.build_html(copy.deepcopy(cfg), cfg["total"])
    return (out / "index.html").read_text(encoding="utf-8")


def scene(demo, sid):
    return next(s for s in demo["scenes"] if s["id"] == sid)


def section(page, sid):
    m = re.search(rf'<section id="sc-{sid}".*?</section>', page, re.S)
    assert m, sid
    return m.group(0)


def lay(demo, sid, **kw):
    scene(demo, sid).update(kw)


# ---------- eski scenes.json bugünkü gibi ----------
def test_old_config_has_no_new_markup(demo, out):
    page = make(demo, out)
    assert "lay-" not in page and 'id="cam"' not in page and 'class="tail"' not in page
    assert "#root #komur" not in page  # Kömür'ün dünya konumu korunur
    assert "scale: 1.55" in page  # görselsiz sahnede bugünkü büyüme
    for s in demo["scenes"]:
        assert re.search(rf'<section id="sc-{s["id"]}" class="clip scene" data-start', page)


def test_old_config_only_timeline_lines_differ_from_golden(demo, out):
    golden = (FIX / "gece_golden.html").read_text(encoding="utf-8")
    page = make(demo, out)
    keep = lambda t: [x for x in t.splitlines() if not x.strip().startswith("tl.")]
    # HTML/CSS aynı; yalnız zaman çizelgesi (çıkış animasyonları) eklenir
    assert keep(page) == keep(golden)


# ---------- düzenler ----------
def test_layout_classes_and_cards(demo, out):
    lay(demo, "s2", layout="yan")
    lay(demo, "s3", layout="ust")
    lay(demo, "s4", layout="dev")
    lay(demo, "s5", layout="yakin")
    lay(demo, "s6", layout="kart")
    page = make(demo, out)
    yan, ust, dev, yakin, kart = (section(page, x) for x in ("s2", "s3", "s4", "s5", "s6"))
    assert 'class="clip scene lay-yan"' in yan and 'class="tail"' in yan and 'class="card meter' in yan
    assert 'class="clip scene lay-ust"' in ust and 'class="card models' in ust
    assert 'class="clip scene lay-dev"' in dev and 'class="card' not in dev and 'class="dw"' in dev
    assert 'class="clip scene"' in yakin and 'class="card' not in yakin
    assert 'class="clip scene"' in kart and 'class="card skills' in kart


def test_subtitle_high_only_for_yakin(demo, out):
    lay(demo, "s2", layout="yakin")
    lay(demo, "s3", layout="dev")
    page = make(demo, out)
    sub = lambda sid: re.search(rf'class="clip sub( high)?" data-start="{scene(demo, sid)["start"]}"', page)
    assert sub("s2").group(1) == " high"
    assert sub("s3").group(1) is None  # dev: dev yazı üstte, altyazı altta


def test_dev_words_split_and_zoom(demo, out):
    lay(demo, "s2", layout="dev", head=["KOTAN", "BİTİYOR HIZLA"])
    h = section(make(demo, out), "s2")
    assert h.count('<i class="dw">') == 3
    assert "zoom:" in h


def dev_zooms(h):
    return [float(z) for z in re.findall(r'class="l[12]" style="zoom:([\d.]+)"', h)]


def test_dev_is_giant_and_centered_in_box(demo, out):
    lay(demo, "s2", layout="dev", head=["KOTAN", "BİTİYOR"])
    h = section(make(demo, out), "s2")
    assert all(z >= 1.8 for z in dev_zooms(h)) and len(dev_zooms(h)) == 2
    assert h.index('class="col"') < h.index('class="head"')  # dikey ortalama kutusu


def test_dev_zoom_shrinks_for_long_text_but_not_below_one(demo, out):
    lay(demo, "s2", layout="dev", head=["ASİSTANLARIN BİRLEŞTİRİLMESİ", "ÇOK UZUN BİR İKİNCİ SATIR METNİ"])
    zs = dev_zooms(section(make(demo, out), "s2"))
    assert all(1.0 <= z < 1.8 for z in zs)


def test_dev_height_estimate_fits_every_world():
    for w in worlds.WORLDS.values():
        zs = build.dev_zooms(["TEK KELİME", "YETERLİ"], w)
        assert min(zs) >= 1.0


def test_inset_parsing_from_world_css():
    assert build.rule_insets(worlds.get("gece"), ".card", (90, 90)) == (90, 90)
    assert build.rule_insets(worlds.get("defter"), ".card", (60, 160)) == (80, 172)
    assert build.rule_insets(worlds.get("neon"), ".card", (60, 160)) == (60, 160)


def test_ust_keeps_world_card_insets(demo, out):
    lay(demo, "s3", layout="ust")
    h = section(make(demo, out), "s3")
    assert 'class="card models" style="margin:0 90px 0 90px"' in h  # gece: simetrik, eski kart genişliği
    demo2 = json.loads(json.dumps(demo))
    demo2["world"] = "defter"
    assert 'style="margin:0 172px 0 80px"' in section(make(demo2, out), "s3")


def test_only_yan_offsets_card(demo, out):
    lay(demo, "s2", layout="kart", komur="sol")
    lay(demo, "s3", layout="ust", komur="sol")
    page = make(demo, out)
    assert "lay-" not in section(page, "s2") and "left: 190px" not in page.split("#root .scene.lay-yan")[0]
    assert 'class="clip scene lay-ust"' in section(page, "s3")


def test_yan_card_goes_opposite_komur(demo, out):
    lay(demo, "s2", layout="yan")
    lay(demo, "s3", layout="yan", komur="sag")
    page = make(demo, out)
    assert 'class="clip scene lay-yan"' in section(page, "s2")
    assert 'class="clip scene lay-yan lay-yan-r"' in section(page, "s3")
    assert "#root .scene.lay-yan-r .card" in page


def test_unknown_layout_falls_back_to_kart(demo, out):
    lay(demo, "s2", layout="yok")
    assert 'class="clip scene"' in section(make(demo, out), "s2")


def test_layout_css_wins_over_world_css(demo, out):
    demo["world"] = "neon"
    lay(demo, "s2", layout="yan")
    lay(demo, "s3", layout="ust")
    page = make(demo, out)
    css = page[: page.index("</style>")]
    assert css.index("#root .scene.lay-yan") > css.index(".card { top: 610px")  # dünya kuralından sonra
    assert "#root .scene.lay-ust" in css


# ---------- Kömür ----------
def test_komur_motion_only_when_requested(demo, out):
    lay(demo, "s2", komur="sag")
    page = make(demo, out)
    assert "#root #komur" in page
    assert page.count('tl.to("#komur", {x:') == len(demo["scenes"]) - 1
    assert 'tl.set("#komur", {x:' in page


def pos(page, t):
    m = re.search(rf'tl\.(?:to|set)\("#komur", \{{x: (-?[\d.]+), scaleX: (-?[\d.]+), scaleY: ([\d.]+)[^}}]*\}}, {t:.2f}\)', page)
    assert m, t
    return tuple(float(v) for v in m.groups())


def test_komur_flip_and_defaults(demo, out):
    lay(demo, "s2", komur="sag")  # sağda: merkeze bakar (scaleX eksi)
    lay(demo, "s3", layout="yan")  # varsayılan sol
    lay(demo, "s4", layout="dev")  # varsayılan köşe
    page = make(demo, out)
    x, sx, sy = pos(page, scene(demo, "s2")["start"])
    assert sx < 0 and sy == 0.8
    assert pos(page, scene(demo, "s3")["start"])[1:] == (0.8, 0.8)
    assert pos(page, scene(demo, "s4")["start"])[2] == 0.5


def test_komur_gizli_slides_offscreen_and_back(demo, out):
    lay(demo, "s2", komur="gizli")
    lay(demo, "s3", komur="orta")
    page = make(demo, out)
    x = pos(page, scene(demo, "s2")["start"])[0]
    assert x < -480 or x > 1080
    assert pos(page, scene(demo, "s3")["start"])[0] == 300.0  # orta: merkez 540 - 240


def test_komur_buyuk_smaller_when_card_present(demo, out):
    lay(demo, "s2", komur="buyuk")  # kartlı sahne: kartı örtmesin
    lay(demo, "s1", layout="yakin", komur="buyuk")
    page = make(demo, out)
    assert pos(page, scene(demo, "s2")["start"])[2] == 1.15
    assert pos(page, scene(demo, "s1")["start"])[2] == 1.55


def test_komur_keeps_bob_blink_mouth(demo, out):
    lay(demo, "s2", komur="sol")
    page = make(demo, out)
    assert 'tl.to("#komur", {y: -12' in page and "#komur .lid" in page and '"#mouth"' in page


# ---------- fx ----------
def test_cam_only_for_itis_kayma(demo, out):
    assert 'id="cam"' not in make(demo, out)
    lay(demo, "s2", fx=["itis"])
    page = make(demo, out)
    assert page.count('id="cam"') == 1
    assert page.index('id="cam"') < page.index('id="sc-s1"') < page.index('class="clip sub')
    assert re.search(r'tl\.fromTo\("#cam", \{scale: 1, x: 0\}, \{scale: 1\.\d+', page)


def test_kayma_moves_cam_x(demo, out):
    lay(demo, "s2", fx=["kayma"])
    page = make(demo, out)
    assert re.search(r'tl\.fromTo\("#cam", \{scale: 1, x: 40\}, \{scale: 1, x: -40', page)


def test_parcacik_deterministic_and_seeded(demo, out):
    lay(demo, "s2", fx=["parcacik"])
    lay(demo, "s3", fx=["parcacik"])
    p1, p2 = make(demo, out), make(demo, out)
    assert p1 == p2
    assert "Math.random" not in p1 and "Date.now" not in p1
    a, b = section(p1, "s2"), section(p1, "s3")
    assert a.count('class="pt') == layouts.PARTICLES and b.count('class="pt') == layouts.PARTICLES
    assert re.findall(r'style="[^"]*"', a) != re.findall(r'style="[^"]*"', b)  # sahne id'sinden tohum
    assert "var(--accent" in a  # dünya renkleri
    assert "data-layout-allow-occlusion" in a
    assert '"#sc-s2 .pt"' in p1


def test_sarsinti_shakes_card(demo, out):
    lay(demo, "s2", fx=["sarsinti"])
    assert re.search(r'tl\.to\("#sc-s2 \.card", \{keyframes: \[\{x: -', make(demo, out))


def test_sarsinti_on_head_without_card(demo, out):
    lay(demo, "s2", layout="dev", fx=["sarsinti"])
    assert re.search(r'tl\.to\("#sc-s2 \.head", \{keyframes:', make(demo, out))


def test_vurgu_underline_sweep(demo, out):
    lay(demo, "s2", fx=["vurgu"])
    page = make(demo, out)
    h = section(page, "s2")
    assert '<em class="hlw">' in h and '<i class="hl"></i>' in h
    assert re.search(r'tl\.from\("#sc-s2 \.hl", \{scaleX: 0', page)


def test_only_first_two_fx_used(demo, out):
    lay(demo, "s2", fx=["itis", "vurgu", "parcacik"])
    assert "#sc-s2 .pt" not in make(demo, out)


# ---------- çıkışlar ----------
def test_exit_animations_before_scene_end(demo, out):
    page = make(demo, out)
    for s in demo["scenes"][:-1]:
        end = s["start"] + s["dur"] - 0.25
        assert f'tl.to("#sc-{s["id"]} .head", {{opacity: 0, y: -40, duration: 0.25, ease: "power2.in"}}, {end:.2f});' in page
    assert 'tl.to("#sc-s2 .card", {opacity: 0' in page
    last = demo["scenes"][-1]["id"]
    assert f'"#sc-{last} .head", {{opacity: 0' not in page  # son sahne kapanış karesi kalır


def test_exit_card_only_when_card(demo, out):
    lay(demo, "s2", layout="dev")
    assert '"#sc-s2 .card"' not in make(demo, out)


# ---------- vs ----------
def vs_scene(demo, sid="s2"):
    s = scene(demo, sid)
    s.update(visual="vs", a={"label": "MİT", "text": "Uzun istem daha iyi"},
             b={"label": "GERÇEK", "text": "Kısa ve net istem"})
    return s


def test_vs_visual_html_and_timeline(demo, out):
    s = vs_scene(demo)
    page = make(demo, out)
    h = section(page, "s2")
    assert 'class="card vs"' in h and 'class="vs-a"' in h and 'class="vs-b"' in h and 'class="vs-line"' in h
    assert "MİT" in h and "Kısa ve net istem" in h
    m = re.search(r'tl\.from\("#sc-s2 \.vs-b", \{[^}]*\}, ([\d.]+)\)', page)
    assert m and float(m.group(1)) > s["start"] + 0.5  # b sonradan gelir
    assert re.search(r'tl\.from\("#sc-s2 \.vs-line", \{scaleX: 0', page)


def test_vs_escapes_html(demo, out):
    s = vs_scene(demo)
    s["a"]["text"] = "<b>x</b>"
    assert "&lt;b&gt;x&lt;/b&gt;" in make(demo, out)


# ---------- deneme yapılandırması her dünyada kurulur ----------
@pytest.mark.parametrize("wid", list(worlds.WORLDS))
def test_every_world_builds_demo_engine(wid, out):
    cfg = json.loads((FIX / "anlatim_demo.json").read_text(encoding="utf-8"))
    cfg["world"] = wid
    page = make(cfg, out)
    for s in cfg["scenes"]:
        assert f'id="sc-{s["id"]}"' in page
    assert "Math.random" not in page and "Date.now" not in page


def test_demo_covers_every_option():
    cfg = json.loads((FIX / "anlatim_demo.json").read_text(encoding="utf-8"))
    sc = cfg["scenes"]
    assert {s.get("layout") for s in sc} >= set(layouts.LAYOUTS)
    assert {s.get("komur") for s in sc} >= set(layouts.KOMUR)
    assert {f for s in sc for f in s.get("fx", [])} >= set(layouts.FX)
    assert any(s["visual"] == "vs" for s in sc)
