# Windows'ta devam etme rehberi

Bu repo Mac'te yaptığımız her şeyi taşır: Kömür video projesi, ilk video ve Claude Code kota ayarları. Windows'ta yapman gereken 3 adım var, gerisini `windows\kurulum.ps1` kendisi yapar.

## Senin yapacakların (bir kere)

PowerShell'i aç ve sırayla çalıştır:

**1. Git ve GitHub aracını kur** (zaten varsa atla), sonra PowerShell'i kapatıp yeniden aç:

```powershell
winget install -e --id Git.Git; winget install -e --id GitHub.cli
```

**2. GitHub'a giriş yap ve projeyi indir** (repo gizli, bu yüzden giriş şart; tarayıcı açılır, `sushikiddo` hesabıyla onayla):

```powershell
gh auth login --web
gh repo clone sushikiddo/komur-video $HOME\Projects\komur-video
```

**3. Kurulum betiğini çalıştır:**

```powershell
powershell -ExecutionPolicy Bypass -File $HOME\Projects\komur-video\windows\kurulum.ps1
```

Seslendirme için bu Windows hesabında VoiceStudio ve `%USERPROFILE%\KomurSes\studio.py` yerel yürütücüsü gerekir. Mevcut Kömür PC’de kurulu yedi sesi `%USERPROFILE%\KomurSes\VoiceStudio-Oku.cmd` ile deneyebilirsin. Yeni bir makine hazırlıyorsan [VoiceStudio Windows kurulumuna](https://github.com/debpalash/VoiceStudio/blob/main/docs/install/windows.md) ve Kömür ses yürütücüsünün taşınması için Beyin’deki Kömür yerel ses notuna bak.

Bitince Claude uygulamasını kapatıp aç. Code sekmesinde klasör olarak `Projects\komur-video`'yu seç.

## Betiğin otomatik yaptıkları

| Ne | Neden |
|---|---|
| Python, ffmpeg, Node.js, Git yoksa kurar | Video üretmek için gerekli |
| `PYTHONUTF8=1` ayarlar | Türkçe karakterler Windows'ta bozulmasın |
| D diski varsa `KOMUR_OUT=D:\Kömür Video` ayarlar | Bitmiş videolar C yerine D diskine kaydedilsin |
| `settings.json`'a 3 ayar ekler (önce yedek alır, diğer ayarlarına dokunmaz) | Kota tasarrufu (aşağıda) |
| claude-mem ve ECC eklentilerini kapatır | Mac'te de kapalı; her mesaja ekstra yük bindiriyorlardı |
| `CLAUDE.md`'ye alt ajan kuralını ekler (varsa eklemez) | Alt ajanlar ucuz modelle, en fazla 2 tane |
| `handoff` ve `teach` skill'lerini kopyalar | "bu konuşma uzadı" deyince kendiliğinden devretsin |
| HyperFrames skill'lerini kurar (`npx hyperframes skills update`) | Claude yeni sahne/görsel tasarlarken `/hyperframes` kurallarını bilsin |
| VoiceStudio yürütücüsünü kontrol eder | Yerel seslendirme için |

Eklenen ayarlar:

- `ENABLE_TOOL_SEARCH=true`: Araçlar gerektiğinde yüklenir, hepsi her mesajda gönderilmez.
- `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=50`: Konuşma yarı dolunca otomatik özetlenir, şişmez.
- `CLAUDE_CODE_SUBAGENT_MODEL=claude-sonnet-5-5`: Alt ajanlar pahalı Opus yerine Sonnet ile çalışır.

Geri almak istersen `%USERPROFILE%\.claude\` içindeki `settings.json.yedek-…` dosyasını `settings.json` yap.

## Kontrol

Yeni bir oturumda şunu yaz: *"settings.json'daki env ayarlarını ve CLAUDE.md'deki alt ajan kuralını göster"*. Üç ayar ve kural görünmeli. Sonra *"bu konuşma uzadı"* de; handoff skill'i devreye girmeli.

## Yeni video yapmak

Claude'a şöyle de: *"komur-video'da yeni video yap, konu: …"*. Projedeki `CLAUDE.md` bütün kuralları Claude'a anlatıyor, Mac'teki gibi devam eder. Bitmiş videolar Windows'ta `D:\Kömür Video` klasörüne, Mac'te `out/` klasörüne düşer.

Mac ile Windows arasında senkron kalmak için Claude'a işe başlarken *"önce pull yap"*, bitince *"GitHub'a gönder"* demen yeterli.

## Bu konuşmada neler yaptık

- **Token tasarrufu:** Skill'leri silmedik. Her mesajda sadece tek satırlık açıklamaları yükleniyor, içerikleri ancak gerekince açılıyor. `handoff` artık "bu konuşma uzadı / yeni sohbete taşı / devret" gibi sözlerle kendiliğinden çalışıyor.
- **Yeni skill'ler (mattpocock/skills):** `handoff`, `teach` ve `git-guardrails` kuruldu. git-guardrails'in kancası istediğin gibi **kapalı** bırakıldı, Windows'a da taşınmadı.
- **İş modeli:** Oturduğun yerden YouTube Shorts / Instagram Reels için Avenox tarzı Türkçe yapay zekâ anlatım videoları. Maskot Kömür.
- **Video hattı:** HyperFrames (HTML + GSAP) ile 1080x1920 video, kelime zamanlamalı altyazı ve göz kırpan, konuşan Kömür. Tek komutla ses + render + kapak.
- **Ses:** VoiceStudio ile yedi yerel ses kullanılıyor. Türkçe sayılar okunmadan önce yazıya çevriliyor.
- **İlk video:** `out\01-kota-bitti.mp4` (33 sn, "Claude Code kotam 2 günde bitti") ve kapağı.
- **Düzen:** Proje `Projects`'e taşındı, `.hyperframes` silindi. Render sonrası ara dosyalar kendiliğinden temizleniyor, sadece bitmiş videolar ve ses önbelleği kalıyor.
- **Windows:** Kota ayarları rehberi claude.ai'de de duruyor: https://claude.ai/artifact/PSEonCCuNynVpacRt99M9B. Bu repo ve betik o rehberin otomatik hali.

## Bilinmesi gerekenler

- Betik Windows'ta çalıştırıldı ve ayarlar doğrulandı (26 Kasım 2026). Hata verirse çıktısını Claude'a yapıştır.
- Windows’ta `python build.py --render` çalışır. Mac’ten yapılan seslendirme de SSH üzerinden Windows’taki VoiceStudio motorunu kullanır.
- Kalıcı ses önbelleği (`.voice-cache/`) git’e girmez. Aynı ses ve metin yeniden işlendiğinde kayıt kullanılır. Hazır kompozisyonu yeniden render etmek için `npx hyperframes render` yeterli (`index.html` ve `assets\voice.m4a`).
- Mac'teki Claude hafızası Windows'a geçmez; proje bilgisi bunun yerine repodaki `CLAUDE.md`'de duruyor.
- `ANTHROPIC_BASE_URL` (Caveman proxy) ayarına dokunulmadı. Windows'ta Caveman zaten kurulu.
