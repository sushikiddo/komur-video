# Kömür video hattı (önce bunu oku)

Onur için Türkçe, dikey (1080x1920) anlatım videoları. Maskot Kömür (kara kedi). Uygulamada fikir/senaryoyu Gemini yazar ve denetler; seslendirme ayrı TTS hattındadır. Mevcut teknoloji/Claude Code serileri korunur; kullanıcı tarafından seçilen tarih ve diğer konular aynı anlatım kurallarıyla işlenebilir. Güncel teknik devir notu `docs/proje-hafizasi.md`, kalıcı üretim rehberi `app/prompts/story-guide.md`.

- Yeni video: `scenes.json` içine metni ve yeni `slug` yaz (02-, 03-…), sonra `python build.py --render` (Mac'te `python3`). Çıktı `<slug>.mp4` + `<slug>-kapak.png` + (kökte `post` varsa) `<slug>-aciklama.txt` (tek başlık/açıklama, etiketler YouTube/TikTok/Instagram'a göre ayrı): `KOMUR_OUT` ortam değişkeni varsa oraya (Windows'ta `D:\Kömür Video`), yoksa `out/` (açıklama yandaki `Kömür Kaynak Video Bilgileri` klasöründe); başarılı üretimden sonra yalnız bu üçü kalır.
- Uygulama: `Video Yap.bat` (veya `python -m app.server`) http://127.0.0.1:8765 açar; fikri yazınca Gemini senaryoyu yazıp denetler, onaydan sonra render eder, Claude kullanılmaz. Kod `app/`, tasarım `docs/superpowers/specs/2026-11-27-video-uygulamasi-design.md`. Ana ekran "Üretim föyü" (2026-12-06, `app/static/auto.js`): fikir seçilince `app/auto.py` (sunucuda durum makinesi, durum `app/draft/auto.json`) yazım + denetim + görseller + sessiz provayı kendiliğinden yapar, **ses onayında durur** (kredi/HATA kontrolü), onaydan sonra render/kapak/açıklama biter; eski 4 sekmeli stüdyo `#studio` ("Metni düzenle"). Kalan kredi için ElevenLabs anahtarında `user_read` izni gerekir; yoksa onay uyarıyla açık kalır. Tasarım `docs/superpowers/specs/2026-12-06-otomatik-akis-ve-sade-ekran-design.md`.
- Yerel sunucu, son HTTP isteğinden 15 dakika sonra süren iş yoksa kapanır. `KOMUR_IDLE_MINUTES` süreyi değiştirir, `0` otomatik kapanmayı devre dışı bırakır.
- Gemini çalıştırıcı ve model (2026-12-02): Windows `tools/gemini-run.ps1` (PowerShell), Mac/Linux `tools/gemini-run.py`; ikisi de projeyle gelir, `KOMUR_GEMINI_RUNNER` ile başka yol verilebilir (`app/procs.py`; 2026-12-05'te kaldırılan `gemini-delegate` skill'ine bağımlılık "Fikir bul" ve senaryo yazımını durdurmuştu). agy 1.5.22 Gemini 3.8'i kaldırdı: yazar artık `gemini-4-hydrogen-medium` (en hafif aile), denetçi `gemini-4-neon-medium`. "Fikir bul" ve sahne yardımcısı (`app/ideas.py` `MODEL`) 2026-12-07'de kullanıcı isteğiyle `gemini-4-neon-high` oldu (Hydrogen'in fikirleri zayıftı). Windows'ta çekince agy "model not recognized" derse `agy models` ile listeye bak, agy'yi güncelle.
- Fikir önerileri Türkiye izleyicisine göre (2026-12-08, `app/prompts/ideas.txt`; TikTok/Instagram'da Türk bilgi hesaplarının en çok izlenenleri gözlendi: davranış etiketi psikoloji, ürkünç gerçekler, "bu gördüğünüz kişi" hikâyesi, ters köşe olay): beş damar (insan/dram, gizem, psikoloji ve ilişkiler, para ve günlük hayat, teknoloji/YZ), Türkiye bağı 2–4 aday (kota değil; 2026-12-10'da "en az 4" kotası müze/arkeoloji yığdığı için gevşetildi, antik buluntu en fazla 1), yazmadan önce 30 ham fikirden gönderme/bedel/ekran testiyle eleme, başlık cevabı vermez, en fazla 2 aday 9–10 puan, storytime kurgusu, güncel siyaset/din/etnik konu yok, Türk kanallarında tükenmiş konular (Hezarfen, Piri Reis-uzaylı, Kız Kulesi…) yasak; puan Türk Reels izleyicisine göre.
- Kapanış (2026-12-08): videolar yarım kalmasın diye iki adım: akıbet (sonunda ne oldu) + 4–10 kelimelik yankı cümlesi; kancadaki cevabı tekrar etmez, yeni soru açmaz (`story-guide.md` madde 9, `writer.txt`, `auditor.txt`). `editorial.py` `ending_closure` danışma kontrolü soru/ama ile biten, 12+ kelimelik ya da kancayı kelime kelime tekrarlayan kapanışı uyarır; anlamca tekrarı yakalamaz.
- Görsel yedeği ChatGPT (`codex exec`, `image_generation`): üretim sırası arşiv → Gemini → ChatGPT; kota beklemesi `.build/chatgpt-quota.json`, kapatmak için `KOMUR_IMAGE_FALLBACK=off` (`visuals.py`).
- Görsel dünyalar: her video `worlds/` içindeki 29 dünyadan birinde (`scenes.json` kökünde `"world": "<kimlik>"`, yoksa `gece`). Uygulamada Gemini seçer; yakın zamanda kullanılan dünya yeniden seçilebilir, inceleme ekranında değiştirilebilir. Yeni dünyayı `python tools/world_check.py <kimlik>` ile denetle, `tools/world_preview.py` ile önizle. Tasarım `docs/superpowers/specs/2026-11-27-gorsel-dunyalar-design.md`.
- Anlatım çeşitliliği: kökte `"style"` (`styles.py`: klasik, geri-sayim, soru-cevap, mit-gercek, hikaye, once-sonra; son 3 videonun tarzı yasak), sahnede isteğe bağlı `layout` (kart/yan/dev/yakin/ust), `komur` (orta/sol/sag/kose/buyuk/gizli), `fx` (en fazla 2: itis/kayma/parcacik/sarsinti/vurgu) ve `visual: "vs"` (`a`/`b` = {label, text}); değerler `layouts.py`'de, motor `build.py`'de, denetim `check_scenes.py`'de. Yeni düzen/dünya denetimi: `python tools/world_check.py <dünya> anlatim_demo`. Tasarım `docs/superpowers/specs/2026-11-27-anlatim-cesitliligi-design.md`.
- Ses: ElevenLabs Starter planı, Alp (`QKYtglm8EuIgEe3ZmvUj`) + `eleven_v4`. Anahtar `.env` içinde (git'e girmez; anahtarı sohbete yazma/yazdırma).
- Duygu ve özgünlük: sahnede isteğe bağlı `"tone"` (`tones.py`: heyecanli, merakli, saskin, ciddi, fisilti, alayci, gulerek, gizemli, sakin) seste `[excited]` gibi v4 etiketine çevrilir (ekrana/altyazıya girmez), varsayılan stability 0.35 (kökte `voice_settings` ezer); `check_scenes.py` klişe/sayma kalıplarını HATA, ton/etiket/hareket için asgari kota uygulamaz; yeni başlık son 10 videoya benziyorsa uyarı çıkar; metin içine de `[sighs]`, `[gasps]` gibi satır içi etiket konabilir (`tones.INLINE_TAGS`; bilinmeyen HATA, sahnede 3'ten fazlası UYARI; ekrana/altyazıya girmez, yalnız ElevenLabs'e gider); yalnız gerçek sessizlik analiziyle doğrulanmış fazla boşluklar kısaltılır (normal sınır 0.65 sn; cümle sonunda en az 0.9 sn) (kökte `max_pause` ezer), "…" "?" "!" sonrası 1.2 sn'ye kadar korunur; `python build.py --preview` ya da uygulamada "Sesi dinle" tam metnin seçili okumasını final işlemleriyle dener; bölüm seçimi sonradan yerelde kırpılır.
- Kurallar: metni tek parça seslendir (sahne sahne değil, tonlama kopar); sayıları rakamla yaz (ekranda 5.6 görünür, `sayi.py` seste "beş nokta altı" okutur), ekranda "1." gibi sıra rakamı yazma, "Birincisi/İkincisi" sayma sözcüklerinden de kaçın (tekrar eden geçişler yerine konuya özgü bağlantılar kur); sessizlik kesimini gerçek sessizlikle doğrula; loudnorm -14 LUFS.
- Müzik ve efekt: kökte `"music": {"mood": "<İngilizce sorgu>"}` (Gemini yazar); render HeyGen kataloğundan (HyperFrames skill kütüphanesi, `tools/music_fetch.mjs`, Node) parça seçip `assets/music/` altına indirir (git'e girmez), `music.id/name`'i scenes.json'a yazar; son 10 videonun parçaları yasak. `music.py` karışımı yapar: sesin altında ~-20 dB, konuşmayla ducking, giriş/çıkış fade; `"volume_db"` ile değişir. Ses efektleri `assets/sfx/` (Pixabay lisansı, atıf gerekmez), kurallar `sfx.py`'de; yalnız kökte `music` ya da `"sfx": true` varsa çalışır, `"sfx": false` (kök ya da sahne) kapatır. Hata olursa UYARI ile müziksiz render edilir.
- Arka plan görseli: sahnede isteğe bağlı `"bg": "<İngilizce, 1-3 kelimelik somut nesne>"` ("rocket", "padlock"; soyut kavram değil, Gemini yazar, uygulamada sahne başına düzenlenir). Render HeyGen ücretsiz ikon kataloğundan (`tools/bg_fetch.mjs`, Node) 4 ikon alıp `assets/bg/<sorgu>-<i>.png` altına önbellekler (git'e girmez), `bgart.py` doluluğa göre ana ikonu seçip sahnenin arkasına soluk, hareketli katman olarak koyar. Alınamazsa UYARI ile o sahne görselsiz render edilir; kökte `"bg": false` hepsini kapatır; `bg` yoksa HTML eskisiyle birebir aynı. Tasarım `docs/superpowers/specs/2026-11-27-arka-plan-gorselleri-design.md`.
- Dosya yığını olmasın (2026-11-30): üretim başarıyla bitince yalnız video, kapak ve `-aciklama.txt` kalır. Altyazı (.srt/.vtt), `-temiz.mp4`, `-kontrol.json`, platform paketi ve `.studio/work/<iş>` ara dosyaları silinir (`delivery.prune` + `production.Run.tidy`); teslim kaydı yalnız kalan dosyaları gösterir. Başarısız/iptal işte dosyalar kanıt için kalır. Korunur: `.voice-cache/` (yeniden render ses kotası harcamaz), açık taslaklar, kaydedilen favoriler.

- Kancalar (2026-12-05): avenoxai/hook-kutuphanesi (CC BY 4.0) Kömür'e uyarlandı, kurallar `app/prompts/story-guide.md` "Kancalar" bölümünde (yazar/denetçi/onarım istemlerine otomatik girer). Her `hooks[]` alternatifinde isteğe bağlı `mechanism` (`storytelling.MECHANISMS`: zihin-okuma, ortak-dusman, odunc-kanit, isimli-vaat, ters-hukum, merak-boslugu, etiketleme, hikaye-girisi, cerceve, bedel); bilinmeyen değer HATA, aynı mekanizma iki alternatifte UYARI, eski taslak mekanizmasız geçerli. `editorial.py` danışma kontrolleri: `hook_first_word` (selamlaşmayla açma), `hook_ai_signs` (uzun tire, "arasındaki fark bu"), `hook_mechanisms`. Uygulamada açılışlar 3 sütunlu kartlarda, mekanizma seçimi ve "Kanca kapısı" listesiyle. İlk kelime konunun kendisi; kişisel deneyim/rakam kaynaksız yazılmaz.

- Doğal anlatım (paket 1–3): ayrıntılar docs/dogal-anlatim.md. Telaffuz kökte pronunciations, sahnede 1 tabanlı mphasis ve pause_after; kalıcı okumalar .voice-cache/ (git dışı), seçili okuma taslakta oice_take. Önizleme ve render aynı kaydı paylaşır. Ağız son konuşmanın ses enerjisini izler; altyazı anlamlı söz öbeklerine bölünür. Yeni alternatif yalnız kullanıcı isteğiyle üretilir. Gemini model ayarlarını değiştirme.

- Paylaşım (2026-12-08): TikTok/Instagram/YouTube föy tuşları normal Chrome'da yeni sekme açar, `tools/komur-chrome-extension/` eklentisi video/kapak/başlık/açıklamayı doldurup son adımda durur (**Paylaş/Yayınla/Kaydet'e asla basılmaz**); tek seferlik kurulum: `chrome://extensions` → Geliştirici modu → Paketlenmemiş öğe yükle → `tools/komur-chrome-extension`.

## Seylori biçimi

Üretim föyünde [Seylori](docs/seylori-uretim-rehberi.md) seçilince akış hikâyeyi yazar, doğrular, karakter kartını ve planları üretir, **ses onayında durur**. Plan görselleri önce ChatGPT ile (`codex -i kart.png`), kota dolunca aynı karakter kartıyla Gemini ile çizilir (`seylori/gorsel.py`; kota kaydı `.build/chatgpt-quota.json`). İsteğe bağlı HeyGen hareketi alınamazsa görsel efektleri kullanır. Onayda kota kontrol edilir, ardından seslendirme, render ve numaralı teslim gelir. Videoya müzik gömülmez (2026-12-16): müzik Instagram uygulamasında eklenir, web yükleme ekranında müzik seçeneği yok. Teslimde föy, Instagram'da eklenecek 3 parça önerir (`seylori/muzik_oneri.py`): katalog @seylorivideo'nun son 28 Reels'inde gerçekten çalan 13 parça (Jakuzi, Krobak, Balmorhea, Duman…), seçim metindeki konu köklerine göre, son 2 videoda önerilenler sona itilir; her öneride iTunes'un 30 sn'lik kesiti çalınır (`/api/seylori/music-preview/<id>`, önbellek `.build/muzik-onizleme/`). Açıklama platform bölümleriyle kaynak klasörüne yazılır; föydeki TikTok/Instagram/YouTube tuşları eklentiyle doldurur. Durum `GET /api/seylori/status`, işlemler `POST /api/seylori/{start,approve-voice,cancel,retry}`, plan dosyaları `GET /seylori-file/<slug>/<dosya>` üzerinden sunulur. Çalışma alanı `app/draft/seylori/`, üç teslim dosyasının hedefi `KOMUR_OUT` veya `out/` klasörüdür.

# HyperFrames Composition Project

This folder is a [HyperFrames](https://hyperframes.heygen.com) video: HTML, CSS and seekable
animations (GSAP by default) that the `hyperframes` CLI previews in the browser and renders to
MP4.

## Skills — read these first

**Invoke the relevant skill before writing or modifying compositions.** Skills encode framework-specific patterns (e.g., `window.__timelines` registration, `data-*` attribute semantics, shader-compatible CSS rules) that generic web docs don't cover, so compositions written without them break.

**Doing anything with HyperFrames?** Start at `/hyperframes`. Make any video by asking for it; the `/hyperframes` skill carries the contract and the references (each kind of film, story, motion, look, sound, review, captions, overlays). Read it first, especially when there's no project context to orient you.

- `/hyperframes` — read first for any request to make, edit, animate or render a video, motion graphic, captions or overlays. Holds the render contract and the work loop.
- `/hyperframes-cli` — the CLI by job: scaffold, check, look at frames, edit the timeline, preview, render, publish, project history.
- `/hyperframes-registry` — ready-made blocks and components installed as editable source. Search it before hand-building any named visual.
- `/media-use` — get or make any media (music, sound effects, images, voiceover, avatar and generated video, transcripts, cutouts, colour grades) and mix placed audio.
- `/reverse-any-video` — rebuild any video file as an editable HyperFrames project and check it against the original frame by frame (HyperFrames Pro).
- `/style-sampling` — make a new episode on your topic in one of five proven styles (HyperFrames Pro).
- `/figma` — bring a Figma design, frame, logo or brand into a video.
- `/slideshow` — a presentation or pitch deck. Output is a navigable deck, not a rendered MP4.
- `/remotion-to-hyperframes` — bring existing video code or footage into HyperFrames (Remotion first; also Motion Canvas, Lottie, Three.js, canvas, or renders from other tools) and verify it frame by frame against the original.

**Changing how real footage or images look or reveal?** Load `/media-use` and read its `references/media-treatments.md` before editing, even when the request only says dark, flat, boring, retro, private, or “make the reveal cooler.” It governs how footage is treated, never whether media may be used. Use canonical media treatments and seek-safe motion; do not improvise equivalent CSS/SVG filters or overlays.

> **Tailwind v4 projects** (`hyperframes init --tailwind`): see `hyperframes-cli/references/init-and-scaffold.md` (Tailwind).

> **Using a HyperFrames plugin?** Load skills from that installed bundle and follow
> its `hyperframes/references/plugin-installation.md` execution rules. The person updates
> the plugin through its plugin manager; the standalone commands below do not apply.
>
> **Standalone skill missing or stale?** Installing and updating skills is the person's step:
> tell them which skill is missing or stale, and do not run the install yourself. For the user:
> `npx hyperframes skills update <name>` installs/refreshes that skill, and bare
> `npx hyperframes skills update` refreshes the core set plus everything already installed —
> neither pulls the full set. Newly installed skills load in a new agent session.

## Commands

```bash
npm run dev          # human-operated foreground preview (blocks until stopped)
npx hyperframes preview --background  # agent-safe persistent Studio preview
npx hyperframes preview --status      # verify the persistent preview is listening
npx hyperframes preview --stop        # stop it when review is finished
npm run check        # lint + runtime + layout + motion + contrast (one command)
npx hyperframes snapshot --at 1,3,5  # PNG frames at those seconds, to look at before rendering
npm run render       # render to MP4
npm run publish      # publish and get a shareable link
npx hyperframes lint --verbose  # include info-level findings
npx hyperframes lint --json     # machine-readable output for CI
npx hyperframes docs <topic> # reference docs in terminal
```

> **Agents must use `npx hyperframes preview --background` for Studio handoff.** Do not rely
> on a shell/tool `run_in_background` wrapper around `npm run dev`: that foreground process
> remains owned by the invoking session and can disappear while the browser stays open,
> leaving refreshes at `ERR_CONNECTION_TIMED_OUT`. Verify with `preview --status`. The desktop
> app can't edit the project while this preview runs, so `npx hyperframes open` stops it first.
> If you hand the project to the app another way, run `preview --stop` before you do. Otherwise keep it
> alive through review, and stop it explicitly with `preview --stop` afterward.

> **Back from the desktop app.** Once this project was opened in the HyperFrames desktop app, run `npx hyperframes catch-up` before your next change here: it lists what the person asked Framey in the app and which files changed since.

> **Pinned CLI version.** These scripts pin an exact `hyperframes@X.Y.Z` so this project re-renders identically over time. Weeks later that pin lags fixes shipped since. To move up: `npx hyperframes@latest upgrade --project . --check` (shows the delta), then `npx hyperframes@latest upgrade --project .` to rewrite the pins. Always unpinned — the pinned script re-runs the old version against itself.

## Documentation

**For quick reference**, use the local CLI docs command (no network required):

```bash
npx hyperframes docs <topic>
```

Topics: `data-attributes`, `gsap`, `compositions`, `rendering`, `examples`, `troubleshooting`

**For full documentation**, discover pages via the machine-readable index — do NOT guess URLs:

```
https://hyperframes.heygen.com/llms.txt
```

## Project Structure

- `index.html` — main composition (root timeline)
- `compositions/` — sub-compositions referenced via `data-composition-src`
- `meta.json` — project metadata (id, name)
- `transcript.json` — whisper word-level transcript (if generated)

## Linting — ALWAYS RUN AFTER CHANGES

After creating or editing any `.html` composition, **always** run the full check before considering the task complete:

```bash
npm run check
```

Fix all errors before presenting the result. Warnings should be reviewed before rendering.

Then look at what you changed: `npx hyperframes snapshot --at <seconds>` (or `--range START,END`, `--composition <id>`) at the moments you edited, and read the frames before you reply. A passing check does not show how it looks.

## Key Rules

1. Every timed element needs `data-start` and a duration. `data-start` is what marks it as timed; `data-track-index` is an optional Studio display lane the render never reads
2. Give timed visual elements `class="clip"`. The framework keys visibility off `data-start`, not the class, but the shared `.clip` CSS is what gives a scene its full-frame box, and `lint` warns without it
3. Register one paused root timeline per composition on `window.__timelines`:
   ```js
   window.__timelines = window.__timelines || {};
   window.__timelines["composition-id"] = gsap.timeline({ paused: true });
   ```
   Scene timelines manually added to this root must not be paused. A paused
   child does not advance when the root is seeked. The runtime activates
   registered composition siblings, not arbitrary nested scene timelines.
4. A video with sound keeps it on the `<video>` (`data-has-audio="true"`, no `muted`). Use a separate `<audio>` for music, voiceover, replacement audio, J/L cuts, or audio detached in Studio. Silent footage and b-roll: `muted`.
5. Sub-compositions use `data-composition-src="compositions/file.html"` to reference other HTML files
6. Only deterministic logic — no `Date.now()`, no `Math.random()`, no network fetches
