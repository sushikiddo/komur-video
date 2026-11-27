"""Denetim: kökteki music/sfx alanları; istemler ve arayüz müzik alanını bilir."""

from __future__ import annotations

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from check_scenes import validate_music  # noqa: E402

PROMPTS = PROJECT_ROOT / "app" / "prompts"


def test_no_music_is_warning_not_error():
    errors, warnings = validate_music({})
    assert errors == [] and any("müzik yok" in w and w.startswith("UYARI") for w in warnings)


def test_valid_music_is_clean():
    assert validate_music({"music": {"mood": "warm hopeful piano"}}) == ([], [])
    assert validate_music({"music": {"mood": "x", "volume_db": -18, "id": "a", "name": "n"}}) == ([], [])


def test_bad_music_is_error():
    for bad in ({"music": {}}, {"music": {"mood": "  "}}, {"music": {"mood": 5}}, {"music": "calm"}):
        errors, _ = validate_music(bad)
        assert errors and errors[0].startswith("HATA"), bad
    errors, _ = validate_music({"music": {"mood": "x", "volume_db": "loud"}})
    assert errors and "volume_db" in errors[0]


def test_sfx_flags_must_be_bool():
    assert validate_music({"music": {"mood": "x"}, "sfx": False, "scenes": [{"sfx": False}]})[0] == []
    errors, _ = validate_music({"music": {"mood": "x"}, "sfx": "yes"})
    assert errors and "sfx" in errors[0]


def test_prompts_know_music():
    for name in ("writer.txt", "auditor.txt", "repair.txt"):
        assert "music" in (PROMPTS / name).read_text(encoding="utf-8"), name


def test_review_screen_has_editable_music_field():
    html = (PROJECT_ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")
    assert '/static/studio.js' in html
    html += (PROJECT_ROOT / 'app/static/studio.js').read_text(encoding='utf-8')
    assert 'id="musicField"' in html and "renderMusic" in html and "draft.music" in html
