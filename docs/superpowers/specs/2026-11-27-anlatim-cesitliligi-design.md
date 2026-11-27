# Anlatım çeşitliliği: sahne düzenleri, Kömür hareketi, efektler, anlatım tarzları

## Neden
Onur: dünyalar (21 tema) renk ve süs değiştiriyor ama her video aynı iskelette: başlık → kart → altyazı → altta ortada Kömür; anlatım hep kanca → "Birincisi, İkincisi…" maddeleri → yorum çağrısı. Videolar birbirine benziyor. İstenen: farklı anlatış tarzları, Kömür arada yer değiştirsin, görsel efektler, hep aynı kart düzeni olmasın.

## Hedefler
- Sahne başına düzen seçimi (kart her zaman ortada olmasın).
- Kömür sahneler arasında animasyonla yer ve boy değiştirsin.
- Sahne içi efektler: kamera itişi/kayması, parçacık patlaması, sarsıntı, vurgu.
- Video başına anlatım tarzı; son 3 videonun tarzı yasak (dünyalardaki gibi).
- Gemini hepsini seçer; denetim tekdüzeliği uyarır.

## Hedef dışı
- Yeni dünya eklemek, ses/ElevenLabs akışını değiştirmek, platforma yükleme.
- Kömür'e yeni çizim/poz seti (yalnız konum, boy, yön, giriş/çıkış hareketi).

## Anti-hedefler
- Herhangi bir dünyada yazı kartın/Kömür'ün altında kalırsa (HyperFrames `text_occluded`) iş başarısız sayılır.
- Rastgelelik yok: `Math.random`/`Date.now` yasak; parçacıklar sahne id'sinden tohumlanır.
- Eski `scenes.json`'lar (yeni alanlar olmadan) bugünkü gibi görünmeye devam eder.

## Yaklaşımlar
1. **Sahne düzenleri + Kömür hareketi + efektler + anlatım tarzları (seçildi).** Dört şikâyeti birden karşılar, mevcut dünyalarla çalışır.
2. Yalnız anlatım tarzları: ucuz ama ekran aynı kalır; asıl şikâyeti çözmez.
3. Tarz başına ayrı şablon: en farklı ama 21 dünya × şablon bakımı ağır.

## Tasarım

### Sahne alanları (hepsi isteğe bağlı, yoksa bugünkü davranış)
- `layout`:
  - `kart` (varsayılan, bugünkü)
  - `yan`: Kömür sol altta küçük, kart sağa kayık ve Kömür'e doğru konuşma balonu kuyruğu
  - `dev`: kart yok, başlık satırları ekranı dolduran dev kinetik yazı (kelime kelime vurularak gelir), Kömür köşede küçük
  - `yakin`: kart yok, Kömür büyük ve ortada (bugünkü `visual: none` görünümü), başlık üstte
  - `ust`: kart üste, başlık kartın altına; Kömür sağ altta
- `komur`: `orta` | `sol` | `sag` | `kose` | `buyuk` | `gizli`. Yoksa düzenin varsayılanı. Kömür tek bir global öğe; sahne başında GSAP ile yeni konuma kayar (0,5 sn, yumuşak), `gizli` kenardan dışarı kayar, sonraki sahnede kenardan girer. Konuma göre yönünü (scaleX) çevirebilir.
- `fx`: liste, en fazla 2: `itis` (sahne boyunca kamerada yavaş yakınlaşma), `kayma` (yatay kamera kayması), `parcacik` (sahne başında tohumlu parçacık patlaması, dünya renkleriyle), `sarsinti` (kart/damga anında kısa sarsıntı), `vurgu` (başlıktaki satır altına süpürülen vurgu şeridi).
- Kamera: sahne içeriği (Kömür hariç ya da dahil, uygulayan karar verir) bir `#cam` sarmalayıcıda; `itis`/`kayma` onu tween'ler, sahne sonunda sıfırlanır.
- Çıkış: her sahnenin öğeleri bitişten ~0,25 sn önce kısa bir çıkış animasyonu yapar (bugün aniden kayboluyor).
- Yeni görsel tür `vs`: önce/sonra ya da mit/gerçek bölünmüş ekran. Alanlar: `a` ve `b` (her biri `{"label": str, "text": str}`), `b` sonradan gelir, aradaki çizgi süpürülür.

### Anlatım tarzları (`styles.py`, kökte `"style": "<kimlik>"`)
- `klasik`: kanca → maddeler → çağrı (bugünkü)
- `geri-sayim`: "3… 2… 1…" en iyiden en iyiye doğru sayım, son madde en çarpıcı
- `soru-cevap`: izleyicinin sorusu → Kömür'ün cevapları; `ask` ve `chat` ağırlıklı
- `mit-gercek`: yaygın inanış → gerçek; `vs` ve `lie` ağırlıklı
- `hikaye`: küçük bir senaryo (biri bir sorunla karşılaşır → ne denedi → çözüm)
- `once-sonra`: sorunlu hâl → yöntem → sonuç; `vs` ağırlıklı

Her tarz: kimlik, ad, yazar için 2-3 cümlelik yapı tarifi ve önerilen düzen/tür karışımı. Yazar talimatı (writer.txt) tarz listesini ve yasakları `{styles}` ile alır; son 3 videonun tarzı (commit geçmişindeki `scenes.json`, yoksa `klasik`) yasak. Yazar tüm sahnelerde düzeni karıştırır, en az 3 farklı düzen, Kömür en az 2 kez yer değiştirir.

### Denetim (`check_scenes.py`)
- Bilinmeyen `layout`/`komur`/`fx`/`style` değeri: hata. `vs` alanları eksik: hata.
- 3 sahne üst üste aynı düzen: uyarı. Tüm sahneler aynı düzen: uyarı. Hiç `fx` yok: uyarı.
- Bilinmeyen/yasak tarz: hata (dünya denetimi gibi, `--banned-styles`).

### Uygulama
- İnceleme ekranında tarzın adı görünür (yalnız okunur); değiştirmek için "Tekrar yaz".
- Denetçi talimatı yeni alanların kurallarını da bilir.

## Uygulayana kalanlar
Tam piksel konumları, efekt süreleri, kolaylaştırma eğrileri, parçacık sayısı ve şekli: her dünyada okunur ve `text_occluded` çıkmayacak şekilde seçilir.

## Doğrulama
- Birim testleri (pytest): yeni alanların HTML'e/zaman çizelgesine yansıması, denetim kuralları, tarz yasakları.
- Her düzen × her `komur` × `vs` içeren bir deneme `scenes.json` ile **21 dünyanın hepsinde** `python tools/world_check.py <dünya>` temiz (önemli bulgu yok).
- `hyperframes snapshot` kareleriyle görsel kontrol (en az 3 dünya: gece, neon, defter).

## Uygulama sırası
1. Motor: `layout`, `komur`, `fx`, kamera, çıkışlar, `vs`, denetim kuralları, testler, 21 dünya kontrolü.
2. Anlatım: `styles.py`, yazar/denetçi/onarım talimatları, son 3 tarz yasağı (pipeline + core), arayüzde tarz adı, testler.
