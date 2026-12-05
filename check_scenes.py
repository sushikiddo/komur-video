"""
scenes.json dosyasını render işlemi öncesinde denetleyen kontrol betiği.
Sahne yapısı, gerekli alanlar, slug formatı ve metin kurallarını doğrular.
Oluşan hataları ve uyarıları standart formatta raporlar.
"""

import json
import copy
import os
from pathlib import Path
import re
import sys
import unicodedata

from tones import strip_tags
import narration


def setup_encoding():
    """Windows ve Mac ortamlarında utf-8 çıktı desteği sağlar."""
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def turkish_lower(text: str) -> str:
    """Türkçe İ/i ve I/ı harf kurallarını gözeterek metni küçük harfe çevirir."""
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFC", text)
    # Türkçe İ -> i, I -> ı dönüşümü (karakter uzunluğu 1-e-1 korunur)
    text = text.replace("İ", "i").replace("I", "ı")
    return text.lower()


# 1. Kural: Kanal/video/proje hakkında iddia kalıpları
CLAIM_PATTERNS = [
    r"\bbu\s+videoyu\b",
    r"\bbu\s+videonun\b",
    r"\bbu\s+videoda\b",
    r"\bbu\s+video\b",
    r"\bbu\s+kanalın\b",
    r"\bbu\s+kanalı\b",
    r"\bbu\s+kanalda\b",
    r"\bbu\s+kanal\b",
    r"\bvideoyu\s+yapan\b",
    r"\bbiz\b(?:\s*\.{3}\s*|[^.!?]*?)\b(?:yaptık|yaptırdık)\b",
]

# 2. Kural: Kesin / abartılı ifadeler
ABSOLUTE_PATTERNS = [
    r"\basla\b",
    r"\bher\s+zaman\b",
    r"\bherkes\b",
    r"\bhiç\s+kimse\b",
    r"\bgaranti\b",
    r"\bkesinlikle\b",
]


def validate_root(data):
    """Kök seviyesindeki zorunlu alanları ve genel yapıyı doğrular."""
    errors = []
    if not isinstance(data, dict):
        errors.append("HATA: JSON kök yapısı bir nesne (dict) değil.")
        return errors

    for key in ("title", "slug", "scenes"):
        if key not in data:
            errors.append(f"HATA: Kökte '{key}' alanı bulunamadı.")
        elif not data[key] and key != "scenes":
            errors.append(f"HATA: Kökte '{key}' alanı boş.")

    if "scenes" in data:
        scenes = data["scenes"]
        if not isinstance(scenes, list):
            errors.append("HATA: Kökte 'scenes' bir liste değil.")
        elif len(scenes) == 0:
            errors.append("HATA: Kökte 'scenes' listesi boş.")

    return errors


def validate_slug(data):
    """slug alanının 'NN-kucuk-harf-tireli' formatına uygunluğunu doğrular."""
    errors = []
    if isinstance(data, dict) and "slug" in data and data["slug"]:
        slug = str(data["slug"])
        pattern = r"^\d{2}-[a-z0-9]+(-[a-z0-9]+)*$"
        if not re.match(pattern, slug):
            errors.append(
                f"HATA: slug formatı geçersiz: '{slug}' ('NN-kucuk-harf-tireli' biçiminde olmalı)."
            )
    return errors


