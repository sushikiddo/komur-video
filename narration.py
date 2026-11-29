"""Speech/display contract and editorial checks; no network or audio side effects."""
from __future__ import annotations

import math
import re
import unicodedata

import sayi
import tones


def lower(text):
    return unicodedata.normalize("NFC", text).replace("İ", "i").replace("I", "ı").lower()


def words(text):
    return re.sub(r'[“”"]', '', tones.strip_tags(text)).split()


def spoken_word(word, cfg):
    # A dictionary entry owns one displayed token; its replacement can have many words.
    for original, replacement in cfg.get("pronunciations", {}).items():
        if re.fullmatch(r"\W*" + re.escape(original) + r"[.,!?…:;]*", word):
            word = word.replace(original, replacement, 1)
            break
    return sayi.spoken(word)


def spoken_tokens(word, cfg):
    # Provider alignment drops tokens without letters/digits (e.g. "-" in "ey - pi - ay").
    return [token for token in spoken_word(word, cfg).split() if re.search(r"\w", token)]


def spoken_text(text, cfg):
    # Keep delivery tags out of dictionary matching and number normalization.
    return "".join(part if part.startswith("[") or part.isspace() else spoken_word(part, cfg)
                   for part in re.split(r"(\[[^\[\]]*\]|\s+)", text) if part)


def validate(cfg):
    if not isinstance(cfg, dict):
        return []  # root validation owns this
    errors = []
    def error(msg):
        errors.append("HATA: [anlatım] " + msg)
    pause = cfg.get("max_pause", 0.65)
    if isinstance(pause, bool) or not isinstance(pause, (int, float)) or not math.isfinite(pause) or not 0.15 <= pause <= 3:
        error("max_pause 0.15–3 saniye arasında olmalı.")
    settings = cfg.get("voice_settings", {})
    if not isinstance(settings, dict):
        error("voice_settings bir nesne olmalı.")
    else:
        for key, value in settings.items():
            if key not in ("stability", "similarity_boost"):
                error(f"Desteklenmeyen ses ayarı: {key}.")
            elif isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
                error(f"{key} 0–1 arasında olmalı.")
    lexicon = cfg.get("pronunciations", {})
    if not isinstance(lexicon, dict) or len(lexicon) > 100:
        error("pronunciations en fazla 100 yazım/okunuş çifti içermeli.")
    else:
        for key, value in lexicon.items():
            if not isinstance(key, str) or not re.fullmatch(r"[\w'’+-]+", key) or len(key) > 80:
                error("Telaffuz yazımı boşluksuz tek kelime olmalı.")
            if not isinstance(value, str) or not value.strip() or len(value) > 160 or re.search(r"[\[\]<>\r\n]", value) or not re.search(r"\w", value):
                error(f"{key!r} için geçerli bir okunuş yaz.")
    take = cfg.get("voice_take")
    if take is not None and (not isinstance(take, str) or not re.fullmatch(r"[a-f0-9]{32}", take)):
        error("Geçersiz okuma kimliği.")
    scenes = cfg.get("scenes", [])
    if not isinstance(scenes, list):
        error("scenes bir liste olmalı.")
    for scene in scenes if isinstance(scenes, list) else []:
        if not isinstance(scene, dict) or not isinstance(scene.get("text"), str):
            error("Her sahnede bir konuşma metni olmalı.")
            continue
        tokens = words(scene["text"])
        if not tokens:
            error("Konuşma metni boş olamaz.")
        if any(not re.search(r"\w", token) for token in tokens):
            error("Tek başına noktalama işaretini kelimeye bitiştir; örneğin 'Bir, iki.' yaz.")
        n = len(tokens)
        for field in ("emphasis", "pause_after"):
            values = scene.get(field, [])
            if not isinstance(values, list) or len(values) > n or any(type(v) is not int or not 1 <= v <= n for v in values):
                error(f"{scene.get('id', '?')}: {field} 1–{n} arası kelime numaraları olmalı.")
    return errors


