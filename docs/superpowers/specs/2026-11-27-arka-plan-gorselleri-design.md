# Konuya göre arka plan görselleri

## Neden
Anlatım görselle de desteklensin. Şu an arka plan dünya boyunca sabit ve konudan habersiz. Her sahnenin arkasında anlatılan şeyi gösteren soluk, hareketli bir ikon olsun (para konuşulurken grafik, güvenlikte kilit).

Deneme 11. videoda (uzay) yapıldı ve onaylandı. Görünüm aynen o deneme gibi olacak.

## Kararlar
- **Kaynak:** HeyGen ücretsiz ikon kataloğu (`GET /v3/assets/search?query=&type=icon&limit=4`).
  - Giriş müzikteki gibi `heygenAuthHeaders()` ile yapılır. heygen CLI gerekmez.
  - Dönen ikonlar 200x200, şeffaf, siyah çizim PNG'ler.
- **Veri:** Sahnede isteğe bağlı `"bg": "<İngilizce, 1-3 kelimelik somut nesne>"` alanı (`"rocket"`, `"brick wall"`). Alan yoksa o sahnede görsel olmaz.
- **Önbellek:** İkonlar `assets/bg/<sorgu-slug>-<i>.png` olarak saklanır (git'e girmez). Aynı sorgu yeniden render'da internete gitmez.
- **Görünüm:** Sahnenin ilk çocuğu `.bgart` katmanı olur, başlık, kart ve Kömür'ün arkasında kalır.
  - **Ana ikon:**
    - 880x880 boyutunda, `left:100px; top:360px` konumunda.
    - CSS `mask` ile `var(--accent)` rengine boyanır.
    - Sahne boyunca `scale .82→1.1` ve `rotation -5→5` hareketi yapar, ilk 0.7 sn'de belirir.
  - **İki uydu ikon:**
    - 250x250 boyutunda, `var(--muted)` renginde, opaklık .15.
    - Biri sol üstte (`left:-30px; top:150px`), biri sağ altta (`right:-20px; top:1330px`).
    - Sahne boyunca `y 50→-50` süzülür.
  - **Değerler:** Spike'taki CSS ve GSAP değerleri aynen kullanılır.
- **Dolu ikon sorunu:**
  - Her ikonun doluluk oranı ölçülür: alfa > 0 olan piksellerin oranı, ffmpeg ile, stdlib dışı paket olmadan.
  - Ana ikon: 4 aday içinde doluluğu 0.35 ve altında olan ilk aday, yoksa en az dolu olan.
  - Ana ikonun opaklığı: `0.17 * min(1, 0.25 / doluluk)`, alt sınır 0.08.
  - Uydu ikonlar: kalan adaylardan ilk ikisi. Aday sayısı yetmezse uydu olmaz.
- **Hata:** Ağ, giriş ya da sonuç yoksa `UYARI` yazılır ve o sahne görselsiz render edilir. Render durmaz.
- **Kapatma:** Kökte `"bg": false` tüm görselleri kapatır.
- **Eski videolar:** `bg` alanı olmayan videonun HTML'i bugünkünün birebir aynısı kalır. CSS yalnız en az bir sahnede görsel varsa eklenir; altın HTML testi değişmez.
- **Denetim (`check_scenes.py`):**
  - `bg` boş, metin dışı ya da 4 kelimeden uzunsa HATA.
  - ASCII olmayan harf varsa HATA, çünkü sorgu İngilizce olmalı.
  - 3 ve daha fazla sahneli videoda hiçbir sahnede `bg` yoksa UYARI: "arka plan görseli yok".
- **Gemini istemleri:**
  - Yazar (writer) her sahneye `bg` yazar: o sahnenin anlattığı şeyi gösteren tek, somut, ikonlaşabilir nesne. Soyut kavram yazılmaz.
  - Denetçi (auditor) ve onarım (repair) istemleri `bg` alanını korur.
- **Uygulama:** İnceleme ekranında her sahnede düzenlenebilir bir "Arka plan görseli (İngilizce)" alanı olur.

## Kapsam dışı
- Fotoğraf ya da video arka planlar.
- Görsel üretimi (generation).
- Yerel ikon kütüphanesi.
