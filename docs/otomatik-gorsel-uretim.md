# Otomatik görsel üretimi

Yeni Gemini senaryolarında her sahne ilgili bir yerel image/video kaydı seçer veya `visual_plan` hazırlar. Yeni taslağın ilk denetimi ve son denetimi bu koşulu arar; eksik plan, mevcut onarım adımına hata olarak gider. Eski senaryolar ve elle düzenlenen taslaklar çalışmaya devam eder.

Plan, somut bir çekim tarifi ile aynı olaya ait katmanlı animasyonu içerir. Gemini yazar/denetçi model kimlikleri değişmez. Gerçekçi görüntüyü, bilgisayarda kurulu ve ChatGPT ile giriş yapılmış Codex'in yerleşik görsel aracı üretir. Yeni API anahtarı veya ayrı ücretli servis gerektirmez; mevcut hesap erişimi/kotası geçerlidir. Bu işlem her yeni senaryo sonrasında otomatik yürür. Plan editörde değişirse render öncesinde de yeniden çözülür.

Kod, yalnız görsel isteğini boş bir çalışma klasörüne verir; proje dosyaları ve `.env` gönderilmez. Çalışan görsel aracının döndürdüğü oturum kimliğiyle **yalnız o oturuma ait tek PNG** alınır. Başka sohbetin en yeni resmi taranmaz. Dosya yerel medya içe aktarma denetiminden geçer ve `assets/support` içinde kaynak bilgisiyle saklanır.

Aynı çekim tarifi aynı önbellek anahtarını kullanır. Dosyanın özeti doğrulanır; tekrar denemede ve art arda aynı çekimi kullanan sahnelerde yeni görsel isteği yapılmaz. Önceki bir görsel isteği başarısızsa altı saat boyunca otomatik tekrarlanmaz. Bu sürede veya `mode=animation` seçildiğinde Gemini'nin o sahne için çizdiği hareketli canlandırma kullanılır. Kullanıcının elle seçtiği fotoğraf/video korunur. Konuşma metni, Alp kaydı ve ses isteği değiştirilmez.

Animasyonlar `scene_art.py` tarafından doğrulanan sınırlı çizim verisidir: renk, SVG koordinatları ve sonlu nesne hareketleri. Üretilmiş HTML/JavaScript, ağ adresi, dış dosya, olay işleyicisi ve keyfi SVG etiketi çalıştırılmaz. Başlık ve altyazılar mevcut kompozisyon sisteminde kalır. Üretim türü kaynak/paylaşım açıklamasında belirtilir; ekrana “Açıklayıcı model” etiketi eklenmez.

## Kabul denemeleri

- Gerçek görsel aracıyla arı–çiçek fotoğrafı oluşturma ve oturuma bağlı aktarım.
- Aynı çekim planının önbellekten tekrar kullanılması.
- Görsel servisi kullanılamadığında yanardağ/kül/orman canlandırması.
- Doğrudan Dünya/uydu animasyonu.
- Ses servisi çağırmadan kısa MP4 çıktıları; her dosyada sıfır ses izi, 1080×1920 görüntü, HyperFrames kontrolü ve kare incelemesi.

Sesin doğallığı bu sessiz görsel denemelerin kapsamında değildir; bu değişiklik yeni bir Alp okuması üretmez.

29 Kasım 2026 kabul sonucu: Gemini üç planı yazdı; şemalar doğrulandı. Gerçek görsel aracı ve aynı oturumdan dosya aktarımı çalıştı. İlk çalıştırmada bir arı görseli isteği yapıldı; tekrar derlemede aynı dosya kullanıldı. Yanardağ denemesinde servis başarısızlığı özellikle simüle edildi; ikinci sahne/tekrar derlemede yeni istek yapılmadı. Üç kompozisyon HyperFrames kontrolünden geçti ve kareleri incelendi. Üç MP4'ün tamamı 1080×1920 ve sıfır ses izidir: arı 10.44 sn, yanardağ 9.01 sn, uydu 10.74 sn. Sonlu dönüş merkezi desteği uyduyu gezegen çevresinde hareket ettirir. 850 testlik tam paket ve son değişikliklerden sonra 45 ilgili akış testi geçti; gizli bilgi taraması temizdir.

Taşınabilir örnekler: `examples/otomatik-gorsel-ari-cicek.json`, `examples/otomatik-gorsel-yanardag.json`, `examples/otomatik-gorsel-uydu.json`. Sessiz çıktıların senaryo/kontrol dosyaları video klasörü yerine ayrı kaynak klasörüne kaydedilir.
