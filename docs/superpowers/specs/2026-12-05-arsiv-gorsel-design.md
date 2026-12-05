# Gerçek arşiv görseli önce, Gemini sonra (tasarım)

## Neden
Gemini görsel kotası görünmez ve kısa; bugün üretimi durdurdu. Kömür'ün konuları çoğunlukla tarih/teknoloji; Wikimedia Commons'ta bu olayların gerçek, serbest lisanslı fotoğrafları var (ör. 1947 güve defteri, kamu malı). Gerçek kaynak canlandırmadan daha inandırıcıdır ve kota harcamaz.

## Hedef / hedef dışı
- Hedef: sinema sahnesinde önce gerçek arşiv fotoğrafı, bulunamazsa mevcut Gemini üretimi.
- Hedef dışı: video arşivi, stok fotoğraf siteleri (Pexels/Unsplash; anahtar ister), sinema dışı sahneler.
- Anti-hedef: konuyla ilgisiz ya da lisansı belirsiz görsel koymak; kaynak göstermemek.

## Yaklaşımlar
1. **Wikimedia Commons API (seçilen):** ücretsiz, anahtarsız, lisans bilgisi API'den gelir.
2. Stok foto siteleri: anahtar ister, tarihsel olaylarda zayıf.
3. Gemini'ye "arşiv benzeri" ürettirmek: kota harcar ve projede yasak (sahte arşiv).

## Tasarım
- `visual_plan` isteğe bağlı `archive`: İngilizce, 2–6 kelimelik Commons arama sorgusu (Gemini yazar; yalnız gerçek, belgelenmiş olay/nesne varsa).
- Yeni `archive.py`: Commons `search` + `imageinfo/extmetadata` (User-Agent zorunlu, zaman aşımı 20 sn). Kabul: lisans PD, CC0 veya CC BY (SA ve NC hariç), en kısa kenar ≥ 700 px, jpg/png. İlk uygun sonuç; en büyük 1600 px sürüm indirilir, `media_store` ile içe aktarılır, `source`=Commons sayfası, `credit`=yazar, `license`=lisans adı. Önbellek anahtarı sorgu.
- `visuals.prepare`: sinema sahnesinde `archive` varsa önce arşiv; bulunamazsa ya da ağ hatasında sessizce Gemini'ye düşer (kota kuralları aynen).
- Kaynak açıklamaya `attributed_post` ile zaten yazılır; ekranda yazı yok.
- Testler ağsız: HTTP sahte; lisans süzgeci, boyut süzgeci, düşüş yolu, kaynak alanları.

## Açık
- İlgisiz sonuç riski: yalnız ilk 5 sonuca bakılır, dosya adında sorgunun en az bir anlamlı kelimesi aranır; inceleme ekranında görsel zaten görünür, kullanıcı değiştirebilir.
