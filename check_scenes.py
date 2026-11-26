"""
scenes.json dosyasını render işlemi öncesinde denetleyen kontrol betiği.
Sahne yapısı, gerekli alanlar, slug formatı ve metin kurallarını doğrular.
Oluşan hataları ve uyarıları standart formatta raporlar.
"""

import json
from pathlib import Path
import re
import sys


def setup_encoding():
    """Windows ve Mac ortamlarında utf-8 çıktı desteği sağlar."""
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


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


def validate_scenes(scenes):
    """Sahneleri tek tek gezerek zorunlu alan, id tekilliği ve metin kurallarını denetler."""
    errors = []
    warnings = []
    seen_ids = set()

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

        # 4. Kontrol: Aynı id birden fazla sahnede var mı?
        if scene_id is not None:
            if scene_id in seen_ids:
                errors.append(f"HATA: [{scene_id}] Aynı 'id' birden fazla sahnede kullanılmış.")
            else:
                seen_ids.add(scene_id)

        # 5. Kontrol: "text" veya "say" içinde rakam (\d) var mı?
        for field in ("text", "say"):
            val = scene.get(field)
            if isinstance(val, str):
                words = re.findall(r"\S+", val)
                for word in words:
                    if re.search(r"\d", word):
                        digits = "".join(re.findall(r"\d", word))
                        warnings.append(
                            f"UYARI: {id_label} '{field}' içinde rakam bulundu: '{digits}' (kelime: '{word}')."
                        )

        # 6. Kontrol: "say" varsa ve "text" ile birebir aynı değilse
        if "say" in scene and scene.get("say") is not None:
            if scene.get("say") != scene.get("text"):
                warnings.append(f"UYARI: {id_label} 'say' alanı 'text' ile birebir aynı değil.")

    return errors, warnings


def check_scenes_file(file_path):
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

    # 2. slug formatı kontrolü
    errors.extend(validate_slug(data))

    # 3-6. Sahne seviyesindeki kontroller
    if isinstance(data, dict) and isinstance(data.get("scenes"), list):
        scene_errors, scene_warnings = validate_scenes(data["scenes"])
        errors.extend(scene_errors)
        warnings.extend(scene_warnings)

    for err in errors:
        print(err)
    for warn in warnings:
        print(warn)

    print(f"{len(errors)} hata, {len(warnings)} uyarı")
    return 1 if errors else 0


def main():
    setup_encoding()
    if len(sys.argv) > 1:
        target = Path(sys.argv[1])
    else:
        target = Path(__file__).resolve().parent / "scenes.json"

    exit_code = check_scenes_file(target)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
