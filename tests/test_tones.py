"""Duygu tonu (ElevenLabs v4 ses etiketleri), klişe filtresi, ses önizleme."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import tones  # noqa: E402
from check_scenes import validate_cliches, validate_tones  # noqa: E402


def sc(i, text="Merhaba dünya.", **kw):
    return {"id": f"s{i}", "head": ["A"], "text": text, **kw}


# ---------- tones.py ----------
def test_tones_table():
    assert tones.TONES == {
        "heyecanli": "excited", "merakli": "curious", "saskin": "surprised", "ciddi": "serious",
        "fisilti": "whispers", "alayci": "sarcastic", "gulerek": "laughing", "gizemli": "mysterious",
        "sakin": "calm",
    }
    assert set(tones.TONE_DESC) == set(tones.TONES)
    assert tones.DEFAULT_VOICE_SETTINGS == {"stability": 0.35, "similarity_boost": 0.75}


# ---------- check_scenes: ton ----------
def test_unknown_tone_is_error():
    errs, _ = validate_tones([sc(1, tone="yok"), sc(2, tone="ciddi")])
    assert len(errs) == 1 and "s1" in errs[0] and errs[0].startswith("HATA") and "yok" in errs[0]


def test_no_tone_warns():
    errs, warns = validate_tones([sc(i) for i in range(3)])
    assert errs == [] and warns == []  # a neutral reading is valid


def test_few_distinct_tones_warns_only_for_5_plus_scenes():
    five = [sc(i, tone="ciddi") for i in range(5)]
    _, warns = validate_tones(five)
    assert warns == []  # no artificial diversity quota
    _, warns = validate_tones([sc(i, tone="ciddi") for i in range(4)])
    assert warns == []
    ok = [sc(0, tone="ciddi"), sc(1, tone="merakli"), sc(2, tone="saskin"), sc(3), sc(4)]
    assert validate_tones(ok) == ([], [])


# ---------- check_scenes: klişe ----------
@pytest.mark.parametrize("phrase", [
    "Birincisi hızlı olmak", "İKİNCİSİ ucuz", "İlk olarak bak", "Son olarak sor", "Hadi gelin başlayalım",
    "Sonuç olarak iyi", "Unutmayın ki bu önemli", "Bir düşünün", "Derinlemesine inceleyelim",
    "İnanılmaz ama gerçek",
])
def test_cliche_is_error(phrase):
    errs = validate_cliches([sc(1, phrase)])
    assert len(errs) == 1 and errs[0].startswith("HATA") and "s1" in errs[0]
    assert "doğal" in errs[0]


def test_cliche_needs_word_boundary_and_clean_text_passes():
    assert validate_cliches([sc(1, "Birincisinin tadı farklı"), sc(2, "Tam o sırada kapı açıldı.")]) == []


def test_cliche_list_constant_has_all():
    import check_scenes
    for p in ("birincisi", "ilk olarak", "hadi gelin", "derinlemesine", "kemerlerinizi bağlayın"):
        assert p in check_scenes.CLICHES
