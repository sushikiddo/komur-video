# Kömür Paylaşım (Chrome Eklentisi)

Kömür Video üretim föyündeki **"TikTok'a hazırla"**, **"Instagram'a hazırla"** ve **"YouTube'a hazırla"** tuşları normal Chrome pencerende yeni bir sekme açar; bu eklenti o sekmede video, kapak görseli ve ilgili platform başlık/açıklamasını otomatik doldurur.

## Kurulum (bir kez)

1. Chrome'da `chrome://extensions` adresini aç.
2. Sağ üstten **Geliştirici modu**nu aç.
3. **Paketlenmemiş öğe yükle** düğmesine bas ve bu klasörü (`tools/komur-chrome-extension`) seç.

## Ne yapar?

- Yalnızca Kömür sunucusunun açtığı `#komur=<anahtar>` adresli sekmede çalışır; normal TikTok/Instagram/YouTube gezinmesine dokunmaz.
- Anahtarı adres çubuğundan hemen siler, yerel Kömür sunucusundan (`http://127.0.0.1:8765`) tek kullanımlık video, kapak ve açıklama verisini alır.
- TikTok Studio, Instagram veya YouTube Studio yükleme penceresinde alanları doldurur (YouTube'da Görünürlük adımında durur) ve föye adım adım durum bildirir.

## İzinler

Eklenti hiçbir genel izin istemez; yalnızca şu dört adresle sınırlı `host_permissions` tanımlar:

- `https://www.tiktok.com/*`
- `https://www.instagram.com/*`
- `https://studio.youtube.com/*`
- `http://127.0.0.1:8765/*`

Uzak kod yüklenmez, başka hiçbir sunucuya istek gönderilmez.

## Güvenlik: Paylaş'a asla basılmaz

- Tüm tıklamalar `gate.js` içindeki tek kapıdan (`KomurGate.canClick`) geçer.
- Öğenin kendisinde veya tıklanabilir atasında (`button`, `[role=button]`, `a`, `[role=menuitem]`, `[role=tab]`) yasak paylaşım sözcüklerinden biri (`paylaş`, `gönder`, `yayınla`, `share`, `post`, `publish` vb.) varsa ya da etiket okunamazsa tıklama engellenir.
- Taslak dolduktan sonra eklenti durur; son kontrol ve **Paylaş** tıkı her zaman sendedir.