def validate_output_slug(data, file_path=None):
    """3. Kontrol: KOMUR_OUT veya out/ klasöründeki mevcut videolarla slug ve NN çakışmalarını denetler."""
    warnings = []
    if not isinstance(data, dict):
        return warnings

    new_slug = data.get("slug")
    if not isinstance(new_slug, str) or not new_slug:
        return warnings

    out_env = os.environ.get("KOMUR_OUT")
    if out_env:
        out_dir = Path(out_env)
    else:
        out_dir = Path("out")
        if not out_dir.exists() and file_path:
            alt_out = Path(file_path).resolve().parent / "out"
            if alt_out.is_dir():
                out_dir = alt_out

    if not out_dir.is_dir():
        return warnings

    new_nn_match = re.match(r"^(\d{2})-", new_slug)
    new_nn = new_nn_match.group(1) if new_nn_match else None

    try:
        mp4_files = sorted(out_dir.glob("*.mp4"))
    except Exception:
        return warnings

    for mp4_file in mp4_files:
        m = re.match(r"^(\d{2})-(.+)\.mp4$", mp4_file.name)
        if not m:
            continue

        file_nn = m.group(1)
        file_slug = mp4_file.stem

        if file_slug == new_slug:
            warnings.append(
                f"UYARI: [slug] Çıktı klasöründe aynı slug'a sahip dosya bulundu: '{file_slug}' ({mp4_file.name})."
            )
        elif new_nn and file_nn == new_nn:
            warnings.append(
                f"UYARI: [slug] Çıktı klasöründe aynı NN numarasına ('{new_nn}') sahip dosya bulundu: {mp4_file.name}."
            )

    return warnings


def validate_scene_ids(scenes):
    """IDs are embedded in HTML and timeline selectors: accept only safe, unique names."""
    if not isinstance(scenes, list) or not scenes:
        return ["HATA: scenes boş olmayan bir liste olmalı."]
    errors, seen = [], set()
    for idx, scene in enumerate(scenes):
        ident = scene.get('id') if isinstance(scene, dict) else None
        if not isinstance(ident, str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_-]{0,79}', ident):
            errors.append(f"HATA: [sahne_{idx + 1}] Geçersiz sahne kimliği; harfle başlayan en fazla 80 harf/rakam/alt çizgi/tire kullan.")
        elif ident in seen:
            errors.append(f"HATA: [{ident}] Aynı 'id' birden fazla sahnede kullanılmış.")
        else:
            seen.add(ident)
    return errors


def public_config(data):
    """Drop derived render metadata from old or externally supplied drafts."""
    data=copy.deepcopy(data)
    containers=[data] if isinstance(data,dict) else []
    if isinstance(data,dict) and isinstance(data.get('scenes'),list):
        containers.extend(s for s in data['scenes'] if isinstance(s,dict))
    for item in containers:
        for key in list(item):
            if str(key).startswith('_'):del item[key]
    return data


