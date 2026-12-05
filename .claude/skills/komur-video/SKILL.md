---
name: komur-video
description: Use when making, revising, rendering or checking a Kömür video from Claude Code - "Kömür videosu yap", yeni video, senaryo/kanca düzeltme, render, kapak, çıktıyı denetleme.
---

# Kömür videosu

Kurallar burada tekrarlanmaz. Üretim kuralları `CLAUDE.md`, anlatım ve kanca kuralları `app/prompts/story-guide.md`. Uygulama (`Video Yap.bat`) senaryoyu Gemini ile yazar; bu akış Claude Code'dan elle üretim içindir.

## Sıra

1. `CLAUDE.md` ve `app/prompts/story-guide.md` oku. Mevcut `scenes.json` açık bir taslaksa üzerine yazmadan sor.
2. `scenes.json`: yeni `slug`, `world`, `style` (son videolarınkinden farklı), sahneler. Her rakam ve iddia için kaynağı kullanıcıya göster; kaynağı yoksa çıkar.
3. Kural denetimi (render bunun tamamını çalıştırmaz):
   `python check_scenes.py --require-world`
   `python -c "import json,editorial;[print(n['message']) for n in editorial.review(json.load(open('scenes.json',encoding='utf-8-sig')))['notes']]"`
4. Ses: `python build.py --preview` ElevenLabs kredisi harcayabilir; kullanıcı onayı olmadan yeni okuma (`--new-take` dahil) üretme.
5. `python build.py --render`
6. Aşağıdaki çıktı kontrolü. Bitmeden "bitti" deme.

## Çıktı kontrolü

Render sonunda yazılan `UYARI:` satırlarını oku (rapor dosyası silinir, tek yer orası). Uyarı olmasa da videoya kendin bak. Kareleri geçici klasöre çıkar (çıktı klasörüne değil):

| Kontrol | Nasıl |
|---|---|
| İlk kare boş/koyu değil, konu görünüyor | `ffmpeg -i V.mp4 -frames:v 1 ilk.png`, resmi aç |
| Siyah/boş aralık yok | `ffmpeg -i V.mp4 -an -vf blackdetect=d=0.12:pix_th=0.02:pic_th=0.995 -f null -` |
| Ekrandaki rakam ve adlar metinle ve kaynakla aynı | her sahneden bir kare (`-ss <sn> -frames:v 1`), tek tek karşılaştır |
| Art arda sahneler aynı düzen ve hareketi yinelemiyor | aynı karelerde `layout`, `komur`, `fx` yan yana bak (dünya geçişi sabittir, sorun değil) |
| Altyazı ve başlık taşmıyor, çakışmıyor | aynı kareler |
| Kapak okunur | `<slug>-kapak.png` aç |

Sesi duyamazsın: tonlama, telaffuz ve müzik seviyesi için kullanıcıdan dinlemesini iste, onay uydurma.

## Hata tekrarlarsa

Aynı hata ikinci kez çıkarsa not yazma: `check_scenes.py`, `editorial.py` ya da `delivery.py` içine testli bir kontrol eklemeyi öner.

## Denetim

Büyük değişiklikte kareleri ve metni temiz bağlamlı ayrı bir ajana tek tur denetlet; döngüye sokma.
