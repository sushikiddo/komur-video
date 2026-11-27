"""check_scenes.py: layout / komur / fx / vs denetimi (anlatım çeşitliliği)."""

import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from check_scenes import check_scenes_file, validate_variety  # noqa: E402


def _s(i, **kw):
    d = {"id": f"s{i}", "head": ["A", "B"], "text": f"Metin {i}.", "visual": "none"}
    d.update(kw)
    return d


def test_bilinmeyen_layout_komur_fx_hata():
    err, _ = validate_variety([_s(1, layout="yok"), _s(2, komur="uzayda"), _s(3, fx=["itis", "patlama"])])
    assert sum("layout" in e for e in err) == 1
    assert sum("komur" in e for e in err) == 1
    assert sum("patlama" in e for e in err) == 1
    assert all(e.startswith("HATA:") for e in err)


def test_ikiden_fazla_fx_hata():
    err, _ = validate_variety([_s(1, fx=["itis", "kayma", "vurgu"])])
    assert any("en fazla 2" in e for e in err)


def test_fx_liste_degil_hata():
    err, _ = validate_variety([_s(1, fx="itis")])
    assert any("liste" in e for e in err)


def test_vs_alanlari_eksik_hata():
    ok = {"label": "MİT", "text": "x"}
    err, _ = validate_variety([_s(1, visual="vs", a=ok)])
    assert any("[s1]" in e and "'b'" in e for e in err)
    err, _ = validate_variety([_s(1, visual="vs", a=ok, b={"label": "", "text": "y"})])
    assert any("[s1]" in e and "'b'" in e and "label" in e for e in err)
    err, _ = validate_variety([_s(1, visual="vs", a=ok, b=ok, fx=["itis"])])
    assert not err


def test_ust_uste_uc_ayni_duzen_uyari():
    sc = [_s(1, layout="yan", fx=["itis"]), _s(2, layout="yan"), _s(3, layout="yan"), _s(4, layout="dev")]
    _, warn = validate_variety(sc)
    assert any("üst üste" in w and w.startswith("UYARI:") for w in warn)


def test_iki_ayni_duzen_uyari_degil():
    sc = [_s(1, layout="yan", fx=["itis"]), _s(2, layout="yan"), _s(3, layout="dev")]
    _, warn = validate_variety(sc)
    assert not any("üst üste" in w for w in warn)


def test_tum_sahneler_ayni_duzen_uyari():
    _, warn = validate_variety([_s(i, layout="yan", fx=["itis"]) for i in range(1, 3)])
    assert any("tüm sahneler" in w.lower() for w in warn)
    # düzen alanı yok = hepsi varsayılan düzen: aynı sayılır
    _, warn = validate_variety([_s(1, visual="meter", fx=["itis"]), _s(2, visual="meter")])
    assert any("tüm sahneler" in w.lower() for w in warn)


def test_tek_sahne_icin_ayni_duzen_uyarisi_yok():
    _, warn = validate_variety([_s(1, fx=["itis"])])
    assert not any("tüm sahneler" in w.lower() for w in warn)


def test_hic_fx_yok_uyari():
    _, warn = validate_variety([_s(1, layout="yan"), _s(2, layout="dev")])
    assert any("fx" in w for w in warn)
    _, warn = validate_variety([_s(1, layout="yan", fx=["vurgu"]), _s(2, layout="dev")])
    assert not any("fx" in w for w in warn)


def test_cesitlilik_dosya_duzeyinde(tmp_path, capsys):
    p = tmp_path / "scenes.json"
    p.write_text(json.dumps({"title": "t", "slug": "01-x", "scenes": [_s(1, layout="yok")]}), encoding="utf-8")
    assert check_scenes_file(p) == 1
    assert "layout" in capsys.readouterr().out
