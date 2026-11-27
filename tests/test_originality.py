"""Konu özgünlüğü uyarısı, yazar istemi yer tutucuları ({cliches}, {tones}), ton/önizleme uçları."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import check_scenes  # noqa: E402
import tones  # noqa: E402
from app import core  # noqa: E402

PROMPTS = PROJECT_ROOT / "app" / "prompts"


# ---------- similar_titles ----------
def test_similar_titles_finds_near_duplicate():
    prev = ["Claude Code ile Kota Nasıl Kurtarılır", "Yapay Zekâ Hakkında 3 Yanlış"]
    assert core.similar_titles("Claude Code Kotası Nasıl Kurtarılır", prev) == [prev[0]]  # 4/6 ortak
    assert core.similar_titles("Claude Code ile Hata Ayıklama Sırrı", prev) == []
    assert core.similar_titles("Claude Code ile Kota Nasıl Kurtarılır?", prev) == [prev[0]]


def test_similar_titles_ignores_short_words_digits_case():
    prev = ["Kömür 3 Şeyi Bil"]
    # kısa sözcükler (<=2) ve rakamlar atılır; geriye "kömür", "şeyi", "bil"
    assert core.similar_titles("KÖMÜR ŞEYİ BİL 5 de", prev) == prev
    assert core.similar_titles("Tamamen başka konu", prev) == []


def test_similar_titles_empty_inputs():
    assert core.similar_titles("", ["a b c"]) == []
    assert core.similar_titles("Bir başlık burada", []) == []
    assert core.similar_titles("12 de ve", ["12 de ve"]) == []  # içerik sözcüğü yok


def test_similar_titles_threshold():
    prev = ["alfa beta gama delta"]
    assert core.similar_titles("alfa beta kappa lambda", prev, threshold=0.5) == []  # 2/6
    assert core.similar_titles("alfa beta gama kappa", prev, threshold=0.5) == prev  # 3/5


def test_recent_titles_from_commits():
    entries = [
        ("Video 10: x", json.dumps({"title": "Onur Ezgi'yi Çok Seviyor"})),
        ("Video 09: y", json.dumps({"title": "Üç Yanlış"})),
        ("Video 08: z", json.dumps({"slug": "08-z"})),  # başlık yok: atlanır
        ("başka commit", None),
    ]
    assert core.recent_titles(entries, 10) == ["Onur Ezgi'yi Çok Seviyor", "Üç Yanlış"]
    assert core.recent_titles(entries, 10, exclude_nn=10) == ["Üç Yanlış"]


# ---------- yazar istemi ----------
def test_writer_prompt_fills_cliches_and_tones():
    out = core.writer_prompt("fikir", 3, [], "K: {cliches}\nT: {tones}")
    for p in check_scenes.CLICHES:
        assert p in out
    for tid, desc in tones.TONE_DESC.items():
        assert f"{tid}: {desc}" in out
    assert "{cliches}" not in out and "{tones}" not in out


def test_writer_template_has_story_rules():
    t = (PROMPTS / "writer.txt").read_text(encoding="utf-8")
    assert "{cliches}" in t and "{tones}" in t
    assert "tone" in t and "hikâye" in t.lower()
    assert "{previous}" in t


def test_auditor_and_repair_know_tone_and_cliches():
    for name in ("auditor.txt", "repair.txt"):
        t = (PROMPTS / name).read_text(encoding="utf-8")
        assert "tone" in t, name
    assert "klişe" in (PROMPTS / "repair.txt").read_text(encoding="utf-8").lower()
    assert "{tones}" in (PROMPTS / "auditor.txt").read_text(encoding="utf-8")
    assert "{tones}" in (PROMPTS / "repair.txt").read_text(encoding="utf-8")


def test_repair_and_auditor_prompts_fill_tones():
    assert tones.TONES and "heyecanli" in core.repair_prompt(["HATA: x"], "{errors} {tones}")
    assert "heyecanli" in core.auditor_prompt([], "{warnings} {tones}")


def test_styles_do_not_ask_for_ordinal_lists():
    import styles
    for s in styles.STYLES.values():
        assert "birincisi" not in s.guide.lower() and "ikincisi" not in s.guide.lower(), s.id
