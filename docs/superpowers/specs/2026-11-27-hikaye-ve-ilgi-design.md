# Kömür: hikâye, hook, açıklayıcı görseller ve hareket

Kullanıcı önceki sekiz önerinin tamamını, anlatılanı destekleyen görselleri, sabit kalmayan Kömür'ü ve Gemini'nin bu kurallara göre üretmesini açıkça istedi. Mevcut doğal anlatım dalı/PR üzerine eklenir; fikir → Gemini yazar → Gemini denetçi → kullanıcı incelemesi → render akışı ve model kimlikleri korunur.

## Onaylanan davranış

1. Her yeni hikâyede tek ana fikir; somut bir açılış, tahmin/soru, gerilim, açıklayıcı kanıt/model ve açılışa dönen sonuç. Açıklama merakı karşılar; sahte kişisel deneyim veya ölçülmemiş sonuç yazılmaz.
2. Üç açılış alternatifi metin olarak hazırlanır; kullanıcı birini seçebilir. Yalnız seçilen metin seslendirilir. Kömür'ün mizahı olaylara verdiği küçük, tutarlı tepkilerle görünür.
3. Dört tanınabilir seri: `deniyor`, `dogru-sanilan`, `bir-soru`, `nerede-hata`. Seri bir içerik biçimidir; gerçek deney yoksa deney yapıldı denmez.
4. Her önemli fikir görünür bir açıklamayla desteklenir: yerel gerçek görüntü/video veya etiketli açıklayıcı model. Yerel dosyalar `assets/` içinde kalır; render ağdan dosya çekmez. Mevcut katalog arka planları korunur. Diyagram/illüstrasyon gerçek ekran kaydı diye sunulmaz.
5. Kömür sahneye ve konuşmanın vurgusuna göre yer değiştirir, görsele bakar, küçük jest ve mizahi tepkiler verir; yazı/görselin önünü kapatmaz. Hareket anlamsız sürekli zıplama değildir ve seek altında deterministiktir.
6. Anlatılan kelimeyle görselin gelişi/cevabın açılması aynı zaman kaynağını kullanır. Görsel ses kapalıyken de ana düşünceyi taşır. Altyazı mobil arayüzlerin açık bıraktığı bölgede kalır.
7. Yerel karşılaştırma ekranında aynı platform ve test grubunun açılışlarına izlenme, 3 sn izleme, tamamlama, ortalama süre, paylaşım ve kaydetme verileri girilebilir. Oranlar hesaplanır; veri yoksa başarı iddia edilmez, farklı platformlar tek kazanana karıştırılmaz. Otomatik sosyal hesap erişimi/yayınlama yapılmaz.
8. Gemini'ye kalıcı bir editoryal rehber ve somut iyi/kötü örnekler her yazım/denetim/onarım işinde verilir. Yerel ölçüm özeti öneri girdisi olabilir, otomatik model fine-tuning'i diye sunulmaz.

## Veri sözleşmesi

- Kökte `story`: `{series, takeaway, promise, payoff_scene}`. Sahne `beat`: `hook|question|tension|proof|reveal|payoff|callback`; ilk hook, son payoff/callback, payoff_scene var olan bir id.
- Kökte `hooks`: 2–3 `{label, text, head:[satır1,satır2]}`. `hook_index` seçili alternatif; `choose_hook(cfg,index)` derin kopyada ilk sahnenin text/say/head'ini değiştirir, eski kelimeye bağlı vurgu/duraklama işaretlerini temizler. Diğer sahneler ve seçili ses güvenli biçimde korunur/iptal edilir.
- Sahne `support`: `{kind, model?, title?, labels?, src?, alt, credit?, at_word?, reveal_word?}`. kind `diagram|image|video`. model `journey|boundary|expansion|flow|comparison|cycle`. Zamanlar 1 tabanlı görünen kelime numarasıdır; yoksa sahne başı. Görsellerde src `assets/` altında mevcut yerel dosya; metin alanları HTML escape edilir. Kredi görünür ve çıktıya kaydedilir. Modelde sayısal ölçü varsa yalnız metinde açıklanan/verilen sayı kullanılır.
- Sahne `blocking`: `anlat|goster|sor|tepki|yaklas|gec`. Sahne içi yol, komur pozisyonu ve kelime zamanlarından çıkar; hareket yeri yazı ve destek görselinden ayrılır.
- Ölçümler yerel `.engagement/metrics.json` dosyasında, benzersiz id, platform/test_id/variant/slug ve kullanıcı ölçümleriyle saklanır. İş kilidi ve atomik dosya yazımı kullanılır; hiçbir sosyal mesaj gönderilmez.

## Kanıt

Mevcut 403 test + yeni sözleşme, kelime-zaman, dosya-yol, hook seçimi/önbellek iptali, ölçüm doğrulaması ve Gemini istem testleri. Tarayıcıda hook seçimi, görsel planı ve ölçüm akışı. Bir örnekte gerçek destek görselleri/diyagramlar ve hareket eden Kömür ile HyperFrames kontrolü, kare inceleme ve MP4. Instagram referansı yalnız gerçekten gözlenen kareler/açıklama üzerinden analiz edilir; ses dinlenmediyse dinlenmiş gibi yazılmaz.
