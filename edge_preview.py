"""Zero-credit draft voice rehearsal using Microsoft Edge TTS.

Generates an MP3 rehearsal of the current draft's spoken text so the creator
can judge pacing, phrasing, and rhythm before spending ElevenLabs credits.
Never touches .voice-cache, scenes.json, or ElevenLabs credentials.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
import re
import tempfile

import narration
import sayi
import tones

DEFAULT_VOICE = "tr-TR-AhmetNeural"
ALLOWED_VOICES = {
    "tr-TR-AhmetNeural": "Ahmet (Türkçe erkek · ücretsiz prova)",
    "tr-TR-EmelNeural": "Emel (Türkçe kadın · ücretsiz prova)",
}


def build_spoken_text(cfg: dict) -> str:
    """Prepare plain spoken Turkish text (tags stripped, numbers spoken) for rehearsal."""
    scenes = cfg.get("scenes") if isinstance(cfg, dict) else None
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Önizleme için en az bir sahne gerekli.")
    pron = cfg.get("pronunciations") if isinstance(cfg.get("pronunciations"), dict) else {}
    parts = []
    for scene in scenes:
        if not isinstance(scene, dict):
            continue
        raw = str(scene.get("say") or scene.get("text") or "").strip()
        if not raw:
            continue
        clean = tones.strip_tags(raw)
        clean = sayi.spoken(clean)
        for src, dst in pron.items():
            if isinstance(src, str) and isinstance(dst, str) and src.strip():
                clean = re.sub(rf"\b{re.escape(src.strip())}\b", dst.strip(), clean)
        clean = re.sub(r"\s+", " ", clean).strip()
        if clean:
            parts.append(clean)
    if not parts:
        raise ValueError("Okunacak konuşma metni bulunamadı.")
    return " ... ".join(parts)


async def _synthesize_async(text: str, voice: str, rate: str, mp3_path: Path) -> list[dict]:
    import edge_tts

    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    words: list[dict] = []
    with mp3_path.open("wb") as stream:
        async for chunk in comm.stream():
            if chunk.get("type") == "audio":
                stream.write(chunk["data"])
            elif chunk.get("type") == "WordBoundary":
                words.append({
                    "w": chunk.get("text", ""),
                    "s": round(chunk.get("offset", 0) / 1e7, 4),
                    "e": round((chunk.get("offset", 0) + chunk.get("duration", 0)) / 1e7, 4),
                })
    return words


def synthesize(cfg: dict, target_mp3: Path, *, voice: str = DEFAULT_VOICE, rate: str = "+4%", synthesizer=None) -> dict:
    """Generate a free rehearsal MP3 and return timing summary."""
    if voice not in ALLOWED_VOICES:
        raise ValueError("Desteklenmeyen prova sesi.")
    if not isinstance(rate, str) or not re.fullmatch(r"[+-]\d{1,2}%", rate):
        raise ValueError("Hız değeri +4% veya -5% biçiminde olmalı.")
    text = build_spoken_text(cfg)
    target_mp3 = Path(target_mp3)
    target_mp3.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target_mp3.parent, suffix=".mp3", delete=False) as tmp:
        pending = Path(tmp.name)
    try:
        if synthesizer is not None:
            words = synthesizer(text, voice, rate, pending)
        else:
            words = asyncio.run(_synthesize_async(text, voice, rate, pending))
        if not pending.is_file() or pending.stat().st_size == 0:
            raise ValueError("Ücretsiz prova sesi oluşturulamadı.")
        pending.replace(target_mp3)
    except Exception:
        pending.unlink(missing_ok=True)
        raise
    est_dur = round(words[-1]["e"], 2) if words else round(len(narration.words(text)) / 2.5, 2)
    return {
        "ok": True,
        "voice": voice,
        "voice_label": ALLOWED_VOICES[voice],
        "word_count": len(narration.words(text)),
        "duration": est_dur,
        "credits_used": 0,
        "path": str(target_mp3),
    }
