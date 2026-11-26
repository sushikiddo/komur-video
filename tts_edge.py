"""Metnin tamamını tek seferde seslendirir (doğal tonlama) ve kelime zamanlarını yazar.

Kullanım: .venv/bin/python tts_edge.py <ses> <hız> <metin.txt> <çıktı.mp3> <kelimeler.json>
"""
import asyncio
import json
import sys

import edge_tts


async def main(voice, rate, text_path, mp3_path, words_path):
    text = open(text_path, encoding="utf-8").read()
    com = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    words = []
    with open(mp3_path, "wb") as f:
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append({"w": chunk["text"],
                              "s": chunk["offset"] / 1e7,
                              "e": (chunk["offset"] + chunk["duration"]) / 1e7})
    json.dump(words, open(words_path, "w", encoding="utf-8"), ensure_ascii=False)


asyncio.run(main(*sys.argv[1:6]))