def editorial_warnings(cfg, previous=()):
    scenes = [s for s in cfg.get("scenes", []) if isinstance(s, dict) and isinstance(s.get("text"), str)]
    warnings, seen = [], set()
    for scene in scenes:
        text = lower(tones.strip_tags(scene["text"]))
        if re.search(r"\b(ben denedim|denediğimde|saatlerce uğraştım|işte o zaman anladım)\b", text):
            warnings.append(f"UYARI: [{scene.get('id', '?')}] Deneyim ifadesini gerçek kayda dayandığını doğrulayarak kullan.")
        sid = scene.get('id', '?')
        if re.search(r"\b(sonuna kadar izle|birazdan öğreneceksin|cevabı sona sakladım|sonunu bekle)\b", text):
            warnings.append(f"UYARI: [{sid}] Cevabı bekletme çağrısı var; merakı olayın gerçek kararına ve sonucuna bağla.")
        if re.search(r"\b(söz konusu|bu bağlamda|gerçekleştirilmektedir|sağlanmaktadır|önem arz|bahsi geçen)\b", text):
            warnings.append(f"UYARI: [{sid}] Resmî anlatım kalıbı var; aynı anlamı günlük Türkçeyle söylemeyi kontrol et.")
        if re.search(r"\b(içinden|aklından)\b[^.!?…]{0,100}\b(dedi|geçirdi|düşündü)\b", text):
            warnings.append(f"UYARI: [{sid}] Bir kişinin iç düşüncesi aktarılıyor; kayıt/kaynak yoksa düşünce veya replik uydurma, gözlenebilir eylemi anlat.")
        if len(tones.find_tags(scene['text'])) > 1:
            warnings.append(f"UYARI: [{sid}] Birden fazla ses etiketi var; yalnız anlamın gerektirdiği oyunculuğu koru, etiketler doğal okumayı garanti etmez.")
        emphasis = scene.get('emphasis', [])
        if isinstance(emphasis, list) and len(emphasis) > 2:
            warnings.append(f"UYARI: [{sid}] İkiden fazla vurgu seçilmiş; düşünceyi taşıyan kelimeleri ayır, her vuruşu eşit güçte yapma.")
        for sentence in re.split(r"[.!?…]+", text):
            phrase = " ".join(re.findall(r"\w+", sentence))
            if len(phrase.split()) >= 4:
                if phrase in seen:
                    warnings.append(f"UYARI: [anlatım] Cümle tekrarı: '{phrase}'.")
                seen.add(phrase)
    if scenes:
        closing = lower(tones.strip_tags(scenes[-1]['text']))
        calls = r"\b(takip et|beğen|abone ol|kaydet|yorumlara yaz|yorum yap|paylaş)\b"
        # Flag only recognizably pure social calls, never a story answer sharing
        # the same sentence with one. This remains advice, not a speech rewrite.
        remainder = re.sub(calls, '', closing)
        social_words = {'ve', 'de', 'da', 'istersen', 'lütfen', 'beni', 'bizi', 'bunu',
                        'kanalı', 'hesabı', 'videoyu', 'kömür', 'ü', 'arkadaşınla', 'arkadaşlarınla'}
        if re.search(calls, closing) and set(re.findall(r"\w+", remainder)) <= social_words:
            warnings.append(f"UYARI: [{scenes[-1].get('id', '?')}] Kapanış yalnız paylaşım çağrısı içeriyor; açılıştaki soruyu cevaplayan son cümleyi koru.")
        for index, name in ((0, "açılış"), (-1, "kapanış")):
            mine = lower(" ".join(words(scenes[index]["text"])[:6]))
            for old in previous:
                old_scenes = old.get("scenes", []) if isinstance(old, dict) else []
                if old_scenes and isinstance(old_scenes[index], dict) and mine and mine == lower(" ".join(words(old_scenes[index].get("text", ""))[:6])):
                    warnings.append(f"UYARI: [anlatım] Önceki videoyla aynı {name}; konuya özgü söyleyiş dene.")
                    break
    return warnings
