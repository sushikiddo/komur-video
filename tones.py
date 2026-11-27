"""Sahne duygu tonları: scenes.json sahnesinde isteğe bağlı "tone" (Türkçe kimlik).

ElevenLabs Eleven v4'te duygu, cümleden hemen önce köşeli parantezli İngilizce ses etiketiyle verilir
(build.py seslendirmeye "[excited] " önekini ekler; etiket ekrana ve altyazıya asla girmez).
"""

from __future__ import annotations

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
