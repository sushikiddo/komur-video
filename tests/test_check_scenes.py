"""
check_scenes.py için birim ve entegrasyon testleri.
Yeni uyarı kurallarını (proje iddiası, kesin ifadeler, tekrar eden slug/NN)
ve exit kodlarını (hata exit 1, sadece uyarı exit 0) doğrular.
"""

import json
from pathlib import Path
import sys

# Testlerin projeyi bulabilmesi için çalışma dizinini sys.path'e ekle
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from check_scenes import (
    check_scenes_file,
    turkish_lower,
    validate_output_slug,
    validate_scenes,
)


# ============================================================================
# 1. Kural Testleri: Kanal / Video / Proje Hakkında İddia
# ============================================================================


def test_proje_iddiasi_tetiklenen():
    """'bu video', 'bu kanal', 'bu videoyu', 'bu kanalın', 'videoyu yapan', 'biz ... yaptık' uyarı üretir."""
    scenes = [
        {
            "id": "s1",
            "head": ["BAŞLIK 1"],
            "text": "Bu kanalın tarzı da böyle oturdu.",
        },
        {
            "id": "s2",
            "head": ["BAŞLIK 2"],
            "text": "Bu videoyu izleyenler yöntemi anlar.",
        },
        {
            "id": "s3",
            "head": ["BAŞLIK 3"],
            "text": "Biz bu tasarımı kendimiz yaptık.",
        },
        {
            "id": "s4",
            "head": ["BAŞLIK 4"],
            "text": "Videoyu yapan kişi tekniği gösteriyor.",
        },
    ]
    errors, warnings = validate_scenes(scenes)
    assert errors == []
    assert len(warnings) == 4

    # Her uyarının id, yakalanan ifade ve mesajı içerdiğini doğrula
    assert "[s1]" in warnings[0]
    assert "Bu kanalın" in warnings[0]
    assert "proje hakkındaki iddiayı doğrula" in warnings[0]

    assert "[s2]" in warnings[1]
    assert "Bu videoyu" in warnings[1]
    assert "proje hakkındaki iddiayı doğrula" in warnings[1]

    assert "[s3]" in warnings[2]
    assert "Biz bu tasarımı kendimiz yaptık" in warnings[2]
    assert "proje hakkındaki iddiayı doğrula" in warnings[2]

    assert "[s4]" in warnings[3]
    assert "Videoyu yapan" in warnings[3]
    assert "proje hakkındaki iddiayı doğrula" in warnings[3]


def test_proje_iddiasi_tetiklenmeyen():
    """İddia kalıbı içermeyen sahne metinleri uyarı üretmez."""
    scenes = [
        {
            "id": "temiz",
            "head": ["GENEL KONU"],
            "text": "Yapay zekâ sıfatları zor anlar ama ritmi hemen yakalar.",
        }
    ]
    errors, warnings = validate_scenes(scenes)
    assert errors == []
    assert warnings == []


def test_proje_iddiasi_turkce_buyuk_kucuk_harf():
    """Türkçe İ/i ve I/ı dönüşümleriyle büyük harfli metinlerde de iddia yakalanır."""
    scenes = [
        {
            "id": "turkce_i",
            "head": ["TEST"],
            "text": "BU VİDEOYU BİZ YAPTIK.",
        },
        {
            "id": "turkce_noktasiz_i",
            "head": ["TEST"],
            "text": "BU KANALIN KURALLARI AÇIKTIR.",
        },
    ]
    errors, warnings = validate_scenes(scenes)
    assert errors == []
    # 1. sahnede 'BU VİDEOYU' ve 'BİZ YAPTIK' olmak üzere iki iddia yakalanmalı
    s1_warnings = [w for w in warnings if "[turkce_i]" in w]
    assert len(s1_warnings) == 2
    assert any("BU VİDEOYU" in w for w in s1_warnings)
    assert any("BİZ YAPTIK" in w for w in s1_warnings)

    s2_warnings = [w for w in warnings if "[turkce_noktasiz_i]" in w]
    assert len(s2_warnings) == 1
    assert "BU KANALIN" in s2_warnings[0]


# ============================================================================
# 2. Kural Testleri: Kesin / Abartılı İfadeler
# ============================================================================


