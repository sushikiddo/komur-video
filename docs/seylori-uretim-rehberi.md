# Seylori biçimi: üretim rehberi

Kaynak: @seylorivideo sayfasının 32 videosunun tamamı (12 Kasım – 14 Aralık 2026). Videolar 15 Aralık 2026'da indirilip ölçüldü, iş bitince silindi. Ölçümleri ve dinlemeyi Claude, Neon (`gemini-4-neon`) ve Astra (`gpt-6.3-astra`, high) birlikte yaptı.

Kod `seylori/` klasöründe, örnek pilot `examples/seylori/18-ayrilik/` klasöründe.

## 1. İzlenmeyi ne belirliyor

- **Görsel biçim değil.** 32 videonun hepsi aynı görsel biçimde ama izlenmeleri 1,5 milyon ile 2 bin arasında değişiyor. İzlenmeyi konu, kanca ve metin belirliyor.
- **Tutan konu (≥140 bin):** İzleyiciyi başka bir insanla ilgili, yıllardır hissettiği ama adını koyamadığı bir şeyde görüyor ve haklı çıkarıyor:
  - Proust: dağılan arkadaş grubu
  - Nietzsche: yalandan sonra kalan şüphe
  - Hemingway: herkesin yaslandığı güçlü kişi
  - Fromm: yalnızken gelen biri
  - Kierkegaard: sessizce kendini kaybetmek
