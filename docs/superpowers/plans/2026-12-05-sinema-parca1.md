# Sinema parça 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (steps use checkbox syntax). İcracı Neon (`agy`), denetçi ana Claude.

**Goal:** `sinema` düzeninde sahne görselini 1080x1920 tam ekran yapmak ve 2–3 sn'lik kadraj kesmeleriyle sürekli yavaş hareket ettirmek.

**Architecture:** `layouts.py`'ye `sinema` düzeni ve saf bir `auto_shots` fonksiyonu eklenir; `supporting.py` `support.shots` için işaretleme/JS üretir; `check_scenes.py` doğrular. `layout`/`shots` yoksa HTML birebir aynı kalır.

**Tech Stack:** Python, GSAP (HyperFrames), pytest.

**Spec:** `docs/superpowers/specs/2026-12-05-sinema-parca1-design.md`

## Global Constraints
- Yeni alanlar isteğe bağlı; olmayan sahnenin HTML'i değişmez (test şart).
- Yeni görsel/resim üretimi ve TTS çağrısı yok; Gemini model ayarlarına dokunma.
- `scene_art.validate_focus` sınırları: x/y 0–100, scale 1–1.35. Kadraj bu sınırlarda kalır.
- Metin/koda Türkçe kısa yorum; mevcut kod stiline uy (CLAUDE.md).
- Dokunulacak dosyalar: `layouts.py`, `supporting.py`, `build.py` (yalnız gerekirse), `check_scenes.py`, `tests/`. Başka dosyaya dokunma; `assets/support/*`, `avenox-100-video.md` dokunma.

## Review Focus
- `shots` boş liste ya da tek kadraj: hata vermeden çalışır.
- Çok kısa sahne (<2 sn): tek kadraj, kesme yok.
- Görseli olmayan sahnede `layout: sinema`: HATA.
- Aynı yönde art arda kadraj: otomatik üretimde yönler zıt.
- Eski sahne (layout/shots yok): HTML ve JS değişmez.

### Task 1: Kadraj üretimi ve doğrulama (saf mantık)
**Files:** Modify `layouts.py`, `scene_art.py` değil (yalnız `layouts.py` + `check_scenes.py`); Test `tests/test_cinema_shots.py`
**Interfaces:**
- Produces: `layouts.LAYOUTS` içine `"sinema"`; `LAYOUT_DESC["sinema"]`; `DEFAULT_KOMUR["sinema"]="kose"`; `layouts.auto_shots(scene: dict) -> list[dict]` (her öğe `{"at": float, "x": float, "y": float, "scale": float}`, `at` sahne başından saniye, ilki 0); `layouts.shots_of(scene) -> list[dict]` (`support.shots` varsa onu, yoksa `auto_shots`); `layouts.has_card` sinema için False.
- [ ] Önce başarısız testler: `auto_shots` süre 2.4 sn → 1 kadraj; 7 sn → 3 kadraj, aralık 2–3 sn, en çok 5; x sırası 25→50→75 ve scale 1.15→1.35 arası, `validate_focus` geçer; ardışık yönler zıt (x artışı ardışık kadrajlarda yön değiştirir: sol→sağ sonra sağ→sol hareket); `layout` yok sahne için `shots_of` boş; `sinema` bilinen layout.
- [ ] Çalıştır, FAIL gör. Uygula; PASS gör.
- [ ] `check_scenes.py`: `layout: sinema` görselsiz sahnede HATA; `shots` elemanı sınır dışı/`at` artmıyor/>5 → HATA. Testleri ekle (FAIL→PASS).
- [ ] Commit.

### Task 2: Tam ekran işaretleme ve kadraj hareketi
**Files:** Modify `supporting.py`, gerekirse `build.py`; Test `tests/test_cinema_render.py`
**Interfaces:**
- Consumes: Task 1 `layouts.shots_of`, `layout_of`.
- Produces: `sinema` sahnesinde `.support` `inset:0` (1080x1920), `object-fit: cover` görsel, üstte/altta okunurluk gradyanı, başlık üstte küçük şeritte, altyazı alt üçte birde, Kömür `kose`. `supporting.animation` her kadraj için `tl.fromTo(".support-frame", ... transformOrigin x% y%, scale a→b, ease "none")` ve kadraj sınırlarında sert kesme (`tl.set`).
- [ ] Önce başarısız testler: sinema sahnesi HTML'inde tam ekran sınıfı var; JS'te kadraj sayısı kadar hareket var ve kesme zamanları `at` değerleri; `layout`/`shots` olmayan sahnenin `scene_html` ve `supporting.animation` çıktısı değişmeden aynı (karşılaştırma için mevcut çıktıyı test içinde sabitle).
- [ ] Uygula (mevcut `presentation: "scene"` ve `story-film` CSS'ini yeniden kullan; çoğaltma). Mevcut tüm testler (`pytest -q`) geçmeli.
- [ ] Commit.

### Task 3: Prova
- [ ] Sahne düzenlemesi için `tools/world_preview.py` değil `python build.py --preview` ile `21-…` yerine yeni bir sessiz prova: `anlatim_demo`-tipi küçük bir `scenes` örneği kullan (ses kredisi harcama). Üç sahneden kare al (`npx hyperframes snapshot --at ...`) ve en az bir sahnede iki kadrajı kanıtla. Kareleri `docs/` içine değil, scratchpad'e koy.
- [ ] Sonucu raporla; çapraz solma/sert kesme denemesi sonucunu yaz.
