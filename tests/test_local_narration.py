import json
from array import array

import pytest

from app import local_voice
import speech_audio
from seylori import ses


def test_local_reading_measures_pause_and_encodes_mp3(tmp_path, monkeypatch):
    script = tmp_path / 'worker.py'
    script.write_text("""
import sys, wave
from array import array
assert sys.argv[1:3] == ['--web', 'Selin']
assert sys.stdin.buffer.read().decode() == 'Kömür uyandı.'
with wave.open(sys.argv[3], 'wb') as wav:
    wav.setparams((1, 2, 16000, 0, 'NONE', ''))
    tone = array('h', [900, -900] * 4000).tobytes()
    wav.writeframes(tone + bytes(16000) + tone)
""", encoding='utf8')
    monkeypatch.setattr(local_voice, 'engine_script', lambda: script)
    target = tmp_path/'voice.mp3'
    words = local_voice.synthesize('Selin', 'Kömür uyandı.', target)
    assert target.stat().st_size > 1000
    assert words == [{'w':'Kömür','s':0,'e':.5}, {'w':'uyandı.','s':1,'e':1.5}]
    speech_audio.validate_words(words, 1.5)


def test_no_fallback_or_replacement_on_failure(tmp_path, monkeypatch):
    target = tmp_path/'voice.mp3'
    target.write_bytes(b'previous')
    monkeypatch.setattr(local_voice, 'engine_script', lambda: None)
    with pytest.raises(ValueError, match='VoiceStudio'):
        local_voice.synthesize('Eric', 'Merhaba.', target)
    assert target.read_bytes() == b'previous'


def test_seylori_reuses_only_matching_local_voice(tmp_path, monkeypatch):
    calls = []
    def synth(voice, text, path):
        calls.append((voice, text))
        path.write_bytes(b'voice')
        return [{'w': text, 's': .1, 'e': .5}]
    monkeypatch.setattr(local_voice, 'synthesize', synth)
    monkeypatch.setattr(ses, 'tighten', lambda raw, words, *args: words)
    monkeypatch.setattr(ses.subprocess, 'check_output', lambda *args: b'1.2')
    story = tmp_path/'hikaye.json'
    story.write_text(json.dumps({'metin':'Merhaba.'}))
    (tmp_path/'ses-ham.mp3').write_bytes(b'legacy')
    for name in ('Duru','Duru','George'):
        ses.run(tmp_path, voice=name)
    story.write_text(json.dumps({'metin':'Kömür.'}))
    ses.run(tmp_path,voice='George')
    assert calls == [('Duru','Merhaba.'),('George','Merhaba.'),('George','Kömür.')]


def test_single_word_with_inner_silence_and_empty_audio(tmp_path):
    pcm = array('h', [900,-900]*3000)
    wav = tmp_path/'word.wav'
    speech_audio.write_pcm(wav, pcm + array('h',[0]*3000) + pcm, rate=16000)
    result = local_voice._timings(wav, 'Merhaba.')
    assert result[0]['e'] == pytest.approx(15000/16000, abs=.001)
    speech_audio.write_pcm(wav, array('h',[0]*16000),rate=16000)
    with pytest.raises(ValueError):
        local_voice._timings(wav, 'Merhaba.')