def validate_scenes(scenes):
    """Sahneleri tek tek gezerek zorunlu alan, id tekilliği ve metin kurallarını denetler."""
    errors = validate_scene_ids(scenes)
    warnings = []
    if not isinstance(scenes, list):
        return errors, warnings

    for idx, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            errors.append(f"HATA: Sahne {idx + 1} geçerli bir nesne (dict) değil.")
            continue

        scene_id = scene.get("id")
        id_label = f"[{scene_id}]" if scene_id is not None else f"[sahne_{idx + 1}]"

        # 3. Kontrol: "id", "head", "text" varlığı; "head" boş olmayan string listesi mi?
        if "id" not in scene or not scene["id"]:
            errors.append(f"HATA: {id_label} 'id' alanı bulunamadı veya boş.")

        if "head" not in scene:
            errors.append(f"HATA: {id_label} 'head' alanı bulunamadı.")
        else:
            head = scene["head"]
            if (
                not isinstance(head, list)
                or len(head) == 0
                or not all(isinstance(h, str) and h.strip() != "" for h in head)
            ):
                errors.append(f"HATA: {id_label} 'head' boş olmayan string listesi değil.")

        if "text" not in scene or not scene["text"]:
            errors.append(f"HATA: {id_label} 'text' alanı bulunamadı veya boş.")

        # 5. Kontrol: rakamlar ekranda kalır, seste yazıyla okunur (sayi.py); yalnız sıra sayısı ("1. adım")
        # yanlış okunur ("bir. adım"), onu yazıyla yazdır (Birinci adım).
        text_val = scene.get("text")
        if isinstance(text_val, str):
            text_val = strip_tags(text_val)  # satır içi ses etiketleri denetime girmez
            for sentence in re.split(r"(?<!\d)[.!?…]+|[.!?…]+(?!\d)", text_val):
                count = len(narration.words(sentence))
                if count > 16:
                    warnings.append(f"UYARI: {id_label} cümle çok uzun ({count} kelime); en çok 16 kelime kullan.")
            for m in re.finditer(r"(?<![\d.,])(\d+)\.\s+\w", text_val):
                warnings.append(
                    f"UYARI: {id_label} 'text' içinde sıra sayısı rakamla yazılmış: '{m.group(1)}.'; "
                    "yazıyla yaz (Birinci, İkinci...)."
                )

        # 6. Kontrol: "say" varsa ve "text" ile birebir aynı değilse
        if "say" in scene and scene.get("say") is not None:
            if scene.get("say") != scene.get("text"):
                warnings.append(f"UYARI: {id_label} 'say' alanı 'text' ile birebir aynı değil.")

        # 7 ve 8. Kontroller: text alanı üzerinde iddia ve kesin ifade denetimleri
        text_val = strip_tags(scene.get("text"))
        if isinstance(text_val, str) and text_val:
            text_lower = turkish_lower(text_val)

            # 7. Kontrol: Kanal/video/proje hakkında iddia kalıpları
            seen_claim_spans = []
            for pattern in CLAIM_PATTERNS:
                for m in re.finditer(pattern, text_lower):
                    span = m.span()
                    if any(not (span[1] <= s[0] or span[0] >= s[1]) for s in seen_claim_spans):
                        continue
                    seen_claim_spans.append(span)

            for span in sorted(seen_claim_spans, key=lambda s: s[0]):
                matched = text_val[span[0]:span[1]]
                warnings.append(
                    f"UYARI: {id_label} 'text' içinde proje hakkında iddia ('{matched}') bulundu: proje hakkındaki iddiayı doğrula."
                )

            # 8. Kontrol: Kesin / abartılı ifadeler
            seen_abs_spans = []
            for pattern in ABSOLUTE_PATTERNS:
                for m in re.finditer(pattern, text_lower):
                    span = m.span()
                    if any(not (span[1] <= s[0] or span[0] >= s[1]) for s in seen_abs_spans):
                        continue
                    seen_abs_spans.append(span)

            for span in sorted(seen_abs_spans, key=lambda s: s[0]):
                matched = text_val[span[0]:span[1]]
                warnings.append(
                    f"UYARI: {id_label} 'text' içinde kesin ifade ('{matched}') bulundu: abartılı/kesin ifade."
                )

    return errors, warnings


# Klişe / madde madde sayma kalıpları (küçük harf, Türkçe); yazar istemindeki "kullanma" listesi de buradan gelir
CLICHES = (
    "birincisi", "ikincisi", "üçüncüsü", "dördüncüsü", "beşincisi",
    "ilk olarak", "ikinci olarak", "üçüncü olarak", "son olarak",
    "hadi gelin", "gelin birlikte", "peki ya size", "işte tam da bu noktada", "sonuç olarak",
    "unutmayın ki", "oyunun kurallarını", "devrim niteliğinde", "hayatınızı değiştirecek",
    "inanılmaz ama gerçek", "bir düşünün", "kemerlerinizi bağlayın", "derinlemesine",
)


def validate_cliches(scenes):
    """Klişe ve sayma kalıpları HATA: onarım döngüsü sahneyi doğal konuşmaya çevirir."""
    errors = []
    for idx, scene in enumerate(scenes):
        if not isinstance(scene, dict) or not isinstance(scene.get("text"), str):
            continue
        label = scene.get("id") or f"sahne_{idx + 1}"
        low = turkish_lower(strip_tags(scene["text"]))
        for phrase in CLICHES:
            if re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", low):
                errors.append(
                    f"HATA: [{label}] 'text' içinde klişe/sayma kalıbı ('{phrase}'): "
                    "doğal konuşma diliyle, hikâye geçişiyle yeniden yaz."
                )
    return errors


