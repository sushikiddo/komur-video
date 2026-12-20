# Doğal anlatım ve ses karşılaştırması

Fikir → Gemini yazımı → Gemini denetimi → inceleme/onay → render akışı aynıdır. `app/config.json` içindeki yazar (`gemini-4-hydrogen-medium`) ve denetçi (`gemini-4-neon-medium`) değiştirilmedi. Ses seçilen yerel VoiceStudio anlatıcısıyla tam metin olarak üretilir.

## İnceleme ekranı

- **Konuşma ve ses:** yedi anlatıcıdan birini seçebilirsin. Normal duraklama sınırı 0.15–3 saniye. Sınır yalnız gereğinden uzun, gerçekten sessiz boşluklara uygulanır. Cümle sonlarında en az 0.9, soru/üç nokta sonrasında en az 1.2 saniyeye kadar doğal aralar korunur.
- **Telaffuz:** her satır `API = ey pi ay` gibi tek yazım ve bir veya birden fazla okunuş kelimesi. Ekran yazımı değişmez. Büyük/küçük harf eşleşmesi tamdır; ek almış kelime için ayrıca okunuş tanımlanabilir.
- Sahnedeki numaralı kelimeler üzerinden **vurgu** ve **duraklama koruma** seçilebilir. Numaralar 1 tabanlıdır; ses etiketleri sayılmaz. Duraklama koruma yeni sessizlik eklemez, var olan aranın kısaltılmasını engeller.
- **Seçili bölümü dinle:** tam metin bağlamıyla tek kayıt alınır, seçilen sahneler yerelde kırpılır. Aynı metin ve ses için saklanan kayıt tekrar kullanılır.
- **Ham okuma:** yerel motordan gelen kayıt. **Finaldeki gibi:** aynı okumaya render'daki sessizlik düzenleme, ses seviyesi ve müzik/efekt karışımı uygulanır. Önizleme müzik seçerse seçim taslağa yazılır; mevcut kök `scenes.json` ve video sesi değiştirilmez.
- **Yeni okuma üret:** seçilen sesle yeni bir alternatif üretir. **Saklanan okumalar** listesinden önceki alternatif seçilebilir. Son dinlenen okuma taslakta seçili kalır ve render o kaydı kullanır.
- Metin, telaffuz veya anlatıcı değişince önceki seçimin eşleşmesi iptal edilir. Görsel değişiklikler ve duraklama/vurgu düzenlemeleri ham sesin yeniden üretilmesini gerektirmez.

## Yerel kayıtlar

`.voice-cache/` kalıcıdır, git'e girmez ve render temizliğiyle silinmez. Her istek, konuşma metni, anlatıcı ve model ile anahtarlanır; alternatifler atomik yazılır. Taslaktaki `voice_take` yerel kayıt kimliğidir. Taslağı başka bilgisayara taşırsan bu alanı kaldır veya ilgili yerel ses önbelleğini de taşı. Önceki ses sağlayıcısıyla alınan kayıtlar arşivde kalır.

Yerel motorun ürettiği ses dalgası ve duraklamalar üzerinden kelime zamanları tahmin edilir. Kelime vurgusu ve altyazı sınırları sese tam oturmayabilir. Hatalı veya eksik zaman verisi render'ı durdurur. Uzun aralar, düşük ses/taşma ve hızlı geçen altyazılar uyarılır. Nefes, iç çekme ve tepkiler kelime aralığı sessiz sanılarak kesilmez.

## CLI

```sh
python build.py --preview app/draft/scenes.json
python build.py --preview app/draft/scenes.json --preview-mode raw --from-scene 1 --to-scene 3
python build.py --preview app/draft/scenes.json --new-take
```

CLI sahne aralığı 0 tabanlıdır, son sınır dahil değildir. Uygulamada sahneler 1 tabanlı görünür. CLI önizleme raporu `.build/preview.json`, sesi `.build/preview.mp3` yolundadır; rapordaki okuma kimliğini taslağa uygulama kaydeder. CLI kullananlar `voice_take` alanını kendileri seçebilir.

## Doğrulama

```sh
python -m pytest tests -q
```

Testler sentetik PCM üzerinde gerçek sessizlik/nefes korumasını, yerel ffmpeg işlemlerini, telaffuz-zaman eşlemesini, saklanan alternatiflerin tekrar kullanımını ve önizleme/render ortak yolunu doğrular. Gerçek ses kalitesi ayrıca dinlenerek karşılaştırılmalıdır.
