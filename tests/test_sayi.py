"""Ekranda rakam, seste yazı: sayi.spoken ve build.py'nin kelime eşlemesi."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import sayi  # noqa: E402
import build  # noqa: E402
from app import local_voice


@pytest.mark.parametrize("n, words", [
    (0, "sıfır"), (7, "yedi"), (10, "on"), (42, "kırk iki"), (100, "yüz"), (101, "yüz bir"),
    (250, "iki yüz elli"), (1000, "bin"), (1999, "bin dokuz yüz doksan dokuz"),
    (2026, "iki bin yirmi altı"), (45000, "kırk beş bin"), (1_000_000, "bir milyon"),
])
def test_number_words(n, words):
    assert sayi.number_words(n) == words


@pytest.mark.parametrize("text, spoken", [
    ("Opus 5.6 geldi.", "Opus beş nokta altı geldi."),
    ("Opus 5.6'da neler var?", "Opus beş nokta altıda neler var?"),
    ("3,5 saat", "üç virgül beş saat"),
    ("2.06 sürüm", "iki nokta sıfır altı sürüm"),
    ("%30 daha hızlı", "yüzde otuz daha hızlı"),
    ("%100'ü", "yüzde yüzü"),
    ("1.000 kullanıcı", "bin kullanıcı"),
    ("10'dan fazla", "ondan fazla"),
    ("GPT-5 ve H100", "GPT-beş ve H yüz"),
    ("4K video", "dört K video"),
    ("rakamsız metin", "rakamsız metin"),
])
def test_spoken(text, spoken):
    assert sayi.spoken(text) == spoken


def test_spoken_never_leaves_digits():
    assert not any(ch.isdigit() for ch in sayi.spoken("v1.2.3 ile 12:30'da 2026/27"))


def test_voice_reads_digits_as_words_and_subtitles_keep_digits(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "TMP", tmp_path / ".build")
    monkeypatch.setattr(build, "ASSETS", tmp_path / "assets")
    monkeypatch.setattr(build, "ROOT", tmp_path)
    (tmp_path / ".build").mkdir()
    (tmp_path / "assets").mkdir()
    sent = {}

    def fake_local(voice, text, mp3):
        sent["text"] = text
        mp3.write_bytes(b"test-audio")
        return [{"w": w, "s": i * 1.0, "e": i * 1.0 + 0.5} for i, w in enumerate(text.split())]

    monkeypatch.setattr(local_voice, "synthesize", fake_local)
    monkeypatch.setattr(build, "tighten_pauses", lambda src, words, mp, **kw: src)
    from array import array
    monkeypatch.setattr(build.speech_audio, "read_pcm", lambda path: array('h', [1000]*44100))
    monkeypatch.setattr(build, "duration", lambda p: 10.0)
    monkeypatch.setattr(build, "run", lambda *a: None)
    cfg = {"engine": "voicestudio", "voice": "Eric", "model": "omnivoice-q8",
           "scenes": [{"id": "a", "text": "Opus 5.6 geldi."}, {"id": "b", "text": "%30 hızlı."}]}
    build.build_voice_whole(cfg)
    assert sent["text"] == "Opus beş nokta altı geldi. yüzde otuz hızlı."
    a, b = cfg["scenes"]
    assert [w for w, _, _ in a["wt"]] == ["Opus", "5.6", "geldi."]
    assert a["wt"][1][1:] == (1.0, 3.5)  # "beş" başlangıcı .. "altı" sonu
    assert [w for w, _, _ in b["wt"]] == ["%30", "hızlı."]
    assert b["wt"][0][1:] == (5.0, 6.5)


def test_punctuation_only_pronunciation_tokens_do_not_reject_local_voice(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "TMP", tmp_path / ".build")
    monkeypatch.setattr(build, "ASSETS", tmp_path / "assets")
    monkeypatch.setattr(build, "ROOT", tmp_path)
    (tmp_path / ".build").mkdir()
    (tmp_path / "assets").mkdir()
    import re

    def fake_local(voice, text, mp3):
        mp3.write_bytes(b"test-audio")
        # Gerçek hizalama gibi: harf/rakam içermeyen parçalar ("-") kelime sayılmaz.
        spoken = [w for w in text.split() if re.search(r"\w", w)]
        return [{"w": w, "s": i * 1.0, "e": i * 1.0 + 0.5} for i, w in enumerate(spoken)]

    monkeypatch.setattr(local_voice, "synthesize", fake_local)
    monkeypatch.setattr(build, "tighten_pauses", lambda src, words, mp, **kw: src)
    from array import array
    monkeypatch.setattr(build.speech_audio, "read_pcm", lambda path: array('h', [1000]*44100))
    monkeypatch.setattr(build, "duration", lambda p: 10.0)
    monkeypatch.setattr(build, "run", lambda *a: None)
    cfg = {"engine": "voicestudio", "voice": "Eric", "model": "omnivoice-q8", "pronunciations": {"API": "ey - pi - ay"},
           "scenes": [{"id": "a", "text": "API geldi."}, {"id": "b", "text": "Çok hızlı."}]}
    build.build_voice_whole(cfg)
    a, b = cfg["scenes"]
    assert [w for w, _, _ in a["wt"]] == ["API", "geldi."]
    assert [w for w, _, _ in b["wt"]] == ["Çok", "hızlı."]
