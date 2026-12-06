"""Başlık-kart dikey akışı (3 satırlı başlık + vs/chain) ve lay-dev altyazı sınırı testleri."""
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

FIX = PROJECT_ROOT / "tests" / "fixtures"


@pytest.fixture
def out(tmp_path, monkeypatch):
    (tmp_path / ".build").mkdir()
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build, "TMP", tmp_path / ".build")
    return tmp_path


def _make(cfg, out):
    build.build_html(copy.deepcopy(cfg), cfg["total"])
    return (out / "index.html").read_text(encoding="utf-8")


def _section(page, sid):
    m = re.search(rf'<section id="sc-{sid}".*?</section>', page, re.S)
    assert m, sid
    return m.group(0)


def _css(page):
    return page[: page.index("</style>")]


def _rule_body(css, selector):
    for sel, body in re.findall(r"([^{}]+)\{([^}]*)\}", css):
        if selector in [part.strip() for part in sel.split(",")]:
            return body
    return None


def _base_cfg(scene):
    return {
        "title": "Yerleşim testi",
        "slug": "99-yerlesim",
        "world": "gece",
        "total": 6.0,
        "scenes": [scene],
    }


def _three_line_vs_scene(*, with_support=False, head=None):
    scene = {
        "id": "s1",
        "head": head or ["İLK SATIR BURADA", "İKİNCİ VE ÜÇÜNCÜ SATIRA TAŞAN ÇOK UZUN BAŞLIK"],
        "visual": "vs",
        "a": {"label": "ÖNCE", "text": "Kumaş şapka"},
        "b": {"label": "SONRA", "text": "Çelik miğfer"},
        "text": "Önce kumaş şapka vardı, sonra çelik miğfer geldi.",
        "say": "Önce kumaş şapka vardı, sonra çelik miğfer geldi.",
        "start": 0.0,
        "dur": 6.0,
        "speech": 5.0,
    }
    if with_support:
        scene["support"] = {
            "kind": "image",
            "presentation": "scene",
            "src": "assets/support/bg.jpg",
            "alt": "Arka plan",
            "credit": "Arşiv",
        }
    return scene


def _three_line_chain_scene(*, with_support=False, head=None):
    scene = {
        "id": "s1",
        "head": head or ["ZİNCİRİN BAŞLANGICI", "ÜÇÜNCÜ SATIRA TAŞAN ÇOK UZUN SONUÇ BAŞLIĞI"],
        "visual": "chain",
        "steps": ["İlaç sıkıldı", "Kertenkeleler etkilendi", "Kediler azaldı", "Sıçanlar çoğaldı"],
        "text": "İlaç sıkıldı, kertenkeleler etkilendi, kediler azaldı, sıçanlar çoğaldı.",
        "say": "İlaç sıkıldı, kertenkeleler etkilendi, kediler azaldı, sıçanlar çoğaldı.",
        "start": 0.0,
        "dur": 6.0,
        "speech": 5.0,
    }
    if with_support:
        scene["support"] = {
            "kind": "image",
            "presentation": "scene",
            "src": "assets/support/bg.jpg",
            "alt": "Arka plan",
            "credit": "Arşiv",
        }
    return scene


@pytest.mark.parametrize("with_support", [False, True])
@pytest.mark.parametrize("head", [
    ["İLK SATIR", "İKİNCİ VE ÜÇÜNCÜ SATIRA TAŞAN ÇOK UZUN BAŞLIK"],
    ["BİRİNCİ SATIR", "İKİNCİ SATIR", "ÜÇÜNCÜ SATIR"],
])
def test_three_line_head_and_vs_card_share_vertical_flow(out, with_support, head):
    page = _make(_base_cfg(_three_line_vs_scene(with_support=with_support, head=head)), out)
    sec = _section(page, "s1")
    css = _css(page)

    assert '<div class="col head-flow"' in sec
    assert sec.index('<div class="col head-flow"') < sec.index('<h1 class="head"') < sec.index('<div class="card vs"')
    if len(head) == 3:
        assert "ÜÇÜNCÜ SATIR" in sec

    if with_support:
        assert "keep-card" in sec
        col_rule = _rule_body(css, "#root.story-film .scene.with-support.keep-card .col")
        head_rule = _rule_body(css, "#root.story-film .scene.with-support.keep-card .col > .head")
        card_rule = _rule_body(css, "#root.story-film .scene.with-support.keep-card .col > .card")
        assert col_rule and "display: flex" in col_rule and "flex-direction: column" in col_rule
        assert head_rule and "position: relative" in head_rule
        assert card_rule and "position: relative" in card_rule and "top: 430px" not in card_rule
    else:
        col_rule = _rule_body(css, "#root .scene .col.head-flow")
        card_rule = _rule_body(css, "#root .scene .col.head-flow > .card")
        assert col_rule and "display: flex" in col_rule and "flex-direction: column" in col_rule
        assert card_rule and "position: relative" in card_rule and "top: 0" in card_rule