def validate_inline_tags(scenes):
    """Metin içi ses etiketleri: bilinmeyen etiket HATA, sahnede çok etiket UYARI."""
    import tones as tones_mod

    errors, warnings = [], []
    for idx, scene in enumerate(scenes):
        if not isinstance(scene, dict) or not isinstance(scene.get("text"), str):
            continue
        label = scene.get("id") or f"sahne_{idx + 1}"
        found = tones_mod.find_tags(scene["text"])
        for t in dict.fromkeys(found):
            if t not in tones_mod.INLINE_TAGS:
                errors.append(f"HATA: [{label}] 'text' içinde bilinmeyen ses etiketi [{t}]; "
                              f"izin verilenler: {', '.join(tones_mod.INLINE_TAGS)}.")
        if len(found) > tones_mod.MAX_INLINE_TAGS:
            warnings.append(f"UYARI: [{label}] 'text' içinde {len(found)} ses etiketi var; "
                            f"en fazla {tones_mod.MAX_INLINE_TAGS} kullan, her cümleye koyma.")
    return errors, warnings


def validate_tones(scenes):
    """Sahne 'tone' alanları: bilinmeyen kimlik HATA; hiç ton yok ya da çeşit az UYARI."""
    import tones as tones_mod

    errors, warnings = [], []
    used = set()
    scene_list = [s for s in scenes if isinstance(s, dict)]
    for idx, scene in enumerate(scene_list):
        if "tone" not in scene:
            continue
        label = scene.get("id") or f"sahne_{idx + 1}"
        t = scene["tone"]
        if not isinstance(t, str) or t not in tones_mod.TONES:
            errors.append(f"HATA: [{label}] bilinmeyen 'tone' ({t!r}); seçenekler: {', '.join(tones_mod.TONES)}.")
        else:
            used.add(t)
    return errors, warnings


def validate_world(data, banned, require):
    """Görsel dünya: bilinen bir dünya mı, son videolarda kullanılmış mı, zorunluysa var mı."""
    from worlds import WORLDS  # check_scenes.py ile aynı klasörde

    if not isinstance(data, dict):
        return []
    world = data.get("world")
    if world is None:
        return ["HATA: Kökte 'world' alanı yok: dünya listesinden birini seç."] if require else []
    options = ", ".join(w for w in WORLDS if w not in banned)
    if not isinstance(world, str) or world not in WORLDS:
        return [f"HATA: Bilinmeyen dünya {world!r}. Seçenekler: {options}."]
    if world in banned:
        return [f"HATA: '{world}' dünyası son videolarda kullanıldı; başka bir dünya seç. Seçenekler: {options}."]
    return []


_MISSING = object()


def _photo_errors(label, where, val):
    if not isinstance(val, dict) or set(val) - {"prompt", "archive"}:
        return [f"HATA: {label} '{where}' fotoğraf alanı {{\"prompt\": ..., \"archive\"?: ...}} nesnesi olmalı."]
    errors = []
    prompt = val.get("prompt")
    if not isinstance(prompt, str) or not 10 <= len(prompt.strip()) <= 600:
        errors.append(f"HATA: {label} '{where}' fotoğraf 'prompt' alanı 10–600 karakterlik metin olmalı.")
    if "archive" in val:
        arch = val["archive"]
        if not isinstance(arch, str) or len(arch) > 80 or not 2 <= len(arch.split()) <= 6:
            errors.append(f"HATA: {label} '{where}' fotoğraf 'archive' alanı 2–6 kelimelik arama sorgusu olmalı.")
    return errors


def _vs_errors(label, side, val):
    if not isinstance(val, dict):
        return [f"HATA: {label} 'vs' görselinde '{side}' alanı yok ya da nesne değil ({{\"label\": ..., \"text\": ...}} olmalı)."]
    errors = []
    for key in ("label", "text"):
        v = val.get(key)
        if not isinstance(v, str) or not v.strip():
            errors.append(f"HATA: {label} 'vs' görselinde '{side}' alanının '{key}' değeri boş ya da yok.")
    if "photo" in val:
        errors.extend(_photo_errors(label, f"vs.{side}.photo", val["photo"]))
    return errors


