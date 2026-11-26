# Görsel dünyalar: her video bambaşka görünsün

Tarih: 2026-11-27. Durum: onaylandı (2026-11-27).

## Niyet
Bugün her video aynı görünüyor: lacivert noktalı arka plan, sarı vurgu, krem kartlar, Anton/Inter, aynı yerleşim (`build.py:472-555`'te sabit). Onur her videonun kendi "görsel dünyasında" geçmesini istiyor; amaç her videonun ilgiyi yeniden çekmesi. Bir kez yeterince çok dünya yapılsın, sonradan uğraşılmasın.

## Hedefler
- 20 yeni dünya + mevcut görünüm (`gece`) = 21 dünya.
- Her dünya bambaşka hissettirir: yalnız renk değil; arka plan, yazı tipleri, başlık biçimi ve yeri, kart biçimi, altyazı biçimi, giriş animasyonları, sahne geçişi ve Kömür'ün aksesuarı/yeri değişir.
- Mevcut 10 kart türünün (`none, meter, models, agents, chat, skills, lie, ask, list, made`) hepsi her dünyada düzgün çizilir.
- Uygulamada Gemini (yazar) konuya uyan dünyayı seçer; son 10 videoda kullanılan dünyalar seçilemez (kodla zorunlu).
- Video başına Claude tokenı yok.

## Hedef dışı
- Gemini'nin yeni dünya/CSS yazması (yaklaşım B reddedildi).
- Rastgele parça karışımı (yaklaşım C reddedildi).
- Yeni kart türleri, yeni içerik alanları; ses, altyazı zamanlaması, süre mantığı değişmez.
- Eski videoların yeniden render edilmesi.

## Anti-hedefler (çalışsa bile başarısızlık sayılır)
- Okunmayan yazı (düşük kontrast, altyazının arka plana karışması), taşan/kesilen metin.
- Türkçe karakterlerin (ğ ü ş ı İ ö ç) eksik/yedek fontla çıkması.
- Kömür'ün tanınmaz hale gelmesi (kanalın yüzü: kara kedi, sarı gözler, alnında yıldız sabit).
- Dünyaların birbirinin renk değişimi gibi görünmesi.
- Render'ın bozulması (deterministik olmayan kod, ağdan font çekme).

## Yaklaşımlar
- **A. Hazır dünya kütüphanesi (seçildi).** Claude dünyaları bir kez tasarlar ve dener; `scenes.json` bir `world` alanıyla birini seçer. Güvenilir, token yemez; çeşitlilik dünya sayısıyla sınırlı (21 + son 10 kuralı yeterli).
- B. Gemini her videoya yeni dünya yazar: sınırsız ama bozuk yerleşim/render riski, kontrol edilemez, yavaş. Reddedildi.
- C. Parça karışımı: çok kombinasyon ama "dünya" hissi yok. Reddedildi.

## Dünya listesi (ad: his — Kömür aksesuarı)
Kimlikler küçük harf, Türkçe karaktersiz.
1. `gece`: bugünkü görünüm, değişmeden — yok
2. `terminal`: siyah ekran, yeşil fosfor yazı, imleç, satır satır yazılma — kulaklık
3. `defter`: kareli defter sayfası, el yazısı, kalemle altı çizilme — kulağında kalem
4. `neon`: karanlık arcade, parlayan neon çizgiler, titreme — neon gözlük
5. `teknik`: mavi teknik çizim kâğıdı, ölçü çizgileri, beyaz çizgi — baret
6. `gazete`: eski gazete sayfası, serif manşet, sütunlar — fötr şapka
7. `tuptv`: eski tüp TV, tarama çizgileri, kanal parazitiyle geçiş — anten
8. `cizgiroman`: çizgi roman karesi, nokta baskı, konuşma balonu, "POW" — maske
9. `uzay`: yıldızlı uzay, gezegen, yüzen kartlar — astronot kaskı
10. `karatahta`: yeşil kara tahta, tebeşir yazı, silgi izi — mezuniyet kepi
11. `vaporwave`: pembe-mor gün batımı, ızgara zemin, 80'ler — güneş gözlüğü
12. `piksel`: 8-bit oyun ekranı, piksel yazı, can barı — piksel taç
13. `poster`: İsviçre posteri, kalın sans, büyük geometrik bloklar, sert ızgara — papyon
14. `pano`: mantar pano, yapışkan notlar, raptiye, ip — raptiye
15. `papirus`: antik papirüs/taş tablet, oyma yazı — defne tacı
16. `kraft`: kâğıt kesik/kraft, katmanlı kâğıt, bant — bant
17. `laboratuvar`: beyaz laboratuvar, cam tüpler, ölçek — koruma gözlüğü
18. `sinema`: film şeridi, perde, geri sayım, ışık sızması — yönetmen beresi
19. `japon`: Japon baskı, kâğıt dokusu, kırmızı mühür — alın bandı
20. `grafiti`: tuğla duvar, sprey yazı, damlama — bere
21. `okyanus`: su altı, kabarcıklar, ışık dalgası — dalgıç gözlüğü

Her dünya en az şu yerleşim varyasyonlarından birinde bugünkü düzenden ayrılır: başlık yeri (üst/alt/yan), kart açısı veya biçimi, Kömür'ün yeri (orta/sol köşe/sağ köşe), altyazı biçimi.

## Kararlaştırılan nasıl (kullanıcının seçtikleri)
- Yaklaşım A; Kömür sabit, dünyaya göre küçük aksesuar.
- Seçimi Gemini yapar, kod son 10'u yasaklar.

## Tasarım (Claude'un kararları, düzeltilebilir)
- **Yapı:** Dünyalar `worlds/` klasöründe, dünya başına bir dosya (`worlds/terminal.py` veya veri+CSS). Her dünya şunları verir: CSS değişkenleri ve dünya CSS'i (arka plan, başlık, kart, altyazı, kart türlerinin dünya stili), font listesi, giriş animasyonu profili (GSAP parametreleri, deterministik), sahne geçişi, Kömür aksesuarı (SVG parçası) ve Kömür yeri. `build.py` bugünkü sabit CSS'i `gece` dünyasına taşır ve seçilen dünyayı uygular. Kart HTML'i ortak kalır; dünyalar CSS ve animasyon profiliyle ayrışır (gerekirse kart başına küçük ek süs).
- **scenes.json:** kökte yeni isteğe bağlı `world` alanı. Yoksa `gece` (eski videolar aynı çıkar).
- **check_scenes.py (git'ten bağımsız, saf):** `world` bilinmiyorsa HATA. Yasaklı dünya listesi isteğe bağlı bir argümanla verilir (`--banned a,b,c`); listede olan dünya HATA. Elle `python check_scenes.py` çalıştırınca liste yoksa yasak uygulanmaz.
- **Son 10 kuralı uygulamada:** Uygulama, son 10 videonun dünyasını git geçmişinden (`Video NN` commit'lerindeki `scenes.json`; `world` yoksa `gece`) bulur ve hem yazar istemine hem `--banned` olarak kontrole verir; yasaklı seçim onarım istemini çalıştırır. Uygulamada üretilen taslakta `world` zorunludur (eksikse HATA); elle yazılmış `scenes.json`'da eksikse `gece`.
- **Güvenli alan (Claude'un kararı):** Shorts/Reels/TikTok arayüzü yazıları örtmesin diye başlık, kart ve altyazı yazıları üstten 150 px, alttan 420 px ve sağdan 160 px içeride kalır. Kömür ve süsler bu sınırın dışına taşabilir. Yerleşim varyasyonları bu alan içinde yapılır.
- **Yazar istemi:** izinli dünyaların listesi tek satırlık tarifleriyle verilir; Gemini konuya uyanı seçer.
- **Arayüz:** Taslak ekranında seçilen dünya adı görünür ve izinli dünyalar arasından değiştirilebilir (açılır liste).
- **Fontlar:** Google Fonts'tan açık lisanslı, Türkçe (latin-ext) destekli woff2 dosyaları `assets/fonts/` altına indirilir; render ağa çıkmaz. Kesin aileler uygulamada Türkçe karakter testiyle seçilir. İndirmeden önce dosya listesi kullanıcıya sorulur.
- **Doğrulama:** Tüm 10 kart türünü içeren bir deneme `scenes.json` her dünyada `npm run check` (kontrast, yerleşim) ile geçer; her dünyadan birkaç kare `snapshot` ile alınıp gözle kontrol edilir. Ses için ElevenLabs kullanılmaz (deneme sesi önbellekten veya sessiz).

## Uygulayıcıya kalanlar
- Her dünyanın kesin renkleri, CSS'i, animasyon değerleri, aksesuar çizimi.
- Dünya dosyalarının kesin biçimi (Python verisi mi, ayrı CSS mi).
- Deneme sesinin nasıl sağlanacağı (kredi harcamadan).
