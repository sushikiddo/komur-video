# YouTube ölçümleri

Bu uygulama Google'a doğrudan stdlib HTTPS istekleri yapar. ChatGPT bağlayıcısı,
vidIQ veya ücretli SDK gerekmez. Kimlik bilgisi ve gerçek oturum olmadan
`not_configured` / `disconnected` gösterilir; canlı veri alınmış sayılmaz.

## Hesabı bağlama

1. Google Cloud projesinde **YouTube Analytics API** ve **YouTube Data API v3**
   etkinleştirin; OAuth izin ekranını ve gerekiyorsa test kullanıcılarını ayarlayın.
2. **Desktop app** OAuth istemcisi oluşturup indirilen istemci JSON'unu panelde
   kaydedin. Web uygulaması istemcisi kullanılmaz.
3. Panelde kullanıcı eylemiyle bağlanmayı başlatın. Sistem tarayıcısı açılır;
   Google oturumunu ve salt okunur izinleri kullanıcı tamamlar.
4. Google dönüşü, çalışan yerel panelde
   `http://127.0.0.1:8765/oauth/youtube/callback` adresine gelir. Panel başka
   portta çalışıyorsa aynı yol ve 127.0.0.1 üzerinde o port kullanılır.
5. Tarih aralığı ve video eşlemelerini girip eşitlemeyi ayrıca başlatın.

İzinler yalnız `yt-analytics.readonly` ve `youtube.readonly` kapsamlarıdır.
Resmi Reports Query belgesi `youtube.readonly` kapsamını ayrıca gerektirir.
Yayınlama, video düzenleme, hesap yönetimi ve parasal Analytics izni istenmez.
Google'ın uygulama doğrulama/test modu ve izin ekranı kuralları geçerlidir.

PKCE S256, rastgele state, 10 dakikalık oturum süresi, tek kullanımlık callback
ve tam dönüş adresi eşleşmesi uygulanır. Hatalı state kod değişimine gitmez.
Doğru state tüketildikten sonraki hata için kullanıcı yeniden bağlanmalıdır.
Callback URL'sini veya sorgu parametrelerini erişim günlüklerine yazmayın.
Status okumak tarayıcı açmaz, Google isteği yapmaz, belirteç yenilemez.
`connected`, son yerel token durumudur; Google'ın izni sonradan geri almadığını
kanıtlamaz. Gerçek eşitleme reddedilirse hata gösterilir ve yeniden giriş gerekir.

## CSV veya API içe alma

YouTube Studio gelişmiş Analytics ekranındaki **video başına tabloyu** CSV olarak
dışa aktarın. Başlangıç/bitiş tarihlerini panelde dışa aktarılan dönemle aynı girin;
CSV'de tarih yoksa uygulama dönemi kendiliğinden öğrenemez. Tarihler dahil
`YYYY-MM-DD` biçimindedir; Google raporları YouTube'un rapor saat dilimini kullanır.

