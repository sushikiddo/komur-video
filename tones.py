"""Sahne duygu tonları: scenes.json sahnesinde isteğe bağlı "tone" (Türkçe kimlik).

ElevenLabs Eleven v4'te duygu, cümleden hemen önce köşeli parantezli İngilizce ses etiketiyle verilir
(build.py seslendirmeye "[excited] " önekini ekler; etiket ekrana ve altyazıya asla girmez).
"""

from __future__ import annotations

import re

TONES = {
    "heyecanli": "excited",
    "merakli": "curious",
    "saskin": "surprised",
    "ciddi": "serious",
    "fisilti": "whispers",
    "alayci": "sarcastic",
    "gulerek": "laughing",
    "gizemli": "mysterious",
    "sakin": "calm",
}

# Yazar istemi için tek satırlık açıklamalar ({tones} yer tutucusu)
TONE_DESC = {
    "heyecanli": "coşkulu, enerjik; müjde ya da büyük keşif anı",
    "merakli": "merak eden, soran; açılış ve 'peki sonra?' geçişleri",
    "saskin": "şaşıran, 'yok artık' dedirten an",
    "ciddi": "ağırbaşlı, vurgulu; önemli bir uyarı ya da gerçek",
    "fisilti": "fısıltı gibi, sır verir gibi",
    "alayci": "hafif iğneleyici, kendiyle dalga geçen",
    "gulerek": "gülerek, esprili ve sıcak",
    "gizemli": "gizemli, merak uyandıran, ağır ağır",
    "sakin": "sakin, rahatlatıcı; sorunun çözüldüğü an",
}

# ElevenLabs'te düşük stability = daha duygulu okuma (v4'te yalnız stability ve similarity_boost geçerli).
# scenes.json kökündeki "voice_settings" bunu ezer.
DEFAULT_VOICE_SETTINGS = {"stability": 0.35, "similarity_boost": 0.75}


def tag(tone_id) -> str | None:
    """Ton kimliği -> ses etiketi (yoksa/bilinmiyorsa None)."""
    return TONES.get(tone_id) if isinstance(tone_id, str) else None


# Satır içi tepki etiketleri: metnin ortasına konur ("[sighs] Saatlerce uğraştım…")
REACTIONS = ("laughs", "chuckles", "sighs", "gasps", "exhales", "gulps", "pause")

# Metinde izin verilen satır içi etiketler: ton etiketleri + tepkiler
INLINE_TAGS = tuple(dict.fromkeys([*TONES.values(), *REACTIONS]))

MAX_INLINE_TAGS = 3  # sahne başına bunu aşarsa denetim uyarır

_TAG_RE = re.compile(r"\[([^\[\]]*)\]")


def find_tags(text) -> list[str]:
    """Metindeki köşeli parantezli etiketlerin içeriği (sırayla)."""
    return [m.strip() for m in _TAG_RE.findall(text)] if isinstance(text, str) else []


def strip_tags(text) -> str:
    """Köşeli parantezli etiketleri siler, boşlukları toplar (ekran/altyazı/denetim için tek yardımcı)."""
    if not isinstance(text, str) or "[" not in text:
        return text
    out = _TAG_RE.sub(" ", text)
    out = re.sub(r"\s+", " ", out).strip()
    return re.sub(r"\s+([.,!?…:;])", r"\1", out)
