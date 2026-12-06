# Otomatik akış ve sade ana ekran (2026-12-06)

## Amaç ve neden

Onur siteyi açıp fikir seçince video, ses aşamasına kadar kendiliğinden ilerlesin; ses kredisi harcanmadan önce onu beklesin; onaydan sonra render, kapak ve açıklama kendiliğinden bitsin. Bugün her aşama ayrı düğme (`/api/write`, `/api/visual-preview`, `/api/render`) ve 4 sekmeli bir stüdyo (Fikir / Hikâye / Görünüm / Yayın); bu çok tıklama ve çok ekran demek. DEVIR.md'deki hedefle aynı: "Site açılınca her şey basitçe kontrol edilebilsin; önemsiz işleri Gemini kendisi halletsin; güç süslü siteye değil video kalitesine ve otomasyona harcansın."

## Hedefler

- Tek akış: **fikir seç → (otomatik) yazım + denetim + onarım → görseller → sessiz prova → [SES ONAYI] → (otomatik) ses + render + kapak + açıklama → hazır.**
- Akışı **sunucu** yürütür; sekme kapanır ya da sayfa yenilenirse iş sürer, dönünce kaldığı yer görünür.
- Yeni ana ekran "Üretim föyü" (aşağıda), Gece paleti. Eski 4 sekmeli stüdyo "Metni düzenle" bağlantısının arkasında aynen kalır.
- Onay ekranında ElevenLabs'te kalan karakter ve bu videonun tahmini karakteri görünür.

## Hedef olmayanlar

- YouTube'a otomatik yükleme: ayrı sonraki iş (yeni OAuth kapsamı `youtube.upload`, Google uygulama doğrulaması gerekebilir). Bu işte "Paylaş" adımı: açıklama/etiket metnini panoya kopyala, çıktı klasörünü aç, videoyu göster.
- Zamanlayıcı/kuyruk (site kapalıyken kendiliğinden üretim): istenmedi.
- Fikri Gemini'nin seçmesi: istenmedi; fikri Onur seçer.
- Eski stüdyo ekranlarının yeniden tasarımı: yalnız yeni paletin değişkenleri oraya da uygulanır, düzenleri değişmez.

## Anti-hedefler (çalışsa bile başarısızlık sayılır)

- Ses onaysız üretilirse (kredi harcanırsa).
- Ekran "yapay zekâ işi" görünürse: emoji, parlayan gradyan, her şeyi hap yapan düzen, uydurma kutucuklar. Onur bunu açıkça istemedi; gerçek kapaklar ve gerçek prova öne çıkar.
- Otomatik akış, mevcut elle akışı (düğmelerle tek tek) bozarsa.

## Kısıtlar

- `.env` / anahtarlar: Gemini işi sırasında gizli dosyalar saklanıyor; render öncesi `procs.restore_secrets()` ve `procs.gemini_busy()` kontrolü korunur (bkz. `_run_render`).
- Tek kilit (`pipeline.lock`) ve `production.busy()` kuralları korunur: otomatik iş çalışırken elle düğmeler meşgul döner.
- Denetimde HATA kalırsa akış sese geçmez, durur ve hatayı gösterir (onay düğmesi pasif, "Metni düzenle" önerilir).
- Testler `pytest`; mevcut test takımı geçmeli. Proje kuralları `CLAUDE.md`'de.
- Gemini model ayarlarına dokunulmaz.

## Yaklaşımlar

- **A) Tarayıcı yürütür:** "Video yap" düğmesi mevcut istekleri sırayla çağırır. Hızlı ama sekme kapanınca akış ölür, durum yalnız tarayıcıda.
- **B) Sunucu yürütür (seçilen):** pipeline'da tek bir "otomatik iş" durum makinesi; ekran yalnız durumu okur. Sekmeden bağımsız, hata tek yerde, test edilebilir. Mevcut parçalar (`_run_write`, `visuals.prepare`, `visual_preview`, `_run_render`) yeniden kullanılır.
- Onur B'yi onayladı (seçim gerekçesi: otomasyondan beklenen güven, sayfa yenilenince işin kaybolmaması).

## Onur'un verdiği kararlar

1. Fikri Onur seçer (fikir kartlarından ya da elle yazarak); seçimden sonrası otomatik.
2. Ses aşamasında beklenir; ses kendiliğinden üretilmez.
3. Paylaşım otomatik değil, tek tık Onur'da.
4. Palet: **Gece** (koyu zemin, Kömür gözü sarısı vurgu). Yerleşim: **A · Üretim föyü**.

## Akış (sunucu durum makinesi)

`auto` durumu `_status` içinde ayrı alan (ör. `_status['auto'] = {state, step, history[], started}`), `/api/status` ile döner.

| Adım | Ne yapar | Bitince |
|---|---|---|
| `writing` | `_run_write(idea)` (yazar + denetim + bir onarım; zaten var) | HATA kalırsa `blocked`; yoksa `visuals` |
| `visuals` | `visuals.prepare(root, cfg, log)`: arşiv → Gemini → ChatGPT, önbelleğe | `preview` (görsel alınamayan sahne UYARI, akış durmaz) |
| `preview` | sessiz prova (`visual_preview` / `composition_preview.create`), hazırlanan görselleri kullanır | `awaiting_voice` |
| `awaiting_voice` | bekler; tahmini karakter + kalan kredi gösterilir | Onur onaylarsa `rendering` |
| `rendering` | `_run_render()` (ses + render + kapak + açıklama + commit; zaten var) | `done` ya da `error` |
| `done` | video, kapak, açıklama yolu | "Paylaş" tıkları |

