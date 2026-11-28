# Taşınabilir proje yedeği

Panelde yedek oluşturmak mevcut taslağı, `app/draft/versions` sürümlerini,
yerel görsel/video/müzik/efekt dosyalarını ve kaynak/lisans yan dosyalarını
tek ZIP'e toplar. `scenes.json`, kanal rehberi, bölüm hafızası ve gerçek ölçüm
deposu da taşınır. Kaydedilmiş taslakların **tam ses isteğine** uyan bütün Alp
okumaları, ham MP3 ve kelime saatleriyle birlikte korunur. İlgisiz ses önbelleği
ve tamamlanmamış okumalar yedeğe alınmaz.

Kaynak Python/HTML/CSS/JS dosyaları, belgeler ve yerel font/vendor dosyaları
`source/` altında ayrıca bulunur. `worlds/` Python dünya paketi, `windows/`
altındaki PowerShell/BAT kurulum ve başlatma dosyaları, kökteki `Video Yap.bat`,
`tools/` içindeki Python/MJS yardımcıları ve
`app/prompts/` altındaki `writer.txt`, `auditor.txt`, `repair.txt` çalışma
istemleri de taşınır. `app/config.json` yalnız `writer_model`, `auditor_model`
ve `timeout` alanlarıyla dışa aktarılır; diğer alanlar yedeğe girmez. Model
değerleri geçerli Gemini kimlikleri, zaman aşımı 1–3600 arasında tam saniye
olmalıdır. Bozuk çalışma ayarları başarı sayılmaz; yedek oluşturma durur.
Uygulama içinden geri yükleme bu kaynak kodunu veya kaynak ayarlarını
çalıştırmaz veya çalışan uygulamanın üstüne yazmaz. Ayrı bir bilgisayarda kaynak
kurulumu insan tarafından incelenip yapılır; ardından bu uygulamanın yedek içe
alma akışı kullanılır. Bağımlılık kurulumu veya harici hesap bağlantısı otomatik
yapılmaz.

`.env` ile başlayan bütün dosyalar, özel anahtar dosyaları, `.git`, OAuth/client
deposu `.studio/connections`, canlı işler/kilitler, derleme/geçici klasörleri ve
node_modules dışarıda kalır. API anahtarları ve bağlantı bilgileri yeni bilgisayarda
ayrı kurulur. Geri yükleme mevcut kimlik bilgilerini ve ZIP'te olmayan proje
dosyalarını silmez. Desteklenen veri dosyaları kod içindeki açık izin listesiyle
sınırlıdır; manifest bu listeyi genişletemez. Çalıştırılabilir SVG/HTML/JS
dosyaları medya olarak geri yüklenmez.

Çıktı manifestinde kayıtlı ve SHA256 değeri hâlâ eşleşen dosyalar yalnız
uygulamanın yapılandırılmış çıktı klasöründen alınır (`KOMUR_OUT`, gerçek
kurulumda `D:\Kömür Video`). Proje içindeki rastgele `out/` klasörü bunun yerine
geçmez. Eski/eksik/değişmiş dosyaya ait çıktı kaydı taşınmaz. Geri yüklemede
dosyalar yeni yapılandırılmış çıktı klasöründe
`restored-<yedek-kimliği>/<çıktı-kimliği>/` altına yazılır. Manifestin eski mutlak
yolları bu yeni yollara çevrilir. Kayıtlı dinleme/izleme onayı ancak ana video ve
bütün bağlı dosyalar hash doğrulamasından geçerse ve teknik hata yoksa korunur.
Hiçbir ses isteği veya render bu işlem sırasında tekrarlanmaz.

İçe alma ZIP'in bütün girdilerini ve manifestteki her dosyanın boyut/SHA256
değerini, **proje dosyalarına dokunmadan önce** doğrular. Yol kaçışı, Windows
sürücü/aygıt adları, alternatif veri akışları, büyük/küçük harf çakışmaları,
tekrarlı girdiler, symlink/junction, şifreli/özel girdiler ve ZIP bombaları
reddedilir. ZIP en fazla 200 MB; tek girdi 200 MB; açılmış toplam 512 MB; toplam
girdi sayısı 5000; sıkıştırma oranı 250 sınırındadır. Bu sınırları geçen büyük
medya için önce bağımsız dosya yedeği alınmalıdır.

Geri yüklemeden önce mevcut durum `.studio/backups/<kimlik>/project.zip`
dosyasına kaydedilir. Sonra bütün yeni dosyalar hazırlanır ve atomik dosya
değiştirmeleri uygulanır. Bir değiştirme başarısız olursa o işlemde değişmiş
dosyalar eski kopyalarına döner; diğer proje dosyalarına dokunulmaz. Disk hatası
geri almayı da engellerse yanıt `recovery_required: true` ve `backup_id` döndürür,
kurtarma kopyaları korunur. İşlem sırasında güç kesilirse önceki durum yedeği
durur; otomatik bir başarı veya çıktı onayı üretilmez. Normal hatalarda mevcut
taslak/medya/ayarlar korunur.

## Sunucu entegrasyonu

Bu fonksiyonları çağıran sunucu mevcut üretim iş kilidini tutmalıdır:

| Fonksiyon | Sonuç |
| --- | --- |
| `create(root, out, draft_path=None)` | `{id, path: Path, filename, files}` |
| `stage(root, data: bytes)` | `{id, files, message}` |
| `restore(root, out, id)` | `{ok, files, message, backup_id? , recovery_required?}` |
| `backup_file(root, id)` | Güvenli `Path` veya `None` |

`draft_path` proje içindeki bir `scenes.json` dosyası veya taslak klasörü
olabilir; arşivde standart `app/draft/scenes.json` yoluna taşınır. `restore`
hem bu bilgisayarda oluşturulan yedeğin hem doğrulanmış içe almanın kimliğini
kabul eder. İçe alınmış ZIP'ler `.studio/imports/<kimlik>/project.zip` altında
saklanır ve geri yükleme anında yeniden doğrulanır. İstemci dosya yolu seçemez;
kimlikler 32 küçük onaltılık karakterdir. Oluşturma/içe alma geçersiz girdide
`ValueError` üretir; geri yükleme normal doğrulama/disk hatasını `ok: false`
ile bildirir. Sunucu indirmeyi `GET /backup/<kimlik>.zip` üzerinden yapar;
yüklemede octet-stream ve 200 MB istek sınırı uygulanır.

## Doğrulama kaydı

`tests/test_project_archive.py` gerçek disk dosyalarıyla taslak/geçmiş/medya/
lisans/ses önbelleği/ölçüm gidiş dönüşünü, dış çıktı klasörü taşımasını,
kimlik bilgilerinin korunmasını, kötü niyetli ZIP sınırlarını ve ikinci dosya
değiştirmesinde zorlanan hatadan toplu geri almayı denetler. İşletim sistemi
symlink oluşturma yetkisi vermiyorsa hedef symlink testi atlanır; ZIP içindeki
symlink reddi ve bağlı üst klasör denetimi ayrıca çalışır.
Gerçek proje kaynaklarından oluşturulan ayrı bir arşivin `source/` içeriği
geçici bir klasöre çıkarılıp Python dosyaları derlenir; `build`, `worlds`,
`app.server` ve `app.pipeline` bu klasörden içe aktarılır. Bu kanıt harici
hesaba bağlanmaz, render veya ses isteği yapmaz; yapılandırma korunurken
anahtar/token dosyalarının kaynak kuruluma girmediğini de denetler.
