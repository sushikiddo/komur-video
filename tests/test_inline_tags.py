"""Satır içi ses etiketleri ([sighs]), doğal duraklamalar (tighten_pauses planı)."""

from __future__ import annotations

import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import build  # noqa: E402
import check_scenes  # noqa: E402
import tones  # noqa: E402


def sc(text, **kw):
    return {"id": "s1", "head": ["A"], "text": text, **kw}


# ---- tones.strip_tags / allowed ----

def test_strip_tags_removes_and_collapses():
    assert tones.strip_tags("[sighs] Saatlerce uğraştım… [excited] ve bir baktım!") == \
        "Saatlerce uğraştım… ve bir baktım!"
    assert tones.strip_tags("Tamam [gasps]! Bitti") == "Tamam! Bitti"
    assert tones.strip_tags("Düz metin.") == "Düz metin."


def test_inline_tags_allowed_set():
    for t in tones.TONES.values():
        assert t in tones.INLINE_TAGS
    for r in ("laughs", "chuckles", "sighs", "gasps", "exhales", "gulps", "pause"):
        assert r in tones.REACTIONS and r in tones.INLINE_TAGS


# ---- build: spoken / display ----

def test_display_words_ignore_tags():
    assert build.display_words("[sighs] Vay be… [excited] oldu!") == ["Vay", "be…", "oldu!"]


def test_chunks_ignore_tags():
    assert build.chunks("[sighs] Vay be [gasps] oldu") == ["Vay be oldu"]


def test_spoken_keeps_inline_tags_for_eleven_only():
    cfg = {"scenes": [sc("[sighs] Vay be… [excited] oldu!", say="[sighs] Vay be… [excited] oldu!")]}
    assert build.spoken_scenes(cfg, eleven=True) == ["[sighs] Vay be… [excited] oldu!"]
    assert build.spoken_scenes(cfg, eleven=False) == ["Vay be… oldu!"]


def test_tone_prefix_skipped_when_text_starts_with_tag():
    cfg = {"scenes": [sc("[sighs] Eh işte.", tone="heyecanli"), sc("Eh işte.", tone="heyecanli")]}
    out = build.spoken_scenes(cfg, eleven=True)
    assert out[0] == "[sighs] Eh işte."
    assert out[1] == "[excited] Eh işte."


# ---- check_scenes ----

def test_unknown_inline_tag_is_error_naming_tag_and_list():
    errors, _ = check_scenes.validate_inline_tags([sc("[yelling] Merhaba")])
    assert len(errors) == 1 and "yelling" in errors[0] and "sighs" in errors[0]


def test_known_tags_ok_and_more_than_three_warns():
    assert check_scenes.validate_inline_tags([sc("[sighs] A [excited] b [gasps] c")]) == ([], [])
    errors, warnings = check_scenes.validate_inline_tags([sc("[sighs] A [excited] b [gasps] c [laughs] d")])
    assert errors == [] and len(warnings) == 1 and "4" in warnings[0]


def test_text_checks_ignore_tags():
    assert check_scenes.validate_cliches([sc("hadi [sighs] gelin birlikte bakalım")])
    _, w = check_scenes.validate_scenes([sc("[pause] Tamam 1. adım")])
    assert any("sıra sayısı" in x for x in w)


def test_full_file_flags_unknown_tag(tmp_path):
    p = tmp_path / "scenes.json"
    p.write_text(json.dumps({"slug": "99-x", "title": "T", "scenes": [sc("[bogus] Merhaba")]}), encoding="utf-8")
    assert check_scenes.check_scenes_file(p, [], False, []) == 1


# ---- pauses plan ----

def w(word, s, e):
    return {"w": word, "s": s, "e": e}


def test_default_pause_constants():
    assert build.MAX_PAUSE == 0.65 and build.MAX_PAUSE_DRAMATIC == 1.2


def test_pause_plan_general_limit():
    words = [w("a", 0, 1), w("b", 1.5, 2), w("c", 3.0, 4)]  # boşluk 0.5 ve 1.0
    cuts = build.plan_pause_cuts(words, 0.65)
    assert len(cuts) == 1
    cs, ce = cuts[0]
    assert abs((cs - 2) - 0.325) < 1e-9 and abs((3.0 - ce) - 0.325) < 1e-9


def test_pause_plan_keeps_dramatic_after_ellipsis_question_exclaim():
    for punct in ("…", "...", "?", "!"):
        assert build.plan_pause_cuts([w("a" + punct, 0, 1), w("b", 2.1, 3)], 0.65) == []  # 1.1 s: dokunma
        (cs, ce), = build.plan_pause_cuts([w("a" + punct, 0, 1), w("b", 2.8, 3)], 0.65)  # 1.8 s
        assert abs((ce - cs) - 0.6) < 1e-9  # kalan boşluk 1.2


def test_pause_plan_period_uses_general_limit_and_override():
    words = [w("a.", 0, 1), w("b", 2.0, 3)]
    assert len(build.plan_pause_cuts(words, 0.65)) == 1
    assert build.plan_pause_cuts(words, 1.5) == []


# ---- istemler: izinli satır içi etiketler tek kaynaktan ----

def test_prompts_fill_inline_tags_placeholder():
    from app import core
    tpl_dir = PROJECT_ROOT / "app" / "prompts"
    allowed = ", ".join(f"[{t}]" for t in tones.INLINE_TAGS)
    w = core.writer_prompt("fikir", 12, [], (tpl_dir / "writer.txt").read_text(encoding="utf-8"))
    a = core.auditor_prompt([], (tpl_dir / "auditor.txt").read_text(encoding="utf-8"))
    r = core.repair_prompt([], (tpl_dir / "repair.txt").read_text(encoding="utf-8"))
    for name, out in (("writer", w), ("auditor", a), ("repair", r)):
        assert allowed in out, name
        assert "{tags}" not in out, name
    assert "Vay be" in w and "[sighs]" in w  # konuşma dili ve etiket yönergesi