def test_kesin_ifade_tetiklenen():
    """'asla', 'her zaman', 'herkes', 'hiç kimse', 'garanti', 'kesinlikle' uyarı üretir."""
    scenes = [
        {"id": "c1", "head": ["H1"], "text": "Herkes aynı hatayı yapıyor."},
        {"id": "c2", "head": ["H2"], "text": "Bu yöntem kesinlikle çalışır."},
        {"id": "c3", "head": ["H3"], "text": "Asla pes etmeyin."},
        {"id": "c4", "head": ["H4"], "text": "Her zaman tek bir örnek verin."},
        {"id": "c5", "head": ["H5"], "text": "Hiç kimse buna dikkat etmiyor."},
        {"id": "c6", "head": ["H6"], "text": "Başarı artık garanti."},
    ]
    errors, warnings = validate_scenes(scenes)
    assert errors == []
    assert len(warnings) == 6

    expected_words = ["Herkes", "kesinlikle", "Asla", "Her zaman", "Hiç kimse", "garanti"]
    for idx, word in enumerate(expected_words):
        assert f"[c{idx + 1}]" in warnings[idx]
        assert word in warnings[idx]
        assert "abartılı/kesin ifade" in warnings[idx]


def test_kesin_ifade_tetiklenmeyen():
    """Kesin ifade içermeyen sahne metinleri uyarı üretmez."""
    scenes = [
        {
            "id": "temiz",
            "head": ["ÖNERİ"],
            "text": "Sevdiğin tarzda bir metin bul ve yapay zekâya ver.",
        }
    ]
    errors, warnings = validate_scenes(scenes)
    assert errors == []
    assert warnings == []


def test_kesin_ifade_turkce_buyuk_kucuk_harf():
    """Büyük harfli Türkçe karakterler (İ, I) doğru eşleşir."""
    scenes = [
        {
            "id": "caps",
            "head": ["TEST"],
            "text": "HİÇ KİMSE BU KADAR KESİNLİKLE GARANTİ VEREMEZ, HERKES BİLİR.",
        }
    ]
    errors, warnings = validate_scenes(scenes)
    assert errors == []
    # 'HİÇ KİMSE', 'KESİNLİKLE', 'GARANTİ', 'HERKES' yakalanmalı
    assert len(warnings) == 4
    warning_text = " ".join(warnings)
    assert "HİÇ KİMSE" in warning_text
    assert "KESİNLİKLE" in warning_text
    assert "GARANTİ" in warning_text
    assert "HERKES" in warning_text


# ============================================================================
# 3. Kural Testleri: Tekrar Eden Konu (KOMUR_OUT ile Slug ve NN Çakışması)
# ============================================================================


def test_ayni_slug_tetiklenen(tmp_path, monkeypatch):
    """KOMUR_OUT içindeki .mp4 ile aynı slug mevcutsa uyarı üretilir."""
    monkeypatch.setenv("KOMUR_OUT", str(tmp_path))
    existing_file = tmp_path / "05-yapay-zekaya-ornek-goster.mp4"
    existing_file.touch()

    data = {"slug": "05-yapay-zekaya-ornek-goster"}
    warnings = validate_output_slug(data)
    assert len(warnings) == 1
    assert "[slug]" in warnings[0]
    assert "05-yapay-zekaya-ornek-goster" in warnings[0]
    assert "aynı slug" in warnings[0]


def test_ayni_slug_tetiklenmeyen(tmp_path, monkeypatch):
    """KOMUR_OUT içinde farklı slug varsa aynı slug uyarısı üretilmez."""
    monkeypatch.setenv("KOMUR_OUT", str(tmp_path))
    existing_file = tmp_path / "01-baska-bir-konu.mp4"
    existing_file.touch()

    data = {"slug": "05-yapay-zekaya-ornek-goster"}
    warnings = validate_output_slug(data)
    assert warnings == []


def test_ayni_nn_tetiklenen(tmp_path, monkeypatch):
    """Slug farklı olsa bile aynı NN numarası kullanılmışsa uyarı üretilir."""
    monkeypatch.setenv("KOMUR_OUT", str(tmp_path))
    existing_file = tmp_path / "05-eski-bir-video.mp4"
    existing_file.touch()

    data = {"slug": "05-yeni-farkli-konu"}
    warnings = validate_output_slug(data)
    assert len(warnings) == 1
    assert "[slug]" in warnings[0]
    assert "05" in warnings[0]
    assert "aynı NN numarasına" in warnings[0]