def _chain_errors(label, steps, photos=_MISSING):
    if not isinstance(steps, list) or not 3 <= len(steps) <= 5:
        errors = [f"HATA: {label} 'chain' görselinde 'steps' 3-5 kısa adımlık bir liste olmalı."]
    else:
        errors = [f"HATA: {label} 'chain' adımı boş ya da 28 karakterden uzun: {x!r}."
                  for x in steps if not isinstance(x, str) or not x.strip() or len(x) > 28]
    if photos is not _MISSING:
        if not isinstance(photos, list):
            errors.append(f"HATA: {label} 'chain' görselinde 'photos' bir liste olmalı.")
        else:
            if isinstance(steps, list) and len(photos) != len(steps):
                errors.append(f"HATA: {label} 'chain' görselinde 'photos' uzunluğu 'steps' ile aynı olmalı ({len(photos)} != {len(steps)}).")
            for i, item in enumerate(photos):
                errors.extend(_photo_errors(label, f"chain.photos[{i}]", item))
    return errors


def _number_errors(label, n):
    if not isinstance(n, dict):
        return [f"HATA: {label} 'number' görselinde 'number' alanı {{\"value\", \"unit\", \"label\"}} nesnesi olmalı."]
    errors = []
    value = n.get("value")
    if type(value) not in (int, float) or not 0 <= value <= 999999999:
        errors.append(f"HATA: {label} 'number' görselinde 'value' 0 ile 999999999 arasında bir sayı olmalı.")
    for key, limit in (("label", 30), ("unit", 12)):
        text = n.get(key, "" if key == "unit" else None)
        if not isinstance(text, str) or (key == "label" and not text.strip()) or len(text) > limit:
            errors.append(f"HATA: {label} 'number' görselinde '{key}' en çok {limit} karakter olmalı{' ve boş olmamalı' if key == 'label' else ''}.")
    return errors


def validate_cinema(scenes):
    """Sinema ve kadraj denetimi; build ve dosya kontrolünün ortak kapısı."""
    import scene_art
    errors = []
    second_scenes = []
    for idx, s in enumerate(scenes if isinstance(scenes, list) else []):
        if not isinstance(s, dict):
            continue
        label = f'[{s.get("id", idx + 1)}]'
        support = s.get('support')
        plan = s.get('visual_plan')
        if isinstance(plan, dict) and 'second_prompt' in plan:
            second_scenes.append(label)
            if s.get('layout') != 'sinema':
                errors.append(f'HATA: {label} second_prompt yalnız sinema düzeninde kullanılır.')
        if isinstance(support, dict) and 'second_src' in support and s.get('layout') != 'sinema':
            errors.append(f'HATA: {label} second_src yalnız sinema düzeninde kullanılır.')
        if isinstance(support, dict) and 'shots' in support:
            if s.get('layout') != 'sinema' and support.get('presentation') != 'scene':
                errors.append(f'HATA: {label} shots presentation scene gerektirir.')
            shots = support['shots']
            if not isinstance(shots, list) or len(shots) > 5:
                errors.append(f'HATA: {label} shots en fazla 5 kadraj içeren liste olmalı.')
            else:
                previous = -1
                duration = s.get('dur', s.get('speech'))
                for i, shot in enumerate(shots):
                    if not isinstance(shot, dict) or set(shot) != {'at', 'x', 'y', 'scale'}:
                        errors.append(f'HATA: {label} shots kadrajı at/x/y/scale içermeli.')
                        continue
                    focus = {k: v for k, v in shot.items() if k != 'at'}
                    if scene_art.validate_focus(focus):
                        errors.append(f'HATA: {label} shots odağı x/y 0–100, scale 1–1.35 olmalı.')
                    at = shot['at']
                    if (not scene_art.number(at, 0, float('inf')) or at <= previous or
                            (i == 0 and at != 0) or
                            (scene_art.number(duration, 0, float('inf')) and at >= duration)):
                        errors.append(f'HATA: {label} shots at ilk kadrajda 0, sonra artan sahne içi saniye olmalı.')
                    else:
                        previous = at
    if len(second_scenes) > 1:
        errors.append(f'HATA: ikinci resim videoda en çok 1 sahnede olabilir (görsel kotası): {", ".join(second_scenes)}.')
    return errors