- **Tutmayan konu (≤12 bin):** İzleyiciyi suçlu ya da kusurlu gösteriyor (kıskançlık, mutluluktan korkmak, erteleme, kafada kurmak) ya da bilgi ve biyografi anlatıyor (Van Gogh, Platon'un mağarası).
- **Bu iki konu tutmadı:** La Rochefoucauld ile nankörlük (12 bin) ve Russell ile kıskançlık (12 bin). Kömür'ün 16 ve 17 numaralı denemeleri de bu konulardaydı.
- **İlk soru:** "İzleyici bunu dinlerken kimin yüzünü hatırlayacak, kime gönderecek?" Cevap yoksa konu elenir.

## 2. Metin

- **Uzunluk:** 75–88 kelime, 10–14 cümle, ortalama 7 kelimelik cümleler. Arada 2–4 kelimelik vuruş cümleleri olur ("Kimse veda etmez.", "Ama biri vardır.").
- **Kanca:** İlk cümle cevabı geciktirir. Üç tip var:
  - Merak boşluğu: "Hemingway'in en çok alıntılanan cümlesinin kimsenin okumadığı bir devamı var."
  - Ters iddia: "Bir yerin cennet olması için önce onu kaybetmen gerekir."
  - "Sen" senaryosu: "Biri sana sadece yalnız kaldığında geliyorsa…"
- **Gövde:** Duygu, oyuncuya tarif edilebilecek gündelik bir davranışla gösterilir ("içinden hep bir ses 'acaba' der"). Duygu kelimesi kullanılmaz.
- **Düşünür:** İzleyicinin yaşadığını açıklamak için girer: "[Ülke] yazar [Ad], bunu [Eser]'de şöyle yazar." Alıntıdan önce 0,6 sn es olur. Alıntı gerçek ve kaynağı belli olmalı (eser, bölüm, özgün dil). Alıntı çıkarılsa bile ortada bir insan hikâyesi kalmalı.
- **Final:** 2–8 kelime. Anlatılana son bir anlam ekler; öğüt vermez, soruyla bitmez. Örnekler: "Çoğu zaman sen de.", "Yapma diyen de sensin, giden de.", "Şimdi 3 yılın var."
- **Üst başlık:** En fazla 6 kelime; "sen"e dönük bir soru ya da cümle. Bir kelimesinin altı çizilir. Örnekler: "Herkesin yaslandığı kişi sen misin?", "Sana sadece <u>yalnızken</u> mi geliyor?"

## 3. Görüntü

- **Tek benzetme, tek mekân:** Video kısa bir film gibi kurulur:
  - Nietzsche: yaş boyalı bank
  - Hemingway: jenga kulesi
  - Fromm: buz pistinin duvarı
  - Proust: masadan eksilen insanlar

  Görüntü metni birebir resimlemez, benzetmeyi oynatır.
- **Planlar:** 15–19 plan, ortalama ~2,2–2,4 sn, sert kesme. Geniş planlar ile el ve nesne yakın çekimleri sırayla gelir.
  - Planın `cumle` alanı metnin **satırıdır**; alıntı satırı iki cümle olsa da tek satır sayılır.
  - Bir satıra birden çok plan düşerse kesmeler o satırın virgül ve noktalarına oturur (her parçada en az iki kelime). Örnek: "…söndürür," / "büyükleri büyütür." / "Tıpkı…".
  - İlk satırda yalnız ilk plan olur: başlık ekrandayken kesme yapılmaz.
  - Döngü planı (ilk planın tekrarı) videonun yalnız son 0,8 sn'sidir ve başlık onunla geri gelir (Seylori: 0,45–0,9 sn).
- **Tarz:** Adobe Illustrator ile çizilmiş kesme kukla (cut-out) animasyonu gibi düz 2D vektör çizgi film.
  - Kontur: her şekilde aynı kalınlıkta, kalın, koyu kahve.
  - Dolgu: düz renk; yalnız hafif yumuşak geçiş ve giysilerde birkaç sert kenarlı gölge.
  - Palet: kum, bej, krem, toprak sarısı, hardal, kiremit ve pas. Az miktarda soluk petrol mavisi ya da mürdüm. Orta-düşük kontrast, arka planda sıcak bir pus.
  - Yüz: küçük yuvarlak koyu göz bebeği (akı görünür), ince üst ve hafif alt göz kapağı çizgisi, tek çizgi kaş, tek çizgi burun, kısa düz ağız. Sakin, hafif hüzünlü.
  - Saç: düz koyu şekil, üstünde birkaç açık tel çizgisi.
  - Arka plan: yalnız sahnede adı geçen eşyalar, düz duvar ya da yumuşak geçişli gökyüzü.
- **Karakter tutarlılığı:** Önce bir karakter kartı çizilir, her plan o karta bakılarak üretilir.
  - Önce ChatGPT kullanılır (`codex exec -i kart.png -- …`).
  - ChatGPT kotası dolunca kayıt `.build/chatgpt-quota.json` dosyasına yazılır ve kalan planlar Gemini'ye gider (`agy` image-generator, aynı kart referans).
  - Gemini 756x1344 çıkarır; render bunu 1080x1920'ye ölçekler.
- **İstem dersleri (15 Aralık):**
  - "Elle boyanmış", "sıcak ışık", "İstanbul" gibi sözcükler resim gibi, koyu ve kalabalık görseller üretti. Çözüm: istemde açık yasaklar ("no clutter, no skyline, no dramatic lighting").
  - "Soluk, açık tonlu" tarifi anime gibi yumuşak bir çizim verdi: büyük parlak gözler, allık, ince çizgi. Seylori'nin gerçek karelerine yakından bakılınca vektör tarifine geçildi ve "anime yok, göz parlaması yok, allık yok" yazıldı.
  - "Üst %18'i boş bırak" talimatı yapıştırılmış gibi bir şerit çizdirdi. Yerleşim, sahnenin doğal bir parçası olarak tarif edilir: "kesintisiz devam eden sakin duvar ya da gökyüzü; şerit, kenar ya da çerçeve çizgisi yok".
- **Hareket:** Seylori'de gerçek hareket var (el uzanır, blok düşer, kayan kişi ilerler). Bu ancak görselden video üretimiyle yapılabiliyor (HeyGen `media-use generate --type video --first-frame`, giriş gerekir). Giriş yoksa `render.py` duran görsele şu katmanları ekler:
  - yakınlaşma ve kayma
  - mum ya da ateş titremesi
  - duman ve buhar
  - kıvılcım
  - rüzgârda uçuşan zerreler
  - pencereden geçen ışık

  Bunlar planın `efekt` listesinden okunur. Bir planın klasöründe `NN.mp4` varsa görsel yerine o video kullanılır.

## 4. Yazılar

- **Üst başlık:** EB Garamond İtalik (400), 1080 genişlikte 84 px, koyu mürekkep rengi, arkasında krem bir hâle. Hâle katmanı kendi renginde saydam başlar; saydam siyahla başlarsa bulanıklaştırınca kirli kahveye döner. İki satır art arda gelir (0 ve 0,55 sn), altı çizili kelimenin çizgisi 0,95–1,4 sn arasında çizilir. Başlık 2,4 sn ekranda kalır (Seylori: 1,6–2,2 sn), döngü planında yeniden görünür.
- **Altyazı A (Seylori'nin 30 Kasım sonrası biçimi, varsayılan):** Baloo 2 ExtraBold, büyük harf, yatayda %90'a sıkıştırılmış, koyu kahve kontur. 1–2 kelimelik öbekler; okunan kelime sarı (#F8BC3C, Seylori karelerinden ölçüldü), diğerleri beyaz; ekran yüksekliğinin %75'i civarında. Altyazı metnin özgün yazımını gösterir (sesteki "üç" değil, metinde ne yazıyorsa). Küçük sayılar metne yazıyla yazılır.
- **Altyazı B (ilk dönem):** Krem ışık hâlesi içinde koyu serif cümle parçası. `hikaye.json` içinde `"altyazi": "B"` ile seçilir.
- **Lisans:** İki yazı tipi de OFL lisanslı ve Türkçe harflerin hepsini destekliyor (`seylori/fonts/`).

## 5. Ses ve müzik

- **Anlatıcı (Seylori):** Erkek, 28–35 yaşlarında, sıcak ve hafif buğulu bir bariton. Dakikada ~120 kelime; cümle araları 0,25–0,45 sn, alıntı öncesi 0,55–0,65 sn; cümle sonları yumuşakça düşer.
- **Bizim ses:** ElevenLabs kütüphanesinden "Yunus – Soft and Natural" (`fXhoW006nc5Wf8xkGVSy`). Astra 7 aday arasından seçti, benzerlik 9,1/10. Ayarlar: stability 0.38, style 0.18, speed 1.0.
- **Es düzeltme:** `seylori/ses.py` kelime aralarını gerçek sessizlik ölçümüyle hedef süreye çeker: cümle sonu 0,30–0,38 sn, alıntı öncesi 0,62 sn, son cümleden önce 0,55 sn.
- **Müzik (Seylori):** Sözsüz, melankolik ambient, post-rock ya da indie-folk; yankılı temiz gitar, piyano, yaylı ya da ped. Nietzsche videosunda davul hiç yok; Proust'ta çok yumuşak ve boğuk. Konuşmanın 8–10 dB altında çalar, metnin kırılma anında yükselir, ses bitince 1,5–2,5 sn sürer. Ses efekti yok.
- **Belirgin davul (kick-snare) olmaz:** Neon karşılaştırması: beat videoyu kafe/motivasyon Reels'ine çeviriyor.
- **Bizim müzik:** Content ID kaydı olmayan Pixabay parçaları, `seylori/muzik-katalog.json`.
  - Katalogda yalnız davulsuz 41 sn'lik aralığı olan parçalar ve o aralığın başı durur: "Fading Signal" 27. sn (müzik videonun 25. saniyesinde, alıntıyla açılıyor) ve "Acoustic Post-Rock Build" 5. sn (davul 55. sn'de giriyor).
  - "Rain on Streetlights" ve "Notes I Never Sent" çıkarıldı: ikisinde de kesintisiz 41 sn davulsuz bölüm yok.
  - Yeni parça eklerken önce saniye saniye davul haritası çıkarılır.
  - Instagram'da paylaşırken istenirse uygulama içi müzikle değiştirilebilir.
- **Miks:** Sese hafif sıcaklık (+1,5 dB, 160 Hz) ve kompresör; müzik 0.40 kazançla 1 sn'lik açılışla girer, sesle birlikte kısılır (ducking); sonuç −14 LUFS'a ayarlanır.

## 6. Hat

```
hikaye.json  →  seylori.gorsel (kart + planlar)  →  seylori.ses (ElevenLabs + es düzeltme)  →  seylori.render (video.mp4, kapak.png, aciklama.txt)
```

- **`hikaye.json` alanları:**
  - `baslik`, `baslik_alti_cizili`, `metin` (satır başına bir cümle; alıntı tırnakla başlar), `kaynak`, `aciklama`
  - `stil.gorsel`, `stil.karakterler`
  - `planlar[]`: `id`, `cumle` (1 tabanlı), `parca` (cümle içinde ikinci plan), `gorsel`, `hareket` (görselden video için), `efekt[]`, `tekrar` (döngü)
  - `altyazi`
- **Önizleme:** `python3 -m seylori.render <klasör> --taslak` 540x960 çözünürlükte ~12 sn'de deneme videosu çıkarır.