def test_ayni_nn_tetiklenmeyen(tmp_path, monkeypatch):
    """NN numarası da slug da farklıysa uyarı üretilmez."""
    monkeypatch.setenv("KOMUR_OUT", str(tmp_path))
    existing_file = tmp_path / "03-baska-bir-video.mp4"
    existing_file.touch()

    data = {"slug": "05-yeni-farkli-konu"}
    warnings = validate_output_slug(data)
    assert warnings == []


# ============================================================================
# 4. Exit Kodu Davranış Testleri
# ============================================================================


def test_exit_code_hatada_exit_1(tmp_path):
    """Hata içeren JSON için check_scenes_file 1 döner."""
    bad_data = {
        "title": "Başlık",
        "slug": "gecersiz_slug",  # NN-kucuk-harf formatında değil
        "scenes": [],
    }
    file_path = tmp_path / "scenes.json"
    file_path.write_text(json.dumps(bad_data, ensure_ascii=False), encoding="utf-8")

    code = check_scenes_file(file_path)
    assert code == 1


def test_exit_code_sadece_uyarida_exit_0(tmp_path, monkeypatch):
    """Hata yokken sadece uyarılar varsa check_scenes_file 0 döner."""
    monkeypatch.setenv("KOMUR_OUT", str(tmp_path))
    valid_with_warnings = {
        "title": "Uyarı Testi",
        "slug": "09-uyari-test-videosu",
        "scenes": [
            {
                "id": "sahne_1",
                "head": ["BAŞLIK"],
                "text": "Herkes bilir ki bu kanalın ilk videosudur.",
                "say": "Herkes bilir ki bu kanalın ilk videosudur.",
            }
        ],
    }
    file_path = tmp_path / "scenes.json"
    file_path.write_text(json.dumps(valid_with_warnings, ensure_ascii=False), encoding="utf-8")

    code = check_scenes_file(file_path)
    assert code == 0


def test_exit_code_temiz_veri_exit_0(tmp_path, monkeypatch):
    """Hata ve uyarı içermeyen temiz dosyada check_scenes_file 0 döner."""
    monkeypatch.setenv("KOMUR_OUT", str(tmp_path))
    clean_data = {
        "title": "Temiz Başlık",
        "slug": "10-temiz-video-basligi",
        "scenes": [
            {
                "id": "s1",
                "head": ["TEMİZ BAŞLIK"],
                "text": "Yapay zekâ sıfatları zor anlar ama ritmi hemen yakalar.",
                "say": "Yapay zekâ sıfatları zor anlar ama ritmi hemen yakalar.",
            }
        ],
    }
    file_path = tmp_path / "scenes.json"
    file_path.write_text(json.dumps(clean_data, ensure_ascii=False), encoding="utf-8")

    code = check_scenes_file(file_path)
    assert code == 0


def test_mevcut_scenes_json_calisir():
    """Depodaki orijinal scenes.json dosyası başarıyla doğrulanır (exit 0)."""
    scenes_path = PROJECT_ROOT / "scenes.json"
    assert scenes_path.is_file()

    code = check_scenes_file(scenes_path)
    assert code == 0


# ============================================================================
# Görsel dünya kuralları
# ============================================================================

import subprocess  # noqa: E402

from check_scenes import validate_world  # noqa: E402


def test_bilinmeyen_dunya_hata():
    errs = validate_world({"world": "yok"}, banned=[], require=False)
    assert len(errs) == 1 and "HATA" in errs[0] and "terminal" in errs[0]


def test_yasakli_dunya_hata():
    errs = validate_world({"world": "neon"}, banned=["neon", "uzay"], require=False)
    assert len(errs) == 1 and "son videolarda kullanıldı" in errs[0]


def test_dunya_zorunluyken_eksik_hata():
    errs = validate_world({}, banned=[], require=True)
    assert len(errs) == 1 and "world" in errs[0]


def test_dunya_zorunlu_degilken_eksik_sorun_yok():
    assert validate_world({}, banned=["gece"], require=False) == []


