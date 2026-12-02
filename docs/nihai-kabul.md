# Nihai sürüm kabul kaydı — 28 Kasım 2026

Kabul edilen 14 madde uygulanmıştır: kalıcı karakter rehberi; konu nesneleri ve açıklayıcı modeller; kaynak/lisanslı medya; bölüm hafızası; YouTube OAuth/CSV; dinleme notları/favori; bütün hikâye storyboard; nesne/oyunculuk devamlılığı; ambiyans/olay sesleri; gerçek MP4 denetimi; kalıcı iptal/devam; karakter/önbellek/kota; platform/temiz video/altyazı paketi; güvenli taşınabilir yedek ve başlangıç denetimi.

## Doğrulama

- `python -m pytest tests -q -p no:cacheprovider`: **820 geçti, 3 atlandı**. Atlananlar Windows yerel symlink yetkisi; ZIP içi symlink/yol kaçışı ayrıca test edildi. Kasıtlı yinelenen ZIP testi bir beklenen uyarı üretiyor.
- Yerel gerçek HTTP ve tarayıcı: profil/not, storyboard zamanları, WAV/PNG kaynak bilgisi, CSV tekrar, yedek indirme/yükleme/geri dönüş, masaüstü ve 390px görünüm; istemci hatası/taşma yok.
- Tamamlanmış üç gerçek örnek: `15-dosya-cogaltmak-ile-yedek-almak`, `16-lamba-neden-yanmiyor`, `17-kutudaki-tikirti`. Her birinde 1080×1920/30fps altyazılı ve temiz MP4, kapak, SRT/VTT, paylaşım metni ve Shorts ZIP.
- Her MP4 ffprobe, ses seviyesi, sessizlik, siyah kare ve kare çözümüyle denetlendi; teknik hata yok. Telefon altyazı hızına ilişkin uyarılar raporda korunuyor. Ses ölçüldü; insan tarafından dinlendi diye işaretlenmedi.
- Bilim örneği gerçek ses aşamasından sonra iptal edilip aynı kayıtla devam ettirildi: 1 saklanan take, ikinci TTS yok.
- Ücretsiz kompozisyon provaları HyperFrames check ile geçti; telefon ve olay kareleri incelendi. Kapanıştaki kutu hediyesi ve açık/kapalı devre söylenen nesneyle eşleştirildi.
- Çalışma ağacı ve tüm ulaşılabilir Git geçmişi sır taramasında temiz. Depo özel; tek yönetici proje sahibi; main force push ve silmeye kapalı.

## Korunan sınırlar

Gemini yazar `gemini-4-hydrogen-medium`, denetçi `gemini-4-neon-medium`; Alp ve tam metin TTS/cache akışı korunur. Yeni rehber/örnekler istemlere bağlandı; ağırlık eğitimi veya fine-tuning yapıldığı iddia edilmez. Her örnekte bir tam okuma alınır, temiz sürüm aynı sesi kullanır.

Kullanıcı A/B sesleri henüz dinlemediğini bildirdi. Ses tercihi/dinleme onayı bekliyor; hiçbir otomatik işlem insan kabulü sayılmaz. YouTube bağlantısı OAuth istemcisi ve Google oturumu olmadan bağlantısızdır; canlı izleyici verisi uydurulmadı. Sosyal platforma yayın yapılmadı.

## İşletim

Panel: http://127.0.0.1:8765/ . Videolar ve kapaklar `D:\Kömür Video` klasöründedir. Metin, ses, altyazı, rapor ve ZIP dosyaları aynı diskteki `D:\Kömür Kaynak Video Bilgileri` klasöründe tutulur; yeni üretimler ve yedekten gelen çıktılar da bu ayrımı korur. Panelin indirmeleri kayıtlı dosya özetiyle iki klasörden servis edilir. Kullanıcının mevcut taslağı, `.env`, geçmişi ve eski çıktıları korunur. Yedekte kaynak kod bulunur ama geri yükleme yüklenen kodu kurmaz/çalıştırmaz; anahtar ve OAuth bağlantıları taşınmaz. Kaynak kurulum/Gemini CLI gereksinimleri mevcut Windows kurulum rehberinde kalır.
