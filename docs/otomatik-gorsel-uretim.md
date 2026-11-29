# Otomatik görsel üretimi

Yeni Gemini senaryolarında her sahne ilgili bir yerel image/video kaydı seçer veya `visual_plan` hazırlar. Yeni taslağın ilk denetimi ve son denetimi bu koşulu arar; eksik plan, mevcut onarım adımına hata olarak gider. Eski senaryolar ve elle düzenlenen taslaklar çalışmaya devam eder.

Plan, somut bir çekim tarifi ile aynı olaya ait katmanlı animasyonu içerir. Gemini yazar/denetçi model kimlikleri değişmez. Gerçekçi görüntüyü, bilgisayarda kurulu ve ChatGPT ile giriş yapılmış Codex'in yerleşik görsel aracı üretir. Yeni API anahtarı veya ayrı ücretli servis gerektirmez; mevcut hesap erişimi/kotası geçerlidir. Bu işlem her yeni senaryo sonrasında otomatik yürür. Plan editörde değişirse render öncesinde de yeniden çözülür.

Kod, yalnız görsel isteğini boş bir çalışma klasörüne verir; proje dosyaları ve `.env` gönderilmez. Çalışan görsel aracının döndürdüğü oturum kimliğiyle **yalnız o oturuma ait tek PNG** alınır. Başka sohbetin en yeni resmi taranmaz. Dosya yerel medya içe aktarma denetiminden geçer ve `assets/support` içinde kaynak bilgisiyle saklanır.

Aynı çekim tarifi aynı önbellek anahtarını kullanır. Dosyanın özeti doğrulanır; tekrar denemede ve art arda aynı çekimi kullanan sahnelerde yeni görsel isteği yapılmaz. Önceki bir görsel isteği başarısızsa altı saat boyunca otomatik tekrarlanmaz. Bu sürede veya `mode=animation` seçildiğinde Gemini'nin o sahne için çizdiği hareketli canlandırma kullanılır. Kullanıcının elle seçtiği fotoğraf/video korunur. Konuşma metni, Alp kaydı ve ses isteği değiştirilmez.

Animasyonlar `scene_art.py` tarafından doğrulanan sınırlı çizim verisidir: renk, SVG koordinatları ve sonlu nesne hareketleri. Üretilmiş HTML/JavaScript, ağ adresi, dış dosya, olay işleyicisi ve keyfi SVG etiketi çalıştırılmaz. Başlık ve altyazılar mevcut kompozisyon sisteminde kalır. Üretim türü kaynak/paylaşım açıklamasında belirtilir; ekrana “Açıklayıcı model” etiketi eklenmez.

## Konuşmaya bağlı kadraj ve eylem

Fotoğraf artık her sahnede kendiliğinden büyümez. Anlamlı bir ayrıntı varsa `visual_plan` veya geniş `support` içine `focus:{"x":35,"y":60,"scale":1.2}` yazılır. x/y yüzde olarak 0–100, scale 1–1.35 aralığındadır; üçünün de sayı olması gerekir. Kadraj bu noktayı merkez alarak `reveal_word` kelimesinde en fazla 0.65 saniyelik tek yaklaşma yapar ve durur. Pixel, renk veya kanıt değiştirilmez. Dönüşüm zamanlanmış video elemanına değil iç kadraj sarmalayıcısına uygulanır. `focus` yalnız `presentation:"scene"` olan image/video/animation desteğinde geçerlidir. Kamera talimatı önbellek anahtarına girmez: aynı görselin farklı ayrıntıları için yeniden görüntü üretilmez.

Odak koordinatları senaryoda belirlenir; sistem görüntü içindeki nesneyi otomatik tespit ettiğini iddia etmez. Çekim tarifi ilgili nesnenin kadrajdaki konumunu açıkça söylemeli, yedek animasyon aynı konum ilişkisini korumalıdır. Sonuç kare incelemesinde kontrol edilir.

Otomatik planda da `at_word` ve `reveal_word` kullanılabilir; `support` nesnesini önceden doldurmak gerekmez. İkisi görünür konuşmada 1 tabanlı kelime numarasıdır; cevap görsel girişinden önce açılamaz. Planda bu ikisinden biri varsa plan kelime bağlarının sahibidir. İkisi de yoksa eski desteğin bağları korunur. Kullanıcının elle seçtiği gerçek image/video ve kendi kadraj talimatları değiştirilmez.

Animasyon katmanında isteğe bağlı `at_word` eylemi anlatılan kelimeye bağlar. Nesne o kelimede görünür, en fazla 1.2 saniyelik hareketini tamamlar ve sonucu okumak için sabit kalır. Bu alan, katmanın oranla belirlenen eski `appear` zamanının önüne geçer. Eski planlarda `at_word` yoksa `appear`, `move` ve `origin` davranışı sürer. Kelime numarası hem henüz çözülmemiş planda hem hazırlanmış animasyonda metnin kelime sayısına göre denetlenir; geçersiz plan görsel servisine ulaşmaz. Konuşma veya seçili açılış değiştiğinde bu bağlar da güncellenmelidir.

## Kabul denemeleri

- Gerçek görsel aracıyla arı–çiçek fotoğrafı oluşturma ve oturuma bağlı aktarım.
- Aynı çekim planının önbellekten tekrar kullanılması.
- Görsel servisi kullanılamadığında yanardağ/kül/orman canlandırması.
- Doğrudan Dünya/uydu animasyonu.
- Ses servisi çağırmadan kısa MP4 çıktıları; her dosyada sıfır ses izi, 1080×1920 görüntü, HyperFrames kontrolü ve kare incelemesi.

Sesin doğallığı bu sessiz görsel denemelerin kapsamında değildir; bu değişiklik yeni bir Alp okuması üretmez.

29 Kasım 2026 kabul sonucu: Gemini üç planı yazdı; şemalar doğrulandı. Gerçek görsel aracı ve aynı oturumdan dosya aktarımı çalıştı. İlk çalıştırmada bir arı görseli isteği yapıldı; tekrar derlemede aynı dosya kullanıldı. Yanardağ denemesinde servis başarısızlığı özellikle simüle edildi; ikinci sahne/tekrar derlemede yeni istek yapılmadı. Üç kompozisyon HyperFrames kontrolünden geçti ve kareleri incelendi. Üç MP4'ün tamamı 1080×1920 ve sıfır ses izidir: arı 10.44 sn, yanardağ 9.01 sn, uydu 10.74 sn. Sonlu dönüş merkezi desteği uyduyu gezegen çevresinde hareket ettirir. 850 testlik tam paket ve son değişikliklerden sonra 45 ilgili akış testi geçti; gizli bilgi taraması temizdir.

Taşınabilir örnekler: `examples/otomatik-gorsel-ari-cicek.json`, `examples/otomatik-gorsel-yanardag.json`, `examples/otomatik-gorsel-uydu.json`. Sessiz çıktıların senaryo/kontrol dosyaları video klasörü yerine ayrı kaynak klasörüne kaydedilir.
