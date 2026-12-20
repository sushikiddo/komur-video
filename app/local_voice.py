"""VoiceStudio ile kredi gerektirmeyen yerel ses üretimi."""
from __future__ import annotations

from bisect import bisect_left
import re
import subprocess
import sys
import tempfile
import threading
import uuid
import wave
from pathlib import Path

import narration
import sayi

VOICES = {
    "Alp": "male",
    "Eric": "male",
    "George": "male",
    "Duru": "female",
    "Selin": "female",
    "Ece": "female",
    "Nermin": "female",
}
TEXT_LIMIT = 5000
WORKER_TIMEOUT = 360


def normalize_voice(value) -> str:
    """Preserve known speakers when opening an older draft."""
    if not isinstance(value, str):
        return 'Eric'
    legacy = {'QKYtglm8EuIgEe3ZmvUj': 'Alp', 'JBFqnCBsd6RMkjVDRZzb': 'George',
              'cjVigY5qzO86Huf0OWal': 'Eric'}
    return next((name for name in VOICES if name.casefold() == value.strip().casefold()),
                legacy.get(value, 'Eric'))


def engine_script() -> Path | None:
    script = Path.home() / "KomurSes" / "studio.py"
    return script if script.is_file() else None


def _spoken_text(data: dict) -> str:
    if ("text" in data) == ("draft" in data):
        raise ValueError("Seslendirme için metni veya taslağı seç.")
    if "text" in data:
        text = data["text"]
        if not isinstance(text, str):
            raise ValueError("Okunacak metin geçersiz.")
    else:
        draft = data["draft"]
        scenes = draft.get("scenes") if isinstance(draft, dict) else None
        if not isinstance(scenes, list) or not scenes:
            raise ValueError("Seslendirme için taslakta en az bir sahne gerekli.")
        if any(
            not isinstance(scene, dict)
            or any(not isinstance(scene.get(key, ""), str) for key in ("say", "text"))
            for scene in scenes
        ):
            raise ValueError("Taslak konuşma metni geçersiz.")
        text = " ".join(scene.get("say") or scene.get("text", "") for scene in scenes)
    if not text.strip() or "\0" in text:
        raise ValueError("Okunacak metni gir.")
    if len(text) > TEXT_LIMIT:
        raise ValueError(f"Metin en fazla {TEXT_LIMIT} karakter olabilir. Uzun metni bölerek okut.")

    if "text" in data:
        text = sayi.spoken(text.strip())
        if len(text) > TEXT_LIMIT:
            raise ValueError("Sayılar yazıyla açılınca metin sınırı aşıldı.")
        return text


    words = draft.get("pronunciations", {})
    if not isinstance(words, dict) or len(words) > 100 or any(
        not key.strip() or len(key) > 120 or not isinstance(value, str) or len(value) > 120 or "\0" in value
        for key, value in words.items()
    ):
        raise ValueError("Telaffuz sözlüğü geçersiz.")
    text = " ".join(narration.spoken_text(" ".join(narration.words(scene.get("say") or scene.get("text", ""))), draft)
                    for scene in scenes).strip()
    if not text:
        raise ValueError("Taslakta seslendirilecek metin yok.")
    if len(text) > TEXT_LIMIT:
        raise ValueError("Telaffuz düzenlemeleriyle metin sınırı aşıldı.")
    return text


def _render_wav(script, voice, text, target):
    subprocess.run(
        [sys.executable, "-X", "utf8", str(script), "--web", voice, str(target.resolve())],
        input=text, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        check=True, timeout=WORKER_TIMEOUT,
    )
    with wave.open(str(target), "rb") as audio:
        duration = audio.getnframes() / audio.getframerate()
        if not duration or not audio.readframes(1):
            raise wave.Error("VoiceStudio produced empty audio.")
    return duration


def synthesize(voice: str, text: str, mp3: Path) -> list[dict]:
    """Produce an MP3 and estimated caption boundaries from the same local WAV."""
    script = engine_script()
    if not script:
        raise ValueError("VoiceStudio kurulu değil. Yerel ses yürütücüsünü kontrol et.")
    if voice not in VOICES or not text.strip() or len(text) > TEXT_LIMIT or "\0" in text:
        raise ValueError("Ses veya metin geçersiz. En fazla 5000 karakter okutabilirsin.")
    mp3 = Path(mp3)
    try:
        with tempfile.TemporaryDirectory(dir=mp3.parent) as work:
            wav = Path(work) / "voice.wav"
            _render_wav(script, voice, text.encode("utf8"), wav)
            words = _timings(wav, text)
            temp = Path(work) / "voice.mp3"
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(wav),
                            "-ar", "44100", "-ac", "1", "-b:a", "192k", str(temp)],
                           timeout=60, check=True)
            temp.replace(mp3)
            return words
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Yerel ses üretimi zaman aşımına uğradı. Metni kısaltıp yeniden dene.") from exc
    except (subprocess.CalledProcessError, OSError, EOFError, wave.Error) as exc:
        raise ValueError("Ses üretilemedi. Windows PC, VoiceStudio ve FFmpeg bağlantısını kontrol et.") from exc


