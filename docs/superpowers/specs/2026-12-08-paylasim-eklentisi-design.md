# Paylaşım eklentisi: normal Chrome'da yeni sekme (2026-12-08)

Yedek: `yedek/paylasim-ayri-chrome` etiketi (ayrı Chrome profili + Playwright/CDP, çalışan hâl). Beğenilmezse `git switch main` ile o hâle dönülür; iş `paylasim-eklenti` dalında.

## Amaç
Föydeki "TikTok'a paylaş" / "Instagram'a paylaş" tuşu, kullanıcının **açık olan normal Chrome'unda yeni sekme** açsın; video, kapak ve o platformun açıklaması eskisi gibi kendiliğinden dolsun. **"Paylaş"a asla basılmaz**, son tık kullanıcıda. YouTube metin tuşu değişmez.

## Neden eklenti
Normal Chrome'u dışarıdan yönetmek için hata ayıklama kapısı gerekir: Chrome 136+ bunu asıl profilde açmıyor, açılsa da her yerel program tüm oturumları yönetebilir. Kömür'e özel küçük bir eklenti yalnız TikTok/Instagram yükleme sayfalarında ve yerel Kömür sunucusuyla çalışır.

## Akış
1. Föyde tuş → `POST /api/share/start {platform, slug}` (uç adı ve föy aynı kalır).
2. Sunucu: slug ve dosyaları doğrular (video, kapak, `-aciklama.txt` → `parse_description`, karakter sınırı), **tek kullanımlık rastgele anahtar** üretir (`secrets.token_urlsafe(32)`, 15 dk geçerli, bellekte), durumu `working` yapar ve yükleme adresini normal Chrome'da yeni sekmede açar:
   - TikTok: `https://www.tiktok.com/tiktokstudio/upload#komur=<anahtar>`
   - Instagram: `https://www.instagram.com/#komur=<anahtar>`
   - Mac: `open -a "Google Chrome" <url>`; Windows: bulunan `chrome.exe <url>` (açık Chrome'a sekme ekler). Chrome yoksa anlaşılır hata.
3. Eklentinin içerik betiği adres çubuğundaki `#komur=` anahtarını okur, hemen adresten siler (`history.replaceState`), arka plan çalışanına iletir.
4. Arka plan çalışanı (host izni olduğundan CORS/yerel ağ engeline takılmaz) `http://127.0.0.1:8765/api/share/payload?token=…` → `{platform, text}` ve `/api/share/file?token=…&kind=video|cover` ile dosyaları alır, içerik betiğine parça parça (≤8 MB base64) aktarır.
5. İçerik betiği dosyaları `DataTransfer` ile `input[type=file]`'a koyar ve `DEVIR.md`'deki seçicilerle eski Playwright adımlarının aynısını yürütür (TikTok: video → açıklama → Kapağı düzenle → kapak → Kaydet; Instagram: Yeni Gönderi → Gönderi → video → Tamam → Kırp → Orijinal → İleri → Kapak/Bilgisayardan seç → İleri → açıklama → dur).
6. Her adımda `POST /api/share/report {token, state, message}`; föy bunu mevcut `/api/share/status` sorgusuyla gösterir (`working` → `done`/`error`). 45 sn içinde eklentiden hiç ses gelmezse durum `error`: "Eklenti yanıt vermedi. Kurulu mu? (Kurulum: …)".

## Güvenlik kuralları (değişmez)
- Tıklama kapısı JS'te aynen: tıklanacak öğe ve tıklanabilir atası (`button,[role=button],a,[role=menuitem],[role=tab]`) metin/aria-label/title sözcük sözcük `FORBIDDEN_WORDS` ile denetlenir; okunamazsa tıklanmaz. Tüm tıklamalar tek kapıdan.
- Açıklama yazımında yalın Enter tuş olayı yok; satır sonu Shift+Enter karşılığıyla ya da metin ekleme olayıyla.
- Anahtar: tek kullanımlık, 15 dk, yalnız o slug'ın üç dosyası; `report` `done`/`error` olunca anahtar geçersiz. Uçlar yalnız 127.0.0.1'de. Dosya yolları yalnız çıkış klasöründen, slug doğrulamasıyla.
- Eklenti izinleri yalnız: `https://www.tiktok.com/*`, `https://www.instagram.com/*`, `http://127.0.0.1:8765/*`. Uzak kod yok, başka siteye istek yok.

## Kaldırılanlar
Playwright/CDP yolu (`_ensure_chrome`, `_connect`, 9333 portu, `.studio/share-chrome` profili kullanımı) koddan çıkar; Playwright bağımlılığı gerekmez. (Profil klasörü diskte kalır, git dışı.)

## Kurulum (bir kez, kullanıcı)
`chrome://extensions` → Geliştirici modu → "Paketlenmemiş öğe yükle" → `tools/komur-chrome-extension/`. Föyde eklenti yanıt vermezse bu adım gösterilir. Belgeler: `CLAUDE.md` ve `DEVIR.md`.

## Testler
- Python (`tests/test_share.py`): anahtar üretimi/süresi/tek kullanım, payload ve dosya uçları (yanlış anahtar, süresi dolmuş, başka slug), report durum geçişleri, Chrome açma komutu (sahte), zaman aşımı mesajı, Paylaş'a basmama ilkesinin JS'te korunduğu.
- JS (`node --test tests/extension/`): tıklama kapısı (yasak sözcük öğede/atada, okunamayan öğe), anahtarın adresten okunup silinmesi, parça birleştirme.
- Canlı deneme kullanıcıyla: video 28, hiçbir şey paylaşılmadan.
