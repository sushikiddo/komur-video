# Ek arka plan seçenekleri

Görsel dünya sayısı 29. İlk 21 dünyanın tanımları ve sırası korunur; aşağıdaki
8 seçenek listenin sonuna eklenir. Gemini istemi ve uygulamanın dünya listesi
aynı `WORLDS` kaydından okuduğu için yeni seçenekleri kendiliğinden görür.

| Kimlik | Görünüm | Uygun konu |
| --- | --- | --- |
| `sera` | Açık yeşil cam sera, botanik yapraklar ve saksı | Büyüme, bakım, sürdürülebilirlik |
| `atolye` | Malzeme tezgâhı, alet panosu ve ahşap parçalar | Üretim, araçlar, beceri |
| `muze` | Koyu galeri, sergi kaidesi ve çerçeve | Arşiv, köken, seçki |
| `buzul` | Açık buz mavisi, kristal yüzeyler ve katmanlar | Bilim, veri, iklim |
| `kum` | Kum tepeleri, buluntu silueti ve kazı işaretleri | Arkeoloji, keşif, saklı bilgi |
| `sehir` | Sokak ağı, maket blokları ve bina cepheleri | Sistemler, topluluk, planlama |
| `dag` | Koyu yeşil yükseltiler, kar zirveleri ve rota | Hedef, yolculuk, ilerleme |
| `yagmur` | Koyu mavi pencere, damlalar ve uzak ışıklar | Odaklanma, sakin hikâye, düşünme |

Seçim `scenes.json` kökündeki `"world": "sera"` gibi bir değerle yapılır.
Sahneye ait `bg` ikon sorgusu ayrı bir özelliktir; dünya tüm videonun zeminini,
tipografisini ve kart görünümünü belirler.

Yeni dünyalar `worlds/extra.py` içindedir. Dekorlar dış kaynaksız SVG/CSS,
yazı tipleri mevcut `assets/fonts/` dosyalarıdır. Kart/başlık/altyazı yuvaları,
1080×1920 boyut, Kömür ve ses yolu ortak motordan gelir. Dekor statiktir;
sonlu giriş hareketleri ana zaman çizelgesine bağlıdır ve aynı ana geri
sarılınca aynı kareyi verir.

Yerel denetim (ses veya medya üretmez):

```powershell
python -m pytest tests/test_extra_worlds.py tests/test_worlds.py tests/test_layouts.py --basetemp=.test-extra-worlds -p no:cacheprovider
```

Bir dünyayı elle önizlemek için mevcut `tools/world_preview.py` ve
`tools/world_check.py` kullanılabilir; bu araçlar kökteki `index.html` dosyasını
yazdığı için bitmemiş bir önizlemenin üzerine çalıştırılmamalıdır.
# Seçim önizlemesi

Editörde görsel dünya seçilince yanında 135×240 piksel örnek resim görünür. Resimler her dünyanın gerçek kompozisyonundan alınmıştır; renk, dekor ve yazı tipini gösterir. 29 WebP dosyası `app/static/worlds/` içinde paketlenir. Seçim sırasında TTS/render/ağdan medya üretimi yapılmaz. Son videonun sahne düzeni seçtiğin hikâyeye göre değişebilir.

Yenileme için `python tools/world_thumbnails.py` gerçek HTML kompozisyonlarını `.build/world-thumbnails/` altına hazırlar; 2. saniye tarayıcı karelerini 270×480 WebP olarak ilgili static klasörüne kaydet. Ana senaryo, ses ve kök kompozisyon değişmez.
