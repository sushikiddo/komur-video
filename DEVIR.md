# Devir notu (2026-12-06)

Yeni oturum önce `CLAUDE.md`, `docs/proje-hafizasi.md` ve bu dosyayı okusun. Kullanıcıya "hünkarım" denir, Türkçe yanıt verilir.

## Amaç
Kullanıcının hedefi: videolar tutsun ve üretim büyük ölçüde otomatik olsun. Site açılınca her şey basitçe kontrol edilebilsin; önemsiz işleri Gemini kendisi halletsin. Yapay zekânın gücü süslü site tasarımına değil, video kalitesine ve otomasyona harcansın.

## Bitenler (bu oturum, commit edildi)
- **Fikir bul çalışmıyordu:** Gemini runner, silinen `~/.claude/skills/gemini-delegate` klasöründeydi. Artık `tools/gemini-run.ps1` ve `tools/gemini-run.py` (`app/procs.py`).
- **Fikir bul eski fikirleri tekrar getiriyordu:** Artık tüm videolar, siteden üretilen bölümler, açık taslak ve daha önce gösterilen fikirler (`ideas.json` → `seen`) dikkate alınıyor (`app/ideas.py`).
- **Arayüz ilk sadeleştirme:** İkincil paneller "Ayarlar ve araçlar" çekmecesinde, "Gelişmiş" bölümlerinde. Kullanıcı bunun istediği sadeleştirme OLMADIĞINI söyledi; asıl istek aşağıdaki 2. iş.
- 1049 test geçti, 5 atlandı.

