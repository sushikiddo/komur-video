# Doğal anlatım: onaylanan ilk üç paket

Kullanıcı 27 Kasım 2026 tarihinde önerilen 1, 2 ve 3. paketlerin uygulanmasını istedi. Amaç, otomatik video hattını korurken konuşmayı, karakter hareketlerini ve editörün dinleyerek seçim yapmasını geliştirmek.

## Yaklaşım

Mevcut ElevenLabs v4, Alp sesi ve tek parça ses üretimi korunur. İnsan kaydı/ses dönüştürme dördüncü pakettir ve kapsam dışıdır. Yeni sağlayıcı veya bağımlılık gerekmez: Python standart kütüphanesi, ffmpeg, mevcut yerel web uygulaması ve HyperFrames kullanılır.

## Paket 1

- Yazar önce doğal konuşmayı kurar, sonra sahnelere böler. Zorunlu ton, tepki ve hareket kotaları kaldırılır; Kömür sıcak, meraklı ve ölçülü kalır. Denetçi/onarım aynı kuralları izler.
- Kelime aralığı tek başına kesim izni değildir. Yalnız ölçülmüş sessizlik kesilir; nefes ve tepkiler korunur. Noktalama ve açıkça korunan kelime-sonrası duraklamalar gözetilir. Zamanlar kesimle birlikte kaydırılır.
- Final önizlemesi tam metnin seçili okumasını render ile aynı işlem zincirinden geçirir. Bölüm seçimi sonda yerel kırpma yapar; böylece bağlam ve tonlama değişmez. Müzik seçimi taslağa kaydedilir, kökteki videoya dokunulmaz.

## Paket 2

- Ağız son konuşma kaydının enerji zarfından, sessizlikte kapalı olarak hareket eder. Göz kırpma ve küçük baş/bakış hareketleri deterministiktir; ton ve vurguya bağlanır.
- Altyazı grupları kelime sayısının yanı sıra noktalama, duraklama, bağlaçlar ve uzunluğu dikkate alır. Vurgu yalnız seçilen kelimelerde gösterilir. Eski taslaklar okunabilir kalır.

## Paket 3

- İçerik, ses, model ve ayarlar ile anahtarlanan kalıcı yerel okuma önbelleği; birden fazla alternatif ve açık seçim. Seçilen aynı kayıt render'da yeniden kullanılır. Yeni alternatif yalnız kullanıcı eylemiyle üretilir.
- Yerel telaffuz sözlüğü: ekrandaki yazım değişmez; bir kelimenin birden çok ses sözcüğüne dönüşmesi zaman eşlemesinde korunur.
- Metindeki tekrarlar ve doğrulanamayan deneyim ifadeleri uyarılır. Zaman eşlemesi, ses taşması, sessiz kayıt, uzun boşluk ve altyazı okunabilirliği denetlenir. Bunlar doğallık garantisi/puanı değildir.
- İnceleme ekranında ses ayarları, telaffuz, vurgu, korunacak duraklama, alternatif seçimi, bölüm seçimi ve ham/final dinleme bulunur. Meşgul iş kilidi, yerel sunucu kaynak denetimi ve yol sınırları korunur.

## Başarı kanıtı

Sentetik ses ile nefes/kelime korunması ve senkron; sahte sağlayıcı ile önbellek/alternatif/seçim/önizleme-render eşliği; tüm mevcut testler; tarayıcıda editör akışı; HyperFrames kontrolü ve kare incelemesi. Gerçek ElevenLabs kalite kıyaslaması anahtar yoksa yapılmış gibi raporlanmaz.
