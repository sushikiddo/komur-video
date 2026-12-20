"""
tests/test_app_core.py - app/core.py için birim testleri (TDD Adım 1 - RED aşaması).
"""

from pathlib import Path
import json
import sys
import pytest

# Proje kökünü sys.path'e ekle
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core import (
    FIXED_KEYS,
    apply_fixed,
    auditor_prompt,
    diff_scenes,
    next_number,
    parse_check,
    previous_videos,
    repair_prompt,
    sync_say,
    writer_prompt,
)


def test_next_number_uses_max_of_sources(tmp_path):
    """out_dir'de 01-a.mp4, 04-b.mp4; git_log 'x Video 05: y'; current_slug '03-c' -> 6."""
    (tmp_path / "01-a.mp4").touch()
    (tmp_path / "04-b.mp4").touch()
    git_log = "x Video 05: y"
    current_slug = "03-c"
    assert next_number(tmp_path, git_log, current_slug) == 6


def test_next_number_without_out_dir(tmp_path):
    """next_number(None, 'a Video 02: b', '02-x') == 3; olmayan yol da aynı sonucu verir."""
    assert next_number(None, "a Video 02: b", "02-x") == 3
    non_existent = tmp_path / "olmayan_klasor"
    assert next_number(non_existent, "a Video 02: b", "02-x") == 3


def test_apply_fixed_overrides_gemini_values():
    """Kanal görünümü korunurken geçersiz ses ayarları yerel varsayılana taşınır."""
    assert FIXED_KEYS == ("cover_at", "gap")

    draft = {
        "engine": "gemini-engine",
        "voice": "X",
        "model": "wrong-model",
        "cover_at": 99.0,
        "max_pause": 99.0,
        "gap": 99.0,
        "title": "Yeni Başlık",
        "slug": "06-yeni-slug",
        "scenes": [{"id": "s1", "text": "yeni"}],
    }
    committed = {
        "engine": "elevenlabs",
        "voice": "komur_v2",
        "model": "eleven_multilingual_v2",
        "cover_at": 3.0,
        "max_pause": 0.4,
        "gap": 0.25,
        "title": "Eski Başlık",
        "slug": "05-eski-slug",
        "scenes": [{"id": "s0", "text": "eski"}],
    }
    result = apply_fixed(draft, committed)
    for key in FIXED_KEYS:
        assert result[key] == committed[key]
    assert (result["engine"], result["model"], result["voice"]) == ("voicestudio", "omnivoice-q8", "Eric")
    assert result["title"] == "Yeni Başlık"
    assert result["slug"] == "06-yeni-slug"
    assert result["scenes"] == [{"id": "s1", "text": "yeni"}]


def test_sync_say():
    """text='a', say='b' -> say == 'a'."""
    draft = {
        "scenes": [
            {"id": "s1", "head": ["H1"], "text": "a", "say": "b"},
            {"id": "s2", "head": ["H2"], "text": "ikinci metin"},
        ]
    }
    result = sync_say(draft)
    assert result["scenes"][0]["say"] == "a"
    assert result["scenes"][1]["say"] == "ikinci metin"


def test_diff_scenes_reports_changed_text_and_removed_scene():
    """diff_scenes: değişen alanları ve silinen sahneleri raporlar."""
    old = {
        "scenes": [
            {"id": "s1", "head": ["H1"], "text": "eski metin"},
            {"id": "s2", "head": ["H2"], "text": "silinecek metin"},
        ]
    }
    new = {
        "scenes": [
            {"id": "s1", "head": ["H1"], "text": "yeni metin"},
        ]
    }
    diffs = diff_scenes(old, new)
    assert isinstance(diffs, list)

    text_diff = next((d for d in diffs if d.get("scene") == "s1" and d.get("field") == "text"), None)
    assert text_diff is not None
    assert text_diff["old"] == "eski metin"
    assert text_diff["new"] == "yeni metin"
    assert text_diff["why"] == ""

    removed_diff = next((d for d in diffs if d.get("scene") == "s2" and d.get("field") == "sahne"), None)
    assert removed_diff is not None
    assert removed_diff["why"] == ""


def test_parse_check():
    """'HATA: [x] a\\nUYARI: [y] b\\n1 hata, 1 uyarı', 1 -> ok False, 1 hata, 1 uyarı."""
    output = "HATA: [x] a\nUYARI: [y] b\n1 hata, 1 uyarı"
    res = parse_check(output, 1)
    assert res["ok"] is False
    assert res["errors"] == ["HATA: [x] a"]
    assert res["warnings"] == ["UYARI: [y] b"]

    clean_out = "0 hata, 0 uyarı"
    clean_res = parse_check(clean_out, 0)
    assert clean_res["ok"] is True
    assert clean_res["errors"] == []
    assert clean_res["warnings"] == []