def validate_variety(scenes):
    """Anlatım çeşitliliği: layout/komur/fx/vs değerleri (hata) ve tekdüzelik (uyarı)."""
    from layouts import FX, KOMUR, LAYOUTS, MAX_FX, layout_of
    from layouts import has_cinema_media
    errors, warnings = validate_cinema(scenes), []
    warnings += [f"UYARI: [{s.get('id', '?')}] sinema düzeninin gerçek görseli yok; sahne normal düzende gösterilecek."
                 for s in scenes if isinstance(s, dict) and s.get('layout') == 'sinema' and not has_cinema_media(s)]
    valid = [s for s in scenes if isinstance(s, dict)]
    for idx, s in enumerate(scenes):
        if not isinstance(s, dict):
            continue
        sid = s.get("id")
        label = f"[{sid}]" if sid is not None else f"[sahne_{idx + 1}]"
        if "layout" in s and s["layout"] not in LAYOUTS:
            errors.append(f"HATA: {label} Bilinmeyen layout {s['layout']!r}. Seçenekler: {', '.join(LAYOUTS)}.")
        if "komur" in s and s["komur"] not in KOMUR:
            errors.append(f"HATA: {label} Bilinmeyen komur {s['komur']!r}. Seçenekler: {', '.join(KOMUR)}.")
        if "fx" in s:
            fx = s["fx"]
            if not isinstance(fx, list):
                errors.append(f"HATA: {label} 'fx' bir liste olmalı (en fazla {MAX_FX} efekt).")
            else:
                for f in fx:
                    if f not in FX:
                        errors.append(f"HATA: {label} Bilinmeyen fx {f!r}. Seçenekler: {', '.join(FX)}.")
                if len(fx) > MAX_FX:
                    errors.append(f"HATA: {label} 'fx' en fazla {MAX_FX} efekt içerebilir ({len(fx)} verilmiş).")
        if s.get("visual") == "vs":
            errors.extend(_vs_errors(label, "a", s.get("a")))
            errors.extend(_vs_errors(label, "b", s.get("b")))
        if s.get("visual") == "number":
            errors.extend(_number_errors(label, s.get("number")))
        if s.get("visual") == "chain":
            errors.extend(_chain_errors(label, s.get("steps"), s["photos"] if "photos" in s else _MISSING))

    return errors, warnings


def validate_style(data, banned):
    """Anlatım tarzı: yoksa hata değil (eski taslaklar); varsa bilinen ve son videolarda kullanılmamış olmalı."""
    from styles import STYLES  # check_scenes.py ile aynı klasörde

    if not isinstance(data, dict) or "style" not in data:
        return []
    style = data["style"]
    options = ", ".join(s for s in STYLES if s not in banned)
    if not isinstance(style, str) or style not in STYLES:
        return [f"HATA: Bilinmeyen tarz {style!r}. Seçenekler: {options}."]
    if style in banned:
        return [f"HATA: '{style}' tarzı son videolarda kullanıldı; başka bir tarz seç. Seçenekler: {options}."]
    return []


def validate_bg(data):
    """Arka plan görseli: sahnede 'bg' (İngilizce, en çok 4 kelime, ASCII); kökte yalnız 'bg': false olabilir."""
    if not isinstance(data, dict):
        return [], []
    errors, warnings = [], []
    root_off = data.get("bg") is False
    if "bg" in data and not root_off:
        errors.append("HATA: Kökteki 'bg' yalnızca false olabilir (arka plan görsellerini kapatır); görseli sahnelere yaz.")
    scenes = [s for s in (data.get("scenes") if isinstance(data.get("scenes"), list) else []) if isinstance(s, dict)]
    for s in scenes:
        if "bg" not in s:
            continue
        v, sid = s["bg"], s.get("id", "?")
        if not isinstance(v, str) or not v.strip():
            errors.append(f"HATA: [{sid}] 'bg' boş olmayan bir metin (İngilizce ikon sorgusu) olmalı.")
        elif len(v.split()) > 4:
            errors.append(f"HATA: [{sid}] 'bg' en fazla 4 kelime olmalı (1-3 kelimelik somut bir nesne yaz).")
        elif not v.isascii():
            errors.append(f"HATA: [{sid}] 'bg' İngilizce olmalı (ASCII dışı harf var): {v!r}.")
    if len(scenes) >= 3 and not root_off and not any(s.get('bg') or s.get('stage') or s.get('support') for s in scenes):
        warnings.append("UYARI: arka plan görseli yok: hiçbir sahnede 'bg' yok, arka plan konudan habersiz kalacak.")
    return errors, warnings


