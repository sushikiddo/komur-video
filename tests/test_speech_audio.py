import math
import sys
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import speech_audio as audio


def signal(seconds, level=0, rate=16000):
    return array('h', [int(level * 32767 * math.sin(i * 0.13)) for i in range(int(seconds * rate))])


def test_verified_silence_never_cuts_breath_or_reaction():
    pcm = signal(0.5, .3) + signal(.5) + signal(.4, .08) + signal(.5) + signal(.5, .3)
    gaps = audio.silences(pcm, 16000)
    words = [{"w": "Bir", "s": 0, "e": .5}, {"w": "iki", "s": 1.9, "e": 2.4}]
    cuts = audio.safe_cuts(words, .65, gaps)
    assert cuts
    assert all(not (a < 1.4 and b > 1.0) for a, b in cuts)
    assert sum(b-a for a,b in cuts) <= .75 + 1e-6
    assert audio.safe_cuts(words, .65, gaps, protected={0}) == []


def test_gap_without_measured_silence_is_never_cut():
    words = [{"w": "Bir", "s": 0, "e": .5}, {"w": "iki", "s": 3, "e": 3.5}]
    assert audio.safe_cuts(words, .65, []) == []


def test_time_shift_and_cut_pcm_preserve_non_silent_samples():
    pcm = signal(.2, .4) + signal(1) + signal(.2, .3)
    clipped = audio.cut_pcm(pcm, 16000, [(.3, .9)])
    assert len(clipped) == len(pcm) - 9600
    assert clipped[:3200] == pcm[:3200] and clipped[-3200:] == pcm[-3200:]
    assert audio.shift_time(1.2, [(.3, .9)]) == pytest.approx(.6)


def test_envelope_closes_mouth_and_is_bounded():
    frames = audio.envelope(signal(.2, .3) + signal(.3) + signal(.2, .1), 16000)
    assert all(0 <= x[1] <= 1 for x in frames)
    assert any(v > .5 for t,v in frames if t < .2)
    assert all(v == 0 for t,v in frames if .25 < t < .45)


def test_quality_rejects_bad_timestamps_and_empty_speech():
    with pytest.raises(ValueError, match="zaman"):
        audio.validate_words([{"w": "a", "s": 2, "e": 1}], 3)
    with pytest.raises(ValueError):
        audio.validate_words([], 3)
    assert any("sessiz" in x for x in audio.quality(signal(1), 16000, []))


import pytest