def test_gecerli_dunya_sorun_yok():
    assert validate_world({"world": "defter"}, banned=["neon"], require=True) == []


def test_cli_banned_ve_require_world(tmp_path):
    p = tmp_path / "scenes.json"
    p.write_text(json.dumps({"title": "T", "slug": "06-deneme", "world": "neon",
                             "scenes": [{"id": "s1", "head": ["A", "B"], "text": "Metin.", "visual": "none"}]}),
                 encoding="utf-8")
    run = lambda *a: subprocess.run([sys.executable, str(PROJECT_ROOT / "check_scenes.py"), str(p), *a],
                                    capture_output=True, text=True, encoding="utf-8")
    assert run().returncode == 0
    bad = run("--banned", "neon,uzay")
    assert bad.returncode == 1 and "son videolarda" in bad.stdout
    p.write_text(p.read_text(encoding="utf-8").replace('"world": "neon", ', ""), encoding="utf-8")
    assert run("--require-world").returncode == 1


def test_validate_world_rejects_non_string_without_crash():
    errs = validate_world({"world": ["neon"]}, banned=[], require=True)
    assert len(errs) == 1 and errs[0].startswith("HATA:")


def test_validate_world_messages_list_only_allowed_worlds():
    unknown = validate_world({"world": "yok"}, banned=["neon", "gece"], require=False)[0]
    banned = validate_world({"world": "neon"}, banned=["neon", "gece"], require=False)[0]
    for msg in (unknown, banned):
        opts = msg.split("Seçenekler:")[1]
        assert "terminal" in opts and "neon" not in opts and "gece" not in opts


def _scene(text):
    return [{"id": "a", "head": ["A", "B"], "visual": "none", "text": text, "say": text}]


def test_digits_on_screen_are_allowed():
    _, warnings = validate_scenes(_scene("Opus 5.6 yüzde %30 daha hızlı."))
    assert not [w for w in warnings if "rakam" in w or "sıra" in w]


def test_ordinal_digit_warns_to_write_in_words():
    _, warnings = validate_scenes(_scene("1. adım kolay."))
    assert any("sıra sayısı" in w for w in warnings)


# ============================================================================
# Paylaşım metni (post): tek başlık + açıklama, platforma göre etiketler
# ============================================================================

from check_scenes import validate_post  # noqa: E402

GOOD_POST = {
    "title": "Claude Code'da ajanlara iş devretmek",
    "description": "Kömür anlatıyor: büyük işi küçük ajanlara böl, sen sadece kontrol et.",
    "tags": {"youtube": ["#Shorts", "#ClaudeCode"], "tiktok": ["#yapayzeka", "#keşfet"],
             "instagram": ["#yapayzeka", "#ai", "#reels"]},
}


def test_post_valid_has_no_errors_or_warnings():
    assert validate_post({"post": GOOD_POST}) == ([], [])


def test_post_missing_only_warns():
    errors, warnings = validate_post({})
    assert errors == []
    assert any("açıklama dosyası" in w for w in warnings)


def test_post_title_over_100_chars_is_error():
    errors, _ = validate_post({"post": {**GOOD_POST, "title": "a" * 101}})
    assert any("100" in e for e in errors)


def test_post_empty_description_is_error():
    errors, _ = validate_post({"post": {**GOOD_POST, "description": "  "}})
    assert any("description" in e for e in errors)


def test_post_each_platform_needs_tag_list():
    tags = {"youtube": ["#Shorts"], "tiktok": "#yapayzeka"}
    errors, _ = validate_post({"post": {**GOOD_POST, "tags": tags}})
    assert any("tiktok" in e for e in errors)
    assert any("instagram" in e for e in errors)


def test_post_tag_with_space_is_error():
    tags = {**GOOD_POST["tags"], "youtube": ["#claude code"]}
    errors, _ = validate_post({"post": {**GOOD_POST, "tags": tags}})
    assert any("boşluk" in e for e in errors)


def test_post_duplicate_tag_on_same_platform_warns():
    tags = {**GOOD_POST["tags"], "tiktok": ["#ai", "ai"]}
    errors, warnings = validate_post({"post": {**GOOD_POST, "tags": tags}})
    assert errors == []
    assert any("tekrar" in w for w in warnings)