Eşleme örneği (anahtar YouTube video kimliği, değer yerel bölüm slug'ı):

```json
{"abcdefghijk": "01-konu"}
```

Video kimliği 11 harf/rakam/alt çizgi/tire; slug 1–120 güvenli karakter olmalıdır.
URL veya dosya yolu girilmez. Eşlenmemiş video tüm içe almayı durdurur. Fazladan
eşlemeler bulunabilir; API'nin döndürmediği videolar için sıfır satır oluşturulmaz.

Desteklenen CSV başlıkları:

| Ölçüm | İngilizce | Türkçe |
| --- | --- | --- |
| Video kimliği | Content / Video ID / Video | İçerik / Video kimliği |
| İzlenme | Views | Görüntüleme / Görüntülemeler / Görüntüleme sayısı |
| Ortalama saniye | Average view duration | Ortalama görüntüleme süresi |
| Toplam saat | Watch time (hours) | İzlenme süresi (saat) |
| Toplam dakika | Watch time (minutes) | İzlenme süresi (dakika) |

Virgül ve noktalı virgül ayracı, UTF-8 BOM ve `mm:ss` / `hh:mm:ss` süreleri
desteklenir. Sayısal ortalama süre saniyedir. Türkçe görüntüleme başlığı yerel
`1.234,5`, İngilizce başlık `1,234.5` sayı biçimini seçer. Sayılar için bilimsel
gösterim ve belirsiz binlik gruplaması reddedilir. Views zorunlu tam sayıdır.
Boş isteğe bağlı ölçüm bilinmiyor olarak kalır. Studio'nun açıkça `Total` /
`Totals` / `Toplam` etiketli toplam satırı atlanır; başlık/süre/gelir gibi diğer
kolonlar kullanılmaz. CSV sınırı 2 MB ve 10.000 veri satırıdır.

API sorgusu `channel==MINE`, `dimensions=video` ve açık video filtresiyle yalnız
`views`, `averageViewDuration` (saniye), `estimatedMinutesWatched` (dakika)
alanlarını alır. En fazla 500 eşleme, 200 satırlık en fazla üç sayfa, istek başına
20 saniye ağ zaman aşımı ve 2 MB yanıt sınırı vardır; otomatik yeniden deneme yoktur.
Erişim tokenı süresi dolarsa geçerli refresh tokenı ile bir kez yenilenir.
Refresh tokenının bildirilen son kullanma tarihi geçmişse ağ isteği yapılmaz.

## Saklama ve dönem anlamı

Tüm satırlar doğrulanmadan ölçüm dosyasına dokunulmaz. Tek işlem kilidi ve atomik
dosya değişimi, CSV/API ve mevcut elle girişleri aynı `.engagement/metrics.json`
deposunda korur. Aynı video ve **tam olarak aynı başlangıç/bitiş** dönemi yeniden
içe alınırsa kimlik korunur ve satır güncellenir. CSV ve API aynı dönemin alternatif
kaynaklarıdır: en son içe alınan satır öncekinin isteğe bağlı alanlarını da değiştirir.
Aynı video için farklı ama çakışan dönem reddedilir. Ayrık dönemler ayrı tutulur;
eğitim özetinin test kimliğinde dönem, alternatifinde YouTube video kimliği bulunur.
Elle girilen eski ölçümlerde dönem bilgisi yoktur; bunların çakıştığı otomatik
saptanamaz, kullanıcı aynı ölçümü ayrıca elle eklememelidir.

API verisi gecikmelidir: seçilen bitiş gününe kadar bütün alanların hazır olduğunu
garanti etmez. Kayıt seçilen sorgu döneminin **o andaki snapshot'ıdır**; dönemi
daha sonra aynı tarihlerle eşitlemek günceller. Hiç satır gelmezse önceki ölçüm
korunur, yeni sıfır satırı eklenmez. Eksik tamamlanma, ilk üç saniye, kaydetme veya
paylaşım ölçümleri uydurulmaz. Toplam izlenme süresinden ortalama izlenme süresi
türetilmez. YouTube Shorts ve farklı raporlarda views/ortalama süre tanımları
değişebilir; bu değerler doğrudan tekrar izleme veya nedensel başarı kanıtı değildir.

İstemci bilgisi, pending OAuth ve tokenlar yalnız `.studio/connections/credentials-youtube.json`
dosyasına yazılır; bu dizin git ve taşınabilir yedek dışında tutulmalıdır.
Dosyalar atomik yazılır, POSIX izinleri desteklendiğinde 0600 uygulanır; Windows'ta
profil dizininin OS erişim izinleri geçerlidir. Şifreli kasa iddiası yoktur.
Status ve ağ hata mesajları token, client secret veya sağlayıcı hata gövdesini
göstermez. Proje dışına çıkan symlink/junction depo yolları reddedilir.

## Modül sözleşmesi

`status(root)`, `configure(root, client)`, `begin_auth(root, redirect_uri)`,
`complete_auth(root, query, redirect_uri)`, `sync(root, start, end, mapping)` ve
`import_csv(root, text, mapping, start, end)` dış arayüzlerdir. Callback query string
veya `parse_qs` sözlüğü kabul eder. Configure resmi `{installed:{...}}` veya düz
`{client_id,client_secret?}` nesnesi kabul eder. Hatalı kullanıcı/veri/Google akışları
Türkçe `ValueError` döndürür; ölçüm dosyası disk hataları `OSError` olabilir.

İçe alma sonucu `{ok, imported, updated, record_count, period:{start,end}, source,
message}` biçimindedir. `record_count` bu istekte alınan satır sayısıdır.
Status `{configured,connected,state,scope,message,last_sync?}` döndürür.
`begin_auth` sonucu yalnız bu kullanıcı eylemine `{auth_url,browser_opened,
expires_in:600,ok}` ekler; tarayıcı açılamazsa aynı URL elle açılabilir.

## Resmi kaynaklar

- [Google Desktop OAuth, loopback ve PKCE](https://developers.google.com/identity/protocols/oauth2/native-app)
- [YouTube Reports Query: kapsamlar, endpoint ve gecikmiş bitiş günü](https://developers.google.com/youtube/analytics/reference/reports/query)
- [YouTube Analytics gerçek ölçüm tanımları](https://developers.google.com/youtube/analytics/metrics)
- [Video boyutlu örnek sorgular](https://developers.google.com/youtube/analytics/sample-requests)

Uygulama testleri ağ/token alışverişini sınırda taklit eder. Gerçek Google
kimlik bilgisi ve kullanıcı oturumu sağlanmadığı sürece canlı eşitleme doğrulanmış
olarak rapor edilmez.
