# Kömür Video Uygulaması — Tasarım

Tarih: 2026-11-27

## Amaç ve neden

Onur bilgisayarda bir uygulama açıp sadece video fikrini yazsın; uygulama konuyu açsın, senaryoyu
yazsın, denetlesin, Onur onaylayınca seslendirip render etsin ve bitmiş videoyu versin.

Neden: video yapmak Claude kotasını yemesin. Bugün bir videoyu Claude ile yapmak kabaca 20–40 bin
Claude tokenı (tahmin). Bu uygulamada Claude hiç yer almaz; senaryoyu Gemini (Google hesabının
Antigravity kotası) yazar, sesi ElevenLabs yapar, gerisi yereldir.

Rutin videolar uygulamadan, özel işler (yeni görsel/kart türü, tarz değişikliği, bozulan bir şeyi
onarma) Claude'dan yapılacak.

## Hedefler

- Fikir yaz → senaryo (Gemini) → otomatik denetim ve düzeltme (Gemini) → Onur'un onayı ve
  düzenlemesi → render → video önizlemesi.
- Claude tokenı: sıfır.
- Videolar serinin mevcut tarzında: Kömür, kartlar, efektler `build.py`'de sabit, uygulama sadece
  `scenes.json` üretir.
- Beğenilmeyen senaryoya ElevenLabs kredisi harcanmasın: render ancak Onur "Render et" deyince.

## Hedef dışı

- Telefondan/dışarıdan erişim. Sadece bu bilgisayar (`localhost`).
- Yeni görsel/kart türü veya efekt tasarlama (Claude işi, `build.py`'ye eklenir).
- Yayınlama/paylaşma, GitHub'a push.
- Aynı anda birden fazla video üretimi.

## Asla olmaması gerekenler

- Uygulamanın Claude'u çağırması.
- Gizli dosyaların (`.env`, `.build/eleven.key`) Gemini'ye görünmesi veya kalıcı olarak yerinden
  oynaması (Gemini çalışırken saklanıp sonra geri konur; render sırasında yerinde olmalı).
- Kullanıcı görmeden render (kredi harcaması).
- Önceki bir videonun kaynağının sessizce kaybolması.

## Kısıtlar (projeden)

- Proje: `C:\Users\PC\Projects\komur-video`, Windows, Python (stdlib) + ffmpeg + npx hyperframes.
- Video üretimi: `scenes.json` → `python build.py --render`. Çıktı `KOMUR_OUT` (Windows'ta
  `D:\Kömür Video`) altında `<slug>.mp4` ve `<slug>-kapak.png`; `build.py` ara dosyaları siler,
  `index.html` ve `assets/voice.m4a`'yı yeniden üretir.
- Kurallar: `check_scenes.py` (rakam yok, `text` == `say`, slug `NN-kucuk-harf-tireli`, benzersiz id,
  iki satırlık `head`). Sahne `visual` türleri ve alanları `build.py`'deki `visual_html` ile sınırlı.
- Gemini: `%USERPROFILE%\.claude\skills\gemini-delegate\gemini-run.ps1`
  (`-Dir`, `-Edit`, `-HideSecrets`, `-Model`). Bir çalıştırma 2–6 dk; headless modda komut
  çalıştıramaz; reddedilen araç çağrısını yakalayıp bir kez tekrar dener, yine olmazsa çıkış 3.
  Aynı anda iki Gemini çalıştırması olmamalı (log tabanlı kontrol karışır).
- `-HideSecrets` çalışırken `.env` yerinde değildir → Gemini çalışırken render başlatılamaz.

## Yaklaşımlar

1. **Yerel web sayfası (seçildi).** Python stdlib HTTP sunucusu + tek HTML sayfa; masaüstü
   kısayolu sunucuyu başlatıp tarayıcıyı açar. Sahne düzenleme, ilerleme gösterme ve video
   önizleme tarayıcıda en rahatı; yeni bağımlılık yok, proje zaten Python.
2. Masaüstü penceresi (PowerShell + Windows Forms). Tarayıcısız ama sahne düzenleme ve video
   önizleme kaba ve zahmetli. Elendi.
3. Komut satırı. Sahne düzenlemek zor. Elendi.

Denetim için seçilen yol: (b) **denetçi kendisi düzeltir**; değişiklikler listelenir.

## Akış (Onur'un kararları)

1. **Fikir.** Onur fikri yazar (bir cümle ya da birkaç satır), "Senaryo yaz"a basar.
2. **Senaryo (Gemini, yazar).** Varsayılan model `gemini-3.8-flash-medium`, `-Edit -HideSecrets`.
   Gemini yalnızca `scenes.json`'u yazar (video 05'te kullanılan istem temel alınır: tarz, sahne
   sayısı, kelime aralığı, kurallar, önceki konuları tekrarlamama, sadece desteklenen kart türleri).