- Her adımın başlangıç saati ve Gemini'nin yaptığı düzeltmelerin kısa özeti `history`'ye yazılır (föydeki satırlar bunlar). Düzeltme özeti: onarım turunda giderilen HATA'lar ve `editorial` danışma bulgularından düzeltilenler; ayrıntı yoksa yalnız "denetimden geçti".
- Yeni uçlar: `POST /api/auto/start {idea}` (ya da seçilen fikir kimliği), `POST /api/auto/approve-voice`, `POST /api/auto/cancel`. Mevcut iptal/sürdür mantığı (`code == 2` → durduruldu) render adımında aynen geçerli.
- Sunucu yeniden başlarsa: `awaiting_voice` ve `done` diskteki taslaktan geri kurulabilir olmalı (taslak `app/draft/scenes.json` ve prova dosyası duruyorsa föy "ses onayı bekliyor" olarak açılır). Ara adımda (yazım/görsel) kesilen iş "yarıda kaldı, yeniden başlat" gösterir.

## Ana ekran: Üretim föyü

```
[● ●] Kömür                    ElevenLabs 18.240 karakter kaldı   Geçmiş
┌────────┐  VIDEO 26 · SESİNİ BEKLİYOR
│ kapak/ │  Kayıttaki sesin neden gerçek sesin değil?   (serif başlık)
│ prova  │  ✓ Fikir seçildi                                   11:02
│  9:16  │  ✓ Gemini yazdı, denetledi                         11:06
│ ▶ 0:52 │     Açılış selamla başlıyordu, konuya çekildi …
└────────┘  ✓ Görseller   6 sahne: 4 arşiv, 2 Gemini          11:11
            ● Seslendirme için onayın gerekiyor (≈1.140 karakter)
            ○ Render, kapak, açıklama
            [ Sesi üret ve bitir ]   Metni düzenle
```

- Boş durumda (iş yok) aynı föy yerinde fikir alanı: "Fikir bul" (mevcut fikir kartları) ya da elle yaz, seçince akış başlar.
- `done`: kapak yerine bitmiş video oynatıcı; düğmeler "Açıklamayı kopyala", "Klasörü aç".
- `blocked`/`error`: ilgili satırda hata metni, düğme "Metni düzenle" (eski stüdyoya gider) ve "Yeniden dene".
- Görsel dil: zemin `#121214`, metin `#ecebe6`, ikincil `#8d8c86`, çizgi `#2a2a2e`, vurgu (yalnız beklenen iş ve birincil düğme) `#e9b949`, başarı `#7fb48f`. Başlık serif, sayılar `tabular-nums`, satırlar ince çizgiyle ayrık; emoji, gradyan, gölge yığını yok. Logo: siyah daire içinde iki sarı göz. Referans taslak: `.superpowers/brainstorm/.../ana-ekran-v2.html` (seçenek A).
- Eski stüdyo aynı paletin CSS değişkenleriyle koyuya geçer; erişilebilirlik (kontrast, odak halkası, 44px dokunma) korunur.

## Kendiliğinden düzeltilecek yan sorun

DEVIR açık noktası (c): taslak uyarıları görseller hazırlanmadan hesaplanıyor; "sinema düzeninin gerçek görseli yok" uyarısı görsel gelince de kalıyor. Otomatik akışta `visuals` adımından sonra denetim yeniden çalıştırılır ki föyde yanlış uyarı görünmesin.

## Claude'un kararları (Onur'un denetimine açık)

1. **Durum kalıcı:** `app/draft/auto.json` (adım, geçmiş, taslağın revizyonu/özeti, prova dosyası). Yeniden başlatmada buradan kurulur; auto.json'u olmayan eski taslak föyde "iş yok" sayılır.
2. **Taslak değişirse prova bayatlar:** `awaiting_voice`'ta taslak özeti auto.json'dakinden farklıysa (eski stüdyoda düzenleme, elle `/api/write`) akış kendiliğinden `visuals` adımına döner: görseller (önbellekten hızlı), denetim, yeni prova. Onay yalnız güncel provada açılır.
3. **Yeniden dene:** hatanın olduğu adımdan sürdürür; yazım hatasında fikirden yeniden yazar.
4. **Kredi:** tahmin kalan karakteri aşıyorsa onay düğmesi pasif ve neden yazar; kalan okunamıyorsa onay açık, yanında "kalan kredi okunamadı" uyarısı. Onay anında denetim yeniden çalışır, HATA varsa sese geçmez.
5. **İptal her adımda:** yazım/görselde çalışan alt süreç durdurulur, `procs.restore_secrets()` çağrılır, taslak korunur, föy "durduruldu · sürdür" gösterir. Render'da mevcut `code == 2` yolu.
6. **Mevcut taslak varken yeni akış:** taslak `draft_store.remember` ile yedeklenir; kaydedilmemiş düzenleme varsa ekran mevcut `confirm` uyarısını sorar (elle akıştaki gibi).
7. **Fikir girdisi düz metin:** fikir kartı seçilince kartın metni `idea` olarak gider; elle akış da yalnız `{idea}` gönderiyor, ek alan yok.

## Kurucuya bırakılanlar

- Durum makinesinin pipeline içinde mi ayrı modülde mi (`app/auto.py`) duracağı; mevcut kilit/iş mekanizmasıyla en temiz bağlantı.
- Tahmini karakter hesabı (`build.voice_request` metninin uzunluğu ya da mevcut maliyet hesabı `studio` `cost`); kalan kredinin ElevenLabs'tan okunması (varsa mevcut kod, yoksa onay ekranında yalnız tahmin).
- Föyün mevcut `index.html` içinde yeni bir görünüm mü, ayrı sayfa mı olacağı; eski stüdyoya geçiş ve geri dönüş.
- Testler: durum geçişleri (HATA'da durur, onaysız sese geçmez, iptal, yeniden başlatma sonrası geri kurma) için birim testleri; sahte Gemini/render ile.