@pytest.mark.parametrize("with_support", [False, True])
@pytest.mark.parametrize("head", [
    ["ZİNCİRİN BAŞLANGICI", "ÜÇÜNCÜ SATIRA TAŞAN ÇOK UZUN SONUÇ BAŞLIĞI"],
    ["BİRİNCİ", "İKİNCİ", "ÜÇÜNCÜ"],
])
def test_three_line_head_and_chain_card_share_vertical_flow(out, with_support, head):
    page = _make(_base_cfg(_three_line_chain_scene(with_support=with_support, head=head)), out)
    sec = _section(page, "s1")
    css = _css(page)

    assert '<div class="col head-flow"' in sec
    assert sec.index('<div class="col head-flow"') < sec.index('<h1 class="head"') < sec.index('<div class="card chain"')
    if len(head) == 3:
        assert "ÜÇÜNCÜ" in sec

    if with_support:
        assert "keep-card" in sec
        col_rule = _rule_body(css, "#root.story-film .scene.with-support.keep-card .col")
        card_rule = _rule_body(css, "#root.story-film .scene.with-support.keep-card .col > .card")
        assert col_rule and "display: flex" in col_rule and "flex-direction: column" in col_rule
        assert card_rule and "position: relative" in card_rule and "top: 430px" not in card_rule
    else:
        col_rule = _rule_body(css, "#root .scene .col.head-flow")
        card_rule = _rule_body(css, "#root .scene .col.head-flow > .card")
        assert col_rule and "display: flex" in col_rule and "flex-direction: column" in col_rule
        assert card_rule and "position: relative" in card_rule and "top: 0" in card_rule


def test_dev_layout_box_stays_above_subtitle_area_in_normal_and_story_film(out):
    cfg = {
        "title": "Dev kapanış testi",
        "slug": "99-dev",
        "world": "gece",
        "total": 10.0,
        "scenes": [
            {
                "id": "s1",
                "head": ["BİRİNCİ", "SAHNE"],
                "visual": "none",
                "text": "İlk sahnede destek görseli var.",
                "say": "İlk sahnede destek görseli var.",
                "start": 0.0,
                "dur": 5.0,
                "speech": 4.0,
                "support": {
                    "kind": "image",
                    "presentation": "scene",
                    "src": "assets/support/bg.jpg",
                    "alt": "Görsel",
                    "credit": "Arşiv",
                },
            },
            {
                "id": "s2",
                "layout": "dev",
                "head": [
                    "BÜYÜK KAPANIŞ BAŞLIĞI ÇOK UZUN BİR CÜMLE OLARAK",
                    "ALTYAZI KUTUSUNUN ÜSTÜNE ASLA BİNMESİN DİYE KÜÇÜLÜR",
                ],
                "visual": "none",
                "text": "Büyük kapanış cümlesi burada altyazıyla birlikte okunur.",
                "say": "Büyük kapanış cümlesi burada altyazıyla birlikte okunur.",
                "start": 5.0,
                "dur": 5.0,
                "speech": 4.0,
            },
        ],
    }
    page = _make(cfg, out)
    css = _css(page)

    sub_top_story = int(re.search(r"top:\s*(\d+)px", _rule_body(css, "#root.story-film .sub")).group(1))
    sub_top_base = int(re.search(r"top:\s*(\d+)px", _rule_body(css, ".sub")).group(1))

    for sel in ("#root .scene.lay-dev .col", "#root.story-film .scene.lay-dev .col"):
        body = _rule_body(css, sel)
        assert body is not None, sel
        top = int(re.search(r"top:\s*(\d+)px", body).group(1))
        height = int(re.search(r"(?<![-\w])height:\s*(\d+)px", body).group(1))
        assert not re.search(r"overflow(?:-y)?:\s*(hidden|clip)", body)
        assert (top, height) == (150, 870)
        assert top + height < sub_top_story
        assert top + height < sub_top_base


def test_dev_fit_measures_the_heading_before_timeline_setup(out):
    scene = _three_line_vs_scene(head=["KARANLIKTA GÖRMEK İÇİN", "YANINA BAK"])
    scene.update(layout="dev", visual="none")
    page = _make(_base_cfg(scene), out)
    script = page.split("<script>", 1)[1]
    assert script.index("head.offsetHeight") < script.index("gsap.timeline")
    assert "col.scrollHeight" not in script
    assert "getBoundingClientRect" not in script