class LocalVoice:
    def __init__(self, root: Path):
        self.directory = root / ".studio" / "local-voice"
        self.lock = threading.Lock()

    def status(self) -> dict:
        return {
            "available": engine_script() is not None,
            "voices": [{"name": name, "gender": gender} for name, gender in VOICES.items()],
            "text_limit": TEXT_LIMIT,
        }

    def generate(self, data: dict) -> tuple[dict, int]:
        voice = data.get("voice")
        if not isinstance(voice, str) or voice not in VOICES:
            return {"ok": False, "message": "Listeden bir ses seç."}, 400
        try:
            text = _spoken_text(data).encode("utf-8")
        except ValueError as exc:
            message = "Okunacak metin geçersiz." if isinstance(exc, UnicodeError) else str(exc)
            return {"ok": False, "message": message}, 400

        script = engine_script()
        if script is None:
            return {"ok": False, "message": "VoiceStudio motoru bu bilgisayarda bağlı değil."}, 503
        if not self.lock.acquire(blocking=False):
            return {"ok": False, "message": "Başka bir yerel ses hazırlanıyor. Bitince yeniden dene."}, 409

        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            filename = uuid.uuid4().hex + ".wav"
            with tempfile.TemporaryDirectory(dir=self.directory) as work_dir:
                pending = Path(work_dir) / filename
                duration = _render_wav(script, voice, text, pending)
                pending.replace(self.directory / filename)
            return {
                "ok": True,
                "url": "/local-voice/" + filename,
                "voice": voice,
                "duration": round(duration, 2),
            }, 200
        except subprocess.TimeoutExpired:
            return {"ok": False, "message": "Ses üretimi zaman aşımına uğradı. Metni kısaltıp yeniden dene."}, 504
        except (subprocess.CalledProcessError, OSError, EOFError, wave.Error):
            return {"ok": False, "message": "Yerel ses üretilemedi. Windows PC’nin açık olduğunu ve VoiceStudio bağlantısını kontrol et."}, 502
        finally:
            self.lock.release()

    def file(self, filename: str) -> Path | None:
        if not re.fullmatch(r"[a-f0-9]{32}\.wav", filename):
            return None
        file = self.directory / filename
        return file if file.is_file() and not file.is_symlink() else None


def _timings(wav, text):
    """Estimate word positions in speech time, excluding measured pauses.

    OmniVoice returns no token offsets. Snap nearby boundaries to real pauses
    so trimming and captions never count a long silence as spoken syllables.
    """
    import speech_audio

    tokens = [t for t in narration.words(text) if re.search(r"\w", t)]
    rate = 16000
    pcm = speech_audio.read_pcm(wav, rate)
    if not tokens or max(map(abs, pcm), default=0) < 200:
        raise ValueError("Yerel kayıtta konuşma bulunamadı.")
    duration = len(pcm) / rate
    pauses = speech_audio.silences(pcm, rate)
    start = pauses.pop(0)[1] if pauses and pauses[0][0] == 0 else 0
    end = pauses.pop()[0] if pauses and pauses[-1][1] == duration else duration
    # Project pauses onto a clock that only advances during speech.
    elapsed = start
    anchors = []
    for left, right in pauses:
        anchors.append((left - elapsed, right - left))
        elapsed += right - left
    active = end - elapsed
    if active < .01 * len(tokens):
        raise ValueError("Üretilen ses metin için çok kısa.")
    weights = [1 + len(re.findall(r"[aeıioöuüAEIİOÖUÜ]", t)) + .15 * len(t) for t in tokens]
    scale = active / sum(weights)
    gaps = {}
    positions = [0.0]
    for weight in weights:
        positions.append(positions[-1] + scale * weight)
    for point, length in anchors:
        index = min(len(tokens) - 1, max(1, bisect_left(positions, point)))
        if len(tokens) < 2:
            break
        index = min((i for i in (index-1, index) if 0 < i < len(tokens)),
                    key=lambda i: abs(point - positions[i]))
        if positions[index-1] < point < positions[index+1] and index not in gaps:
            positions[index] = point
            gaps[index] = length
        else:
            # A pause inside a single long word cannot form another subtitle.
            gaps[index] = gaps.get(index, 0) + length
    rows = []
    offset = start
    for i, token in enumerate(tokens):
        offset += gaps.get(i, 0)
        rows.append({"w": token, "s": round(offset + positions[i], 4),
                     "e": round(offset + positions[i+1], 4)})
    rows[-1]["e"] = round(end, 4)
    speech_audio.validate_words(rows, duration)
    return rows