3. **Kural denetimi (yerel, anında).** `check_scenes.py` + yeni uyarılar:
   - kanal/video/proje hakkında iddialar ("bu video", "bu kanal", "biz … yaptık" vb.),
   - kesin ifadeler ("asla", "her zaman", "herkes", "garanti"),
   - önceki videolarla aynı slug veya çok benzer başlık.
   Hatalar (exit 1) bir sonraki adıma geçmeden yazara bir kez geri gönderilir; uyarılar denetçiye girdi olur.
4. **Denetçi (Gemini, editör).** Daha güçlü model (`gemini-4-neon-medium`), `-Edit -HideSecrets`.
   Rolü: doğru olmayan, abartılı, kanıtsız veya proje hakkında yanlış cümleleri bulup
   **kendisi düzeltir** (CLAUDE.md'yi okuyarak proje iddialarını kontrol eder), kuralları bozmadan.
   Çıktısı: değiştirdiği her cümle için eski → yeni → neden listesi.
5. **Onay ekranı.** Sahneler düzenlenebilir hâlde (başlık iki satır, kart alanları, metin), altında
   denetçinin değişiklik listesi ve kalan uyarılar. Düğmeler: "Kaydet", "Tekrar yaz" (aynı fikirle
   2'den başlar), "Render et". Kaydette/renderden önce `check_scenes.py` yeniden çalışır; hata varsa
   render düğmesi kapalı.
6. **Render (yerel + ElevenLabs).** `python build.py --render`. İlerleme ve son satırlar gösterilir.
7. **Sonuç.** Sayfada video oynatıcı + kapak, dosya yolu, "Klasörü aç".

Her uzun adımda sayfa durumu gösterir (adım adı, geçen süre); Gemini/render hatasında anlaşılır
mesaj ve "tekrar dene" düğmesi.

## Builder'ın kararları (Claude'un önerileri, Onur değiştirebilir)

- **Yer:** proje içinde `app/` (sunucu + sayfa) ve proje kökünde çift tıklanacak `Video Yap.bat`
  (masaüstüne kısayol oluşturulabilir). Sunucu `127.0.0.1`'e bağlanır, sabit bir port.
- **Tek iş kuralı:** aynı anda tek iş (Gemini veya render). Sunucu bir kilitle bunu zorlar.
- **Sıradaki numara:** `KOMUR_OUT` klasöründeki `NN-*.mp4` dosyalarından en büyük NN + 1; önceki
  başlıklar dosya adlarından ve `git log`'dan Gemini'ye verilir.
- **Önceki video kaynağının korunması:** yeni senaryo yazılmadan önce `scenes.json`'da commit
  edilmemiş değişiklik varsa kullanıcı uyarılır. Başarılı render sonrası `scenes.json`, `index.html`,
  `assets/voice.m4a` yerel olarak commit edilir ("Video NN: başlık"); push yok.
- **Gemini'nin ekranda gösterilecek raporu:** kısa tutulur; ham çıktı bir "ayrıntılar" bölümünde.
- **Kural uyarıları** `check_scenes.py`'ye eklenir (uyarı = exit 0, hata = exit 1 davranışı korunur),
  böylece Claude ile yapılan videolarda da çalışır.

## Değerlendirmeden sonra netleşenler (Claude'un kararları)

Tasarım iki değerlendiriciye okutuldu (Claude Sonnet ve Gemini); çıkan sorular şöyle karara bağlandı:

- **Taslak, canlı dosya değil.** Gemini proje kökünde çalışır (CLAUDE.md, build.py, check_scenes.py
  okunabilsin, `-HideSecrets` ile) ama yazar ve denetçi `scenes.json`'a değil
  `app/draft/scenes.json`'a yazar. Canlı `scenes.json` sadece "Render et"te taslaktan kopyalanır.
  Her Gemini çalıştırmasından sonra `git status` ile taslak dışında bir dosyanın değişmediği
  doğrulanır; değiştiyse o değişiklikler geri alınır ve kullanıcıya gösterilir.
- **Sabit ses ayarları uygulamadan gelir.** `engine`, `voice`, `model`, `cover_at`, `max_pause`, `gap`
  son commit'teki `scenes.json`'dan alınır ve taslağa uygulama tarafından yazılır; Gemini bunları
  değiştirse de geçersizdir.
- **Yazar istemi şablonu** `app/prompts/writer.txt` olarak saklanır (video 05 istemi temel alınır:
  ~kırk-elli saniye, altı-yedi sahne, ~yüz-yüz yirmi kelime, ilk sahne kanca, son sahne cta).
  Denetçi istemi `app/prompts/auditor.txt`.
- **Denetçinin değişiklik listesi** `app/draft/audit.json` dosyasına yazılır:
  `[{"scene": id, "field": alan, "old": ..., "new": ..., "why": ...}]`. Dosya yoksa veya bozuksa
  uygulama taslağı önceki hâliyle karşılaştırıp farkları kendisi listeler.
- **Kural hatasında tekrar** durumsuzdur: yeni bir Gemini çalıştırması mevcut taslağı ve
  `check_scenes.py` çıktısını alıp sadece hatalı sahneleri düzeltir. En fazla bir kez; yine hata
  varsa onay ekranında hata gösterilir, render kapalı kalır.
- **İstemler dosyadan verilir**, komut satırı uzunluk sınırına takılmamak için: uygulama istemi
  dosyaya yazar, Gemini'ye kısa bir "şu dosyadaki görevi yap" istemi gider.
- **Gizli dosya güvenliği render öncesi:** render başlamadan `.env` yoksa ve
  `%LOCALAPPDATA%\gemini-delegate\hidden` içinde bu proje için saklanmış dosya varsa uygulama onları
  geri koyar; yine yoksa render'ı başlatmaz ve nedenini söyler.
- **Numara:** `max(KOMUR_OUT'taki NN, git log'daki "Video NN" commit'leri, scenes.json'daki NN) + 1`.
  `KOMUR_OUT` tanımsızsa `build.py` gibi `out/` kullanılır; sürücü erişilemezse uygulama başlarken uyarır.
- **Gemini hataları:** çıkış 3, zaman aşımı veya boş çıktıda taslak bir önceki hâline döner,
  ekranda hata ve "Tekrar dene" görünür; otomatik ikinci deneme yok (runner zaten bir kez dener).
- **Model yoksa:** denetçi modeli (`gemini-4-neon-medium`) hata verirse varsayılan modele düşülür
  ve bu ekranda belirtilir. Modeller `app/config.json`'da.
- **İptal düğmesi yok (ilk sürüm).** Bir iş en fazla ~10 dk; yarıda öldürülen Gemini çalıştırmasının
  gizli dosyalarını runner bir sonraki çalıştırmada zaten geri koyar.
- **Video oynatma:** sunucu `KOMUR_OUT`'taki mp4'ü HTTP Range desteğiyle sunar (ileri sarma için).
- **Ekranda düzenleme:** mevcut sahnelerin `head`, kart alanları ve `text` alanı düzenlenir; `say`
  otomatik olarak `text`'e eşitlenir; sahne silinebilir, yeni sahne eklenmez ("Tekrar yaz" var).
- **Kredi uyarısı:** daha önce render edilmiş bir videonun metni değiştirilip tekrar render
  edilecekse "ElevenLabs kredisi yeniden harcanır" uyarısı gösterilir.
- **Commit:** başarılı render sonrası yalnızca `git commit -- scenes.json index.html assets/voice.m4a`
  (pathspec), kullanıcının diğer değişikliklerine dokunmadan. Render başarısızsa commit yok, taslak
  durur.
- **check_scenes.py uyarıları** yerel kalır ve `KOMUR_OUT` yoksa çıktı klasörü uyarısını sessizce
  atlar (Gemini ile yapılan test sürümünde bu davranış mevcut).

## Builder'a bırakılanlar

- Sayfanın görsel düzeni (sade, tek sütun; kart alanları türüne göre).
- Sunucu ile sayfa arasındaki istek biçimi, durum sorgulama yöntemi.
- Gemini istemlerinin son metni (yukarıdaki maddeleri kapsamak şartıyla).
- Testler: sahte `agy` ve sahte `build.py` ile akışın uçtan uca denenmesi, kilit ve gizli dosya
  davranışının sınanması.