def test_writer_prompt_fills_placeholders():
    """writer_prompt, auditor_prompt ve repair_prompt yer tutucularını doldurur."""
    template = "Fikir: {idea}\nNo: {nn}\nÖncekiler:\n{previous}"
    out = writer_prompt(
        idea="Kömürün Yeni Macerası",
        nn=6,
        previous=["04-dorduncu-video", "05-besinci-video"],
        template=template,
    )
    assert "{idea}" not in out
    assert "{nn}" not in out
    assert "{previous}" not in out
    assert "Kömürün Yeni Macerası" in out
    assert "6" in out
    assert "04-dorduncu-video" in out

    auditor_tpl = "Uyarılar:\n{warnings}"
    out_aud = auditor_prompt(["UYARI: [s1] kesin ifade"], auditor_tpl)
    assert "{warnings}" not in out_aud
    assert "UYARI: [s1] kesin ifade" in out_aud

    repair_tpl = "Hatalar:\n{errors}"
    out_rep = repair_prompt(["HATA: [s1] text alanı boş"], repair_tpl)
    assert "{errors}" not in out_rep
    assert "HATA: [s1] text alanı boş" in out_rep


def test_previous_videos(tmp_path):
    """previous_videos: out_dir mp4 dosyaları ve git_log'dan önceki başlıkları toplar."""
    (tmp_path / "01-ilk.mp4").touch()
    (tmp_path / "02-ikinci.mp4").touch()
    git_log = "commit 1\nVideo 03: Üçüncü Video\ncommit 2\nVideo 04: Dördüncü Video"
    prev = previous_videos(tmp_path, git_log)
    assert isinstance(prev, list)
    assert any("01-ilk" in p for p in prev)
    assert any("02-ikinci" in p for p in prev)
    assert any("03" in p or "Üçüncü" in p for p in prev)

    prev_none = previous_videos(None, git_log)
    assert isinstance(prev_none, list)


def test_sync_say_trims_stale_cues_to_items():
    draft = {"scenes": [{"id": "l", "visual": "list", "text": "a", "items": ["x"], "cues": ["x", "y", "z"]}]}
    assert sync_say(draft)["scenes"][0]["cues"] == ["x"]


def _sc(world=None):
    d = {"title": "t", "slug": "x", "scenes": []}
    if world:
        d["world"] = world
    return json.dumps(d)


def test_recent_worlds_last_ten_unique_nn():
    from app.core import recent_worlds
    entries = [(f"Video {n:02d}: başlık", _sc(w)) for n, w in
               [(12, "neon"), (11, "uzay"), (11, "eski"), (10, "defter")] + [(n, f"w{n}") for n in range(9, 0, -1)]]
    got = recent_worlds(entries, n=10)
    assert got[:3] == ["neon", "uzay", "defter"]  # 11'in eski kaydı sayılmaz
    assert len(got) == 10 and "w2" not in got


def test_recent_worlds_missing_world_is_gece():
    from app.core import recent_worlds
    assert recent_worlds([("Video 05: x", _sc()), ("app: başka iş", _sc("neon")), ("Video 04: y", None)]) == ["gece"]


def test_recent_worlds_excludes_current_nn():
    from app.core import recent_worlds
    assert recent_worlds([("Video 06: x", _sc("neon")), ("Video 05: y", _sc("uzay"))], exclude_nn=6) == ["uzay"]


def test_writer_prompt_lists_allowed_worlds():
    out = writer_prompt("fikir", 6, [], "Dünyalar: {worlds}", worlds=[("terminal", "siyah ekran"), ("defter", "kareli")])
    assert "terminal: siyah ekran" in out and "defter: kareli" in out and "{worlds}" not in out


def test_recent_worlds_treats_non_string_world_as_gece():
    from app import core
    assert core.recent_worlds([("Video 03: x", '{"world": ["neon"]}')]) == ["gece"]


def test_eric_preset_survives_repair_and_save_without_old_take():
    from app.core import apply_fixed, prepare_story
    committed = dict(engine="elevenlabs", model="eleven_v4", voice="older", voice_settings={"speed": 1.1})
    draft = dict(scenes=[], voice="older", voice_take="old-take")
    story = prepare_story(draft, committed, "Bir mesaj")
    assert (story["engine"], story["model"], story["voice"]) == ("voicestudio", "omnivoice-q8", "Eric")
    assert "voice_settings" not in story
    assert "voice_take" not in story
    assert apply_fixed(story, committed) == story
    assert draft["voice_take"] == "old-take"

def test_preserves_local_voice_and_migrates_known_older_voice():
    local = dict(engine="voicestudio", model="omnivoice-q8", voice="Selin", voice_take="good")
    assert apply_fixed(local, {"voice": "Alp"}) == local
    archived = dict(engine="elevenlabs", model="eleven_v4", voice="cjVigY5qzO86Huf0OWal", voice_take="old")
    assert apply_fixed(archived, {}) == dict(engine="voicestudio", model="omnivoice-q8", voice="Eric")

def test_new_scenario_uses_explicit_voice_instead_of_writer_choice():
    from app.core import prepare_story
    story = prepare_story({"voice": "George", "voice_take": "writer-take"}, {}, "Yeni fikir", voice="Ece")
    assert story["voice"] == "Ece"
    assert "voice_take" not in story