## Kalanlar (bu sırayla, birini bitirmeden ötekine geçme)
1. **Video kalitesi: A yolu "tam ekran sinematik" (kullanıcı seçti).** Kareleri incelenen son iki videonun (20, 21) teşhisi:
   - Görsel küçük bir kartta (ekranın ~1/4'ü); ekranın yarısı boş.
   - Aynı durgun resim 8–10 sn kalıyor; hareket yok.
   - Kömür sabit bir çıkartma gibi; aynı köşe, aynı poz, olaya tepki yok.
   - Altyazı küçük ve görselin altında; ortada büyük, kelime kelime vurgulu altyazı yok.
   - Grafik/animasyonlu anlatım yok (ör. "ilaç → sivrisinek → kertenkele → kedi → sıçan" zinciri canlandırılabilirdi).
   A yolu: tam ekran görsel + sürekli yavaş yakınlaşma/kayma; sahne başına 2–3 görsel, 2–3 sn'de kesme; ortada büyük kelime kelime altyazı; Kömür olaya göre ifade/poz, görsele bakma/işaret; Gemini'nin zincir/sayı/harita/karşılaştırma anlarında hazır grafik animasyonu seçmesi; anlatımın daha kısa ve vurucu cümlelere sıkılaşması. Parça parça uygulanır, her parça örnek bir videoyla (sessiz prova, ses kredisi harcamadan) kullanıcıya gösterilir. İlgili kod: `build.py` (motor), `layouts.py`, `blocking.py`, `direction.py`, `bgart.py`, `visuals.py`, `captions.py`, `app/prompts/story-guide.md`. HyperFrames registry'de hazır blok ve geçişler var (`/hyperframes-registry`).
   Süreç: brainstorming → kısa tasarım belgesi (`docs/superpowers/specs/`) → kullanıcı onayı → plan → uygulama.
   **Durum 2026-12-05: A yolunun 5 parçası kodlandı ve commit edildi (`70da8db`…`df3ba9d`, 1129 test).** `layout: "sinema"` (tam ekran, kadraj kesmeleri, ortada büyük altyazı, Kömür tepkisi, görsel yoksa normal düzene düşer), `visual: "chain"` / `"number"`, dikey görsel istemi, ikinci resim (`visual_plan.second_prompt`), uzun cümle UYARISI. **Gerçek test 2026-12-05 (Mac, video 24 "çelik miğfer"): geçti.** "Fikir bul" → Gemini 2 sahnede `sinema` seçti; açılışta Commons arşiv görseli, ikinci sinema sahnesinde Gemini ana resim + `second_prompt` ikinci resim kesmesi çalıştı; `vs` ve `chain` blokları kullanıldı (`number` bu senaryoda yok); sesli tam render 53 sn, hata yok. Açık noktalar: (a) arşiv görseli konuyla gevşek eşleşebiliyor (1915 askerleri derken 1982'de çekilmiş yaşlı gazi fotoğrafı geldi); (b) Mac'te müzik alınamadı: `HEYGEN_API_KEY` yok ya da `npx hyperframes auth login` yapılmadı; (c) taslak uyarıları görseller hazırlanmadan hesaplanıyor, "sinema düzeninin gerçek görseli yok" uyarısı görsel gelince de kalıyor; (d) altyazı "telefon hızında kontrol et" uyarıları çok (12 adet).
   **2026-12-06 (`0fad183`):** SVG canlandırma kaldırıldı; her sahnede gerçek görsel, sıra arşiv (sıkılaştırılmış başlık eşleşmesi) → Gemini → ChatGPT (`codex exec`); vs/chain kartları görünür (eski CSS onları gizliyordu) ve `a.photo`/`b.photo`/`photos` ile fotoğraflı. Gerçek render'la kareler kontrol edildi, 1182 test. Kalan: kota hatasıyla düşen istem bekleme süresine girer, o sürede ChatGPT de denemez ("Görselleri yenile" ile çözülür); Windows'ta Codex CLI kurulu ve oturumu açık olmalı; (a), (b), (c), (d) hâlâ açık.
   **2026-12-05 Krakatoa denemesi (`92b89d7`, birleştirildi):** arşiv görseli kancada çalıştı; diğer 2 sinema sahnesine arşiv bulunamadı. Kömür'ün karta binmesi, `ust` kenar taşması, sayacın seek'te 0 kalması ve beyaz rakam düzeltildi (zincir/rakam kartı için `0fad183`'ün `keep-card` çözümü alındı). Not: kod değişince `app.server` yeniden başlatılmalı; `.build/visual-previews/<anahtar>` önbelleği silinmeden prova yenilenmez.
   **2026-12-06 (`b1e3ee5`, `1888dcb`):** başlık + vs/chain kartı aynı dikey akışta (3 satırlı başlık kartın altında kalmıyor); `lay-dev` başlığı sayfa açılınca ölçülerek kutuya sığdırılıyor (`DEV_FIT_JS`, statik `dev_zooms` testleri kaldırıldı); sessiz prova ücretsiz Commons arşivini deniyor (Gemini/ChatGPT çağrılmaz). Mac'te yarıda kesilen Gemini işinin sakladığı `.env` artık `procs.restore_secrets()` ile geri konuyor. Testler `uvx --with pillow --with numpy pytest -q` ile (Mac'te sistem Python'unda pytest yok).
2. **Basit kontrol ekranı ve otomasyon: YAPILDI 2026-12-06 (`b6e59b2`, `3bef477`).** Ana ekran "Üretim föyü": fikir seç → otomatik yazım/denetim/görseller/sessiz prova → **ses onayında durur** → render/kapak/açıklama. Kod `app/auto.py` + `app/static/auto.js`, tasarım `docs/superpowers/specs/2026-12-06-otomatik-akis-ve-sade-ekran-design.md`, plan `docs/superpowers/plans/2026-12-06-otomatik-akis-ve-sade-ekran.md`. 1. işin (c) açık noktası kapandı (uyarılar görsellerden sonra yeniden hesaplanıyor). Gerçek uçtan uca (Gemini + ElevenLabs) deneme henüz YAPILMADI. ElevenLabs anahtarında `user_read` izni yok, kalan kredi okunamıyor (onay uyarıyla açık).
   - **Sonraki iş: Paylaşım tuşları (2026-12-06 görüşmesi; tasarım henüz yazılmadı, kod yok):**
     - Kararlar: YouTube İPTAL (kullanıcı elle yükler; API/OAuth yok). Föyün `done` durumunda iki ayrı tuş: "TikTok'a paylaş" ve "Instagram'a paylaş"; hangisine paylaşacağına kullanıcı karar verir.
     - İstenen davranış: tuşa basınca yükleme sayfası açılır; video, kapak, o platforma özel açıklama ve etiketler otomatik doldurulur; **"Paylaş"a asla basılmaz**, son tık kullanıcıda. Test sırasında hiçbir şey yayınlanmaz.
     - Önerilen yol (kullanıcı henüz onaylamadı): Playwright (Python, `pip install playwright`, `channel="chrome"` ile yüklü Chrome; tarayıcı indirmez), Kömür'e ayrı kalıcı Chrome profili `.studio/` altında (git dışı); kullanıcı TikTok/Instagram'a o pencerede bir kez giriş yapar. Doldurma bozulursa yarı otomatiğe düş: o platformun metnini panoya kopyala, video seçili klasörü aç (`explorer /select`), yükleme sayfasını aç. Normal Chrome'a hata ayıklama kapısıyla bağlanma reddedildi (güvensiz); Claude-in-Chrome olmaz (uygulama Claude'suz çalışmalı).
     - Metin kaynağı: üretilen `<slug>-aciklama.txt` (`YOUTUBE SHORTS` / `TIKTOK` / `INSTAGRAM REELS` bölümleri); yeni metin üretilmez. Föyde şimdiki "Açıklamayı kopyala" `app/static/auto.js` ~396, `publicationTextFrom` ~104; klasör ucu `/api/open-folder` (`app/server.py`), `procs.open_folder`.
     - **Deneme YAPILDI 2026-12-06 (Windows, video 25, hiçbir şey paylaşılmadı): iki platform da tam doldu, engel yok.** Yöntem: Playwright pip ile kuruldu; yüklü Chrome ayrı profille (`.studio/share-chrome`, git dışı) `--remote-debugging-port=9333 --remote-debugging-address=127.0.0.1` ile açılır, betik `connect_over_cdp` ile bağlanır; kullanıcı bu pencerede bir kez giriş yaptı, oturum profilde kalır.
       - TikTok (`https://www.tiktok.com/tiktokstudio/upload`): `input[type=file][accept*=video]` → video; açıklama `div[contenteditable=true]` (yazınca etiket önerisi açılır, Escape); "Kapağı düzenle" → `input[type=file][accept*=image]` → kapak → pencerede "Kaydet". TUZAKLAR: üstteki "Değiştir" videoyu sıfırlar; Ayrıntılar'daki "Düzenle" video düzenleyicisini açar (kapak değil).
       - Instagram: sol menü `svg[aria-label="Yeni Gönderi" i]` → "Gönderi" → dosya girişi → video → "Tamam" (Reels bilgisi) → kırp ikonu `svg[aria-label="Kırpmayı seç" i]` → "Orijinal" → "İleri" → Düzenle adımında "Kapak fotoğrafı / Bilgisayardan seç" (`input[accept*=image]`) **özel kapak destekleniyor** → "İleri" → açıklama `[role=dialog] div[contenteditable=true]` → burada durulur (sağ üstte "Paylaş").
       - Bulgu: Instagram'da açılan hesap kişisel ve gizli hesap (`onurrr.cn`), TikTok'ta `komurbilir`. Doğru Instagram hesabı kullanıcıya soruldu.
       - Deneme betikleri geçici klasördeydi (kalıcı değil); yukarıdaki seçiciler tasarımın girdisi.
     - Sıradaki adım: kısa tasarım belgesi (`docs/superpowers/specs/`) → onay → plan → uygulama. `-aciklama.txt` yoksa (ör. video 25) tuş ne yapar, tasarımda karar verilecek.
     - Açık soru: YouTube için yalnız metni kopyalayan basit bir tuş kalsın mı (öneri, cevap gelmedi).
3. **Yeni renk paleti: YAPILDI 2026-12-06** (Gece: koyu zemin, kedi gözü sarısı yalnız beklenen eylemde; föy ve eski stüdyo).
## Çalışma kuralları
- Ajan dağılımı ve çapraz denetim: `~/.claude/CLAUDE.md` "Ajan dağılımı" bölümü tek kaynak (burada tekrar yazılmaz).
- Proje kökünde `.env` var; dış ajana kök verilmez. Dış ajan için `git worktree add ../komur-video-<iş> HEAD` açılır, iş denetlenip buraya alınır, worktree silinir.
- Kullanıcı kimin ne yaptığını terminalden izlemek istiyor: bir terminal sekmesinde adım günlüğü, çalışan `agy`/`codex` süreçleri ve worktree diff'i gösterilir.
- Sunucu: `python -m app.server` (http://127.0.0.1:8765). Python kodu değişince yeniden başlatılmalı.
- Commit/push yalnız kullanıcı isteyince.

## Bilinen
- Takipsiz `assets/support/*.json` ve `avenox-100-video.md` bu işle ilgili değil; dokunma.

## Paylaşım tuşları (2026-12-08, Chrome eklentisi)
- Playwright/CDP yolu kaldırıldı; eski ayrı-Chrome hâlinin yedeği `yedek/paylasim-ayri-chrome` etiketinde.
- Yeni akış: `app/share.py` (tek kullanımlık 15 dk anahtar + normal Chrome'da yeni sekme), sunucu uçları `/api/share/status|start|youtube-text|payload|file|report` (`app/server.py`), eklenti `tools/komur-chrome-extension/` (`manifest.json`, `gate.js`, `background.js`, `content.js`), föy `app/static/auto.js` değişmeden çalışır, testler `tests/test_share.py` ve `tests/extension/`.
- Paylaş'a asla basılmaz. Tek `safeClick` kapısı hedefin ve `body` dahil atalarının etiketlerini denetler. Öğe metnini hedefte ve tıklanabilir atalarda okur. `onclick` özniteliği olan atalar da buna dahildir. Açıklama `execCommand('insertText')` ve `insertLineBreak` ile yazılır.
- Tek seferlik kurulum: `chrome://extensions` → Geliştirici modu → "Paketlenmemiş öğe yükle" → `tools/komur-chrome-extension`. Tasarım: `docs/superpowers/specs/2026-12-08-paylasim-eklentisi-design.md`.
- Instagram'da Kömür profesyonel hesabında olunduğu kontrol edilecek; canlı deneme video 28 ile hiçbir şey paylaşılmadan yapılacak.
- İkinci denetim düzeltmeleri uygulandı. Instagram yeni menüden açılan oluşturma diyaloğunda kalır ve kırpma ikonunu doğrular. TikTok yeni yükleme göstergesi ve yeni kapak diyaloğu ister. Dosya gövdesi okunurken 60 saniyelik süre ve port iptali işler. Rapor ilk geçerli eklenti Origin'ine bağlanır. 35 Node ve 21 Python testi geçti. İki HTTP testi yerel soket iznine takıldı. Origin akışı bellek içi HTTP istekleriyle ayrıca doğrulandı.