def validate_music(data):
    """Arka plan müziği: kökte music.mood (İngilizce arama sorgusu) zorunlu değil ama beklenir; varsa geçerli olmalı."""
    if not isinstance(data, dict):
        return [], []
    errors = []
    if "music" not in data:
        return [], ["UYARI: Kökte 'music' yok: müzik yok, video yalnız seslendirmeyle çıkacak."]
    m = data["music"]
    if not isinstance(m, dict):
        errors.append("HATA: 'music' bir nesne değil: {\"mood\": \"<İngilizce arama sorgusu>\"} olmalı.")
    else:
        if not isinstance(m.get("mood"), str) or not m["mood"].strip():
            errors.append("HATA: [music] 'mood' boş olmayan bir metin (İngilizce müzik arama sorgusu) olmalı.")
        vol = m.get("volume_db")
        if vol is not None and (isinstance(vol, bool) or not isinstance(vol, (int, float))):
            errors.append("HATA: [music] 'volume_db' sayı olmalı (ör. -20).")
    if "sfx" in data and not isinstance(data["sfx"], bool):
        errors.append("HATA: Kökte 'sfx' true ya da false olmalı.")
    scenes = data.get("scenes")
    for s in scenes if isinstance(scenes, list) else []:
        if isinstance(s, dict) and "sfx" in s and not isinstance(s["sfx"], bool):
            errors.append(f"HATA: Sahne '{s.get('id')}' 'sfx' alanı true ya da false olmalı.")
    return errors, []


PLATFORMS = ("youtube", "tiktok", "instagram")


def validate_post(data):
    """Paylaşım metni: tek başlık (≤100, YouTube sınırı) + açıklama, platform başına etiket listesi.
    Yoksa yalnız uyarı (eski taslaklar render olabilsin); bozuksa hata."""
    if not isinstance(data, dict) or "post" not in data:
        return [], ["UYARI: Kökte 'post' yok: başlık/açıklama dosyası yazılmayacak."]
    post = data["post"]
    if not isinstance(post, dict):
        return ["HATA: 'post' bir nesne değil."], []
    errors, warnings = [], []
    title = post.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.append("HATA: [post] 'title' boş.")
    elif len(title) > 100:
        errors.append(f"HATA: [post] 'title' {len(title)} karakter; en fazla 100 olmalı.")
    desc = post.get("description")
    if not isinstance(desc, str) or not desc.strip():
        errors.append("HATA: [post] 'description' boş.")
    tags = post.get("tags")
    tags = tags if isinstance(tags, dict) else {}
    for p in PLATFORMS:
        lst = tags.get(p)
        if not isinstance(lst, list) or not lst or not all(isinstance(t, str) and t.strip("# ") for t in lst):
            errors.append(f"HATA: [post] '{p}' etiketleri boş olmayan bir liste olmalı.")
            continue
        seen = set()
        for t in lst:
            if " " in t.strip():
                errors.append(f"HATA: [post] '{p}' etiketinde boşluk var: '{t}'.")
            key = turkish_lower(t.strip().lstrip("#"))
            if key in seen:
                warnings.append(f"UYARI: [post] '{p}' etiketlerinde tekrar: '{t}'.")
            seen.add(key)
    return errors, warnings


