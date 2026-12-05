# Sinema akışı, parça 1: tam ekran görsel ve kadraj kesmeleri (A yolu)

Tarih: 2026-12-05. Durum: onay bekliyor. Üst hedef: videoların tutması (DEVIR.md, "video kalitesi A yolu"). Bu belge yalnız 1. parçayı kapsar; 2–5 ayrı belge alır.

## Niyet
Mevcut videoda tek görsel, ekranın yaklaşık dörtte birini kaplayan bir kartta duruyor; altta boş alan, sabit Kömür ve küçük altyazı var. Parça 1, görseli tam ekran yapar, sürekli yavaş hareket ettirir ve 2–3 sn'de kadraj keser. Böylece izleyici her an yeni bir şey görür.

## Hedefler
- Sinema sahnesinde görsel 1080x1920'yi doldurur, boş bej alan kalmaz.
- Sahne içinde 2–3 kadraj (aynı resmin farklı bölgesi) 2–3 sn aralıkla kesilir; her kadrajda yavaş yakınlaşma ya da kayma sürer.
- Ek resim üretilmez (kota artmaz). Yalnız dönüm noktası sahnesinde ikinci resim ileride, parça 5'te gelir.
- `shots` ve sinema düzeni yoksa eski videolar bire bir aynı çıkar (projenin "isteğe bağlı alan" kuralı).
- Sessiz prova (`--preview`) ses kredisi harcamadan sonucu gösterir.

## Hedef dışı
Büyük ortada altyazı (parça 2), Kömür tepkisi (3), hazır grafik blokları (4), anlatım sıkılaşması ve ikinci resim (5), yeni arayüz ve paylaşım butonu, renk paleti.

## Kaçınılacak sonuç
Teknik olarak çalışıp altyazı ve başlığı okunmaz yapan ya da Kömür'ü görselin altında gömen bir düzen; bulanık/pikselli yakınlaşma; eski videoların değişmesi.

## Mevcut durum (okunan kod)
- `supporting.py` zaten `presentation: "scene"` biçimini ve tek `focus` {x, y, scale} yakınlaşmasını (`transformOrigin` + `scale`, en çok 0.65 sn) biliyor. `story-film` CSS'i bu modda kartı gizliyor ve görseli 120/300 kenar boşluklu kutuda tutuyor.
- Görseller `assets/support/` içinde önbellekli ve 1536x1024 yatay. Dikey 1080x1920'de tam ekran 9:16 kırpma, genişliğin yalnız ~%37'sini kullanır; bu yüzden kadraj kesmeleri hem gerekli hem doğal: yatay resimde sola/ortaya/sağa gezinti.
- Hareket motoru `build.py` `scene_js` + `supporting.js` (GSAP, tek zaman çizelgesi); denetim `check_scenes.py`, ortak sabitler `layouts.py`.

## Yaklaşımlar
1. **Mevcut `scene` sunumunu genişlet (seçilen).** `support` içine isteğe bağlı `shots: [{x, y, scale, at}]` eklenir (`at` = sahne içinde saniye ya da kelime indeksi; `scene_art.validate_focus` sınırları yeniden kullanılır). Görsel kutusu `inset:0` tam ekran olur (yeni `sinema` düzeni). Her kadraj bir GSAP `fromTo` ile yavaş hareket eder; kadraj geçişi sert kesme ya da 0.12 sn çapraz solma. Küçük değişiklik, geri dönüşü kolay.
2. Ayrı yeni bir sinema render hattı. Temiz görünür ama `build.py` ve denetimleri ikiye böler; eski videolar iki yol gerektirir. Reddedildi.
3. Kadrajı çıkarmak için her sahnede ayrı resim üret. En sinematik ama kotayı 2–3 katlar; kullanıcı karma yolu seçti. Reddedildi.

## Tasarım
1. **Düzen:** `layouts.py`'ye `sinema` eklenir: görsel tam ekran (`#root .scene.with-support` içinde `.support` `inset:0`), başlık üstte küçük şeritte, altyazı alt üçte birde, Kömür köşede küçük (parça 3'e kadar `kose`). Okunurluk için görselin alt ve üst kenarında hafif koyu gradyan.
2. **Kadrajlar:** `shots` yoksa otomatik üretilir: konuşma süresini 2–3 sn parçalara böler, yatay resimde sırayla sol-orta-sağ odak seçer (x: 25 → 50 → 75, scale 1.15 → 1.35); bu varsayılan Gemini'ye bağımlı değildir. Gemini istenirse `visual_plan`'a odak yazar, sonraki parçada.
3. **Hareket:** her kadraj içinde sürekli yavaş `scale` + küçük kayma (`ease: none`); kesme noktaları konuşma cümle/kelime sınırına yaslanır, ortasına düşmez. Aynı sahnede ardışık kadraj yönleri zıt olur (monoton sallantıdan kaçınma).
4. **Çözünürlük:** kayma ve yakınlaşma için görselin gerçek piksel boyutu denetlenir; kırpılan bölge 1080 px'in altına düşecek kadar büyütme (scale üst sınırı) yapılmaz. Yeni görsel planları dikey (1024x1536) istenmeli; bu, `visuals.py` istemindeki en-boy bilgisi için bir sonraki küçük adım, parça 1'de yalnız eksik olup olmadığı denetlenir.
5. **Denetim (`check_scenes.py`):** `layout: sinema` yalnız görseli olan sahnede geçerli; `shots` aralığı, sırası ve en fazla 5 kadraj kontrolü; geçersiz değer HATA, uygunsuz çözünürlük UYARI. Eski sahneler etkilenmez.
6. **Kabul ölçütleri:** (a) mevcut tüm testler geçer ve `layout`/`shots` olmayan bir sahnenin HTML'i değişmez; (b) 21. videonun sessiz provası sinema düzeniyle üretilir; 3 sahneden alınan karelerde görsel tam ekran, başlık ve altyazı okunur, Kömür görünür; (c) bir sahnede en az 2 kadraj kesmesi karelerde doğrulanır; (d) kullanıcı provayı izleyip onaylar.

## Test planı
Önce başarısız testler: `shots` doğrulama, otomatik kadraj üretimi (süre → kesme noktaları), `sinema` düzeninin HTML'i, eski sahnenin değişmemesi. Sonra uygulama; sonra `python build.py --preview` ile gerçek prova ve `npx hyperframes snapshot` kareleri.

## İş bölümü
Küçük ve çok dosyalı: `layouts.py`, `supporting.py`, `build.py`, `check_scenes.py`, testler. Büyük kod işi olarak Neon'a (agy) verilir, ben tasarımı, diff'i ve kareleri denetlerim; bu, CLAUDE.md "büyük iş düzeni"ne uygundur ve başlamadan önce kullanıcıya söylenir.

## Açık nokta (inşaatçıya bırakıldı)
Kadraj geçişi sert kesme mi çapraz solma mı: provada ikisi de denenir, daha az titreyeni seçilir.
