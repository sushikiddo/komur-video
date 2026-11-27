"""Ses efektleri: sahne zamanlarından deterministik olay listesi (saf fonksiyon) ve zaman yardımcıları."""

from __future__ import annotations

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import layouts  # noqa: E402
import sfx  # noqa: E402


def sc(i, start, speech=3.0, **kw):
    return {"id": f"s{i}", "start": start, "dur": speech + 0.5, "speech": speech, "visual": "none", **kw}


def test_shake_and_vs_times_match_scene_js_formulas():
    s = {"visual": "lie", "start": 10.0, "speech": 4.0, "layout": "kart"}
    assert layouts.shake_time(s) == 10.0 + 4.0 * 0.72 + 0.3
    s = {"visual": "models", "start": 2.0, "speech": 4.0}
    assert round(layouts.shake_time(s), 3) == round(2.0 + 4.0 * 0.42 - 0.3 + 0.5, 3)
    assert layouts.shake_time({"visual": "none", "start": 5.0, "speech": 3.0}) == 5.6  # kartsız: başlık
    assert layouts.vs_b_time({"start": 1.0, "speech": 4.0}) == 3.0


def test_no_music_no_sfx_flag_means_no_events():
    assert sfx.events({"scenes": [sc(1, 0.0), sc(2, 4.0)]}) == []


def test_music_enables_sfx_and_rules():
    cfg = {"music": {"mood": "x"}, "scenes": [sc(1, 0.0), sc(2, 4.0), sc(3, 8.0)]}
    ev = sfx.events(cfg)
    assert ev[0] == ("pop.mp3", sfx.FIRST_AT, sfx.GAIN_DB["pop.mp3"])
    assert ("whoosh-short.mp3", 4.0, sfx.GAIN_DB["whoosh-short.mp3"]) in ev
    assert ("whoosh-short.mp3", 8.0, sfx.GAIN_DB["whoosh-short.mp3"]) in ev
    assert ev[-1][0] == "chime.mp3" and ev[-1][1] == 8.0 + sfx.CHIME_DELAY
    assert [e[1] for e in ev] == sorted(e[1] for e in ev)


def test_sfx_true_without_music_and_false_switches_off():
    scenes = [sc(1, 0.0), sc(2, 4.0)]
    assert sfx.events({"sfx": True, "scenes": scenes})
    assert sfx.events({"sfx": False, "music": {"mood": "x"}, "scenes": scenes}) == []


def test_fx_rules_and_scene_opt_out():
    cfg = {"sfx": True, "scenes": [
        sc(1, 0.0), sc(2, 4.0, fx=["sarsinti", "parcacik"]), sc(3, 8.0, sfx=False, fx=["parcacik"]), sc(4, 12.0)]}
    names = [(f, round(t, 3)) for f, t, _ in sfx.events(cfg)]
    assert ("impact-bass-1.mp3", round(layouts.shake_time(cfg["scenes"][1]), 3)) in names
    assert ("sparkle.mp3", 4.05) in names
    assert not any(8.0 <= t < 12.0 for _, t in names)  # sfx:false sahne sessiz
    assert ("whoosh-short.mp3", 12.0) in names


def test_vs_whoosh_when_side_b_appears():
    cfg = {"sfx": True, "scenes": [sc(1, 0.0), sc(2, 4.0, speech=4.0, visual="vs"), sc(3, 9.0)]}
    assert ("whoosh.mp3", 6.0, sfx.GAIN_DB["whoosh.mp3"]) in sfx.events(cfg)


def test_staged_sound_follows_contact_words_without_template_cut_sounds():
    from test_direction import changed
    rocket=changed(prop='rocket',action='enter',at_word=2,reveal_word=4)
    lamp=changed(prop='lamp',action='try',at_word=2,reveal_word=4)
    quiet=changed(prop='file',action='inspect')
    cfg={'sfx':True,'scenes':[rocket,lamp,quiet]}
    events=sfx.events(cfg)
    assert events==[('click-soft.mp3',10.8,sfx.GAIN_DB['click-soft.mp3']),
                    ('whoosh.mp3',12.5,sfx.GAIN_DB['whoosh.mp3'])]
    lamp['sfx']=False
    assert sfx.events(cfg)==[('whoosh.mp3',12.5,sfx.GAIN_DB['whoosh.mp3'])]