def check_scenes_file(file_path, banned=(), require_world=False, banned_styles=(), require_visual_plan=False):
    """scenes.json dosyasını okuyup tüm kontrolleri yürütür."""
    path = Path(file_path)
    if not path.is_file():
        print(f"HATA: Dosya bulunamadı: {path}")
        print("1 hata, 0 uyarı")
        return 1

    try:
        # utf-8-sig: Windows araçlarının eklediği BOM'u da kabul et
        with open(path, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        print(f"HATA: Geçersiz JSON dosyası: {e}")
        print("1 hata, 0 uyarı")
        return 1
    except Exception as e:
        print(f"HATA: Dosya okunamadı: {e}")
        print("1 hata, 0 uyarı")
        return 1

    errors = []
    warnings = []

    # 1. Kök kontrolleri
    errors.extend(validate_root(data))
    import narration
    errors.extend(narration.validate(data))
    import supporting
    import blocking
    import storytelling
    import direction
    errors.extend(supporting.validate(data))
    if require_visual_plan:
        import visuals
        errors.extend(visuals.required_plans(data))
    errors.extend(blocking.validate(data))
    errors.extend(direction.validate(data))
    import delivery,sfx
    errors.extend(delivery.validate(data))
    errors.extend(sfx.validate(data))
    warnings.extend(direction.continuity_warnings(data))
    story_errors, story_warnings = storytelling.validate(data)
    errors.extend(story_errors)
    warnings.extend(story_warnings)
    if isinstance(data, dict):
        warnings.extend(narration.editorial_warnings(data))

    # 2. slug formatı kontrolü
    errors.extend(validate_slug(data))

    # 2b. Görsel dünya
    errors.extend(validate_world(data, list(banned), require_world))
    errors.extend(validate_style(data, list(banned_styles)))

    music_errors, music_warnings = validate_music(data)
    errors.extend(music_errors)
    warnings.extend(music_warnings)

    bg_errors, bg_warnings = validate_bg(data)
    errors.extend(bg_errors)
    warnings.extend(bg_warnings)

    # 2c. Paylaşım metni (başlık, açıklama, platform etiketleri)
    post_errors, post_warnings = validate_post(data)
    errors.extend(post_errors)
    warnings.extend(post_warnings)

    # 3. Çıktı klasöründeki mevcut videolarla çakışma (tekrar eden slug / NN) kontrolü
    warnings.extend(validate_output_slug(data, file_path=path))

    # 4. Sahne seviyesindeki kontroller
    if isinstance(data, dict) and isinstance(data.get("scenes"), list):
        scene_errors, scene_warnings = validate_scenes(data["scenes"])
        errors.extend(scene_errors)
        warnings.extend(scene_warnings)
        variety_errors, variety_warnings = validate_variety(data["scenes"])
        errors.extend(variety_errors)
        warnings.extend(variety_warnings)
        errors.extend(validate_cliches(data["scenes"]))
        tag_errors, tag_warnings = validate_inline_tags(data["scenes"])
        errors.extend(tag_errors)
        warnings.extend(tag_warnings)
        tone_errors, tone_warnings = validate_tones(data["scenes"])
        errors.extend(tone_errors)
        warnings.extend(tone_warnings)

    for err in errors:
        print(err)
    for warn in warnings:
        print(warn)

    print(f"{len(errors)} hata, {len(warnings)} uyarı")
    return 1 if errors else 0


def main():
    setup_encoding()
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", default=str(Path(__file__).resolve().parent / "scenes.json"))
    ap.add_argument("--banned", default="", help="virgülle ayrılmış yasaklı dünyalar (son videolar)")
    ap.add_argument("--banned-styles", default="", help="virgülle ayrılmış yasaklı anlatım tarzları (son videolar)")
    ap.add_argument("--require-world", action="store_true", help="world alanı zorunlu")
    ap.add_argument('--require-visual-plan', action='store_true', help='Yeni Gemini taslağında konuya özel görsel planı zorunlu')
    args = ap.parse_args()
    banned = [b for b in args.banned.split(",") if b]
    banned_styles = [b for b in args.banned_styles.split(",") if b]
    exit_code = check_scenes_file(Path(args.path), banned, args.require_world, banned_styles, args.require_visual_plan)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
