# Kömür nihai sürüm · kabul edilen kapsam

Kullanıcı önceki altı ve sonraki sekiz önerinin tümünün uygulanmasını istedi.
Kaynak liste: outputs/komur-nihai-surum-onerileri.md (çalışma kopyasının üstündeki outputs).
Başlangıç commit: 40fea6f. Gerçek proje ayrı checkout'ta; üzerinde çalışan panel korunur.

## Yaklaşım

Python stdlib ve vanilla panel korunur. Mevcut ses önbelleği, atomik taslak,
gerçek ücretsiz prova, medya aktarımı ve ölçüm deposu genişletilir. Yeni framework,
ücretli sağlayıcı ve sosyal hesaplara otomatik yayın eklenmez. Var olan modüller
sorumlu kalır; kalıcı üretim işi, çıktı/yedek ve kanal bağlantısının ayrı sahipleri olur.

## Davranış

1. Kalıcı, düzenlenebilir Kömür karakter/ses rehberi; dinlendi işareti yalnız kullanıcıdan.
2. Konuya uygun ek sahne nesneleri ve açıklayıcı modeller; sözle aynı anda değişen görsel.
3. Kaynak/lisans bilgili yerel gerçek medya kütüphanesi; eksik gerçek kayıt uydurulmaz.
4. Başarılı bölümlerden nesne/olay hafızası; sonraki yazar istemine gerçek geçmiş bağlamı.
5. YouTube Analytics salt okunur OAuth bağlantısı ve CSV içe alma; dönem/video eşleme,
   tekrar içe almada çoğaltmama, eksik ölçümü sıfır/başarı sanmama. Kimlik bilgisi yoksa
   bağlantı hazır fakat bağlantısız gösterilir. Oturum açmayı kullanıcı tamamlar.
6. Mevcut Alp A/B dinleme ve tercih/not kaydı; gelecekteki metne yanlış take kimliği takılmaz.
7. Bütün planların ücretsiz küçük hareketli/resimli storyboard'u, metin/eylem birlikte.
8. Ardışık aynı nesne/set için sürdürülen durum; kadrajların anlamlı nedenleri ve devamlılık uyarıları.
9. Yerel kaynaklı ambiyans, hikâye anlarında müzik seviyesi değişimi; konuşma önceliği,
   anlamlı efektler, deterministik kelime saati. Yeni ses tasarımı eski videoyu değiştirmez.
10. Render edilen MP4'ün medya/süre/ses/boş kare kontrolleri; denetlenebilir rapor,
    teknik hata ve editoryal uyarı ayrımı. Doğallık/virallik puanı yok.
11. Kalıcı iş adımları ve iptal; yeniden başlatma sonrası başarılı çıktı tekrar kullanılabilir.
    Aynı taslak/ses/medya/kod sözleşmesi uyuşmadan devam edilmez. Yarım ücretli isteğin
    başarılı olup olmadığı bilinmiyorsa sessizce yeniden harcama yapılmaz.
12. Ses isteği karakter sayısı, önbellek durumu, kullanıcı eylemiyle sağlayıcı kota sorgusu;
    gerçek kota yoksa bilinmiyor. Fiyat uydurulmaz, anahtar/status'a konmaz.
13. Platform güvenli alan profilleri; altyazılı/temiz video, SRT/VTT, kapak/metin/manifeste
    bağlı indirme paketi. Ses yeniden üretilmez. Onaylanan çıktı hash'i açıkça izlenir.
14. Başlangıç denetimi, ilgili medya/kayıt/ayarları içeren taşınabilir yedek ve güvenli geri
    yükleme. API anahtarı, OAuth tokenı, .git ve çalışma geçicileri yedeğe girmez.

## Ortak sözleşme

`GET /api/status` mevcut anahtarları korur ve `studio` ekler. `POST /api/studio/<action>`
JSON alır, `{ok, message?, ...}` döner; mutasyonlar mevcut iş kilidini kullanır. Host,
origin, MIME ve dosya yolu sınırları korunur. UI hata/yeniden deneme durumlarını gösterir.

`studio`: `profile, episodes, job, preflight, cost, youtube, media, outputs`.
İşlemler: `profile`, `youtube-config`, `youtube-auth`, `youtube-sync`, `analytics-import`,
`preflight`, `quota`, `resume`, `cancel`, `backup`, `restore-backup`, `approve-output`.
Kimlik bilgisi yalnız özel depoya; status yalnız bağlantı özeti taşır.

Storyboard `POST /api/visual-preview` sonucunda `frames` alır: `{id,index,start,mid,
duration,text,action,url}`. URL mevcut aynı kaynaklı provalara bağlanır; gerçek TTS yok.

## Kabul kanıtı

Yeni davranışın anlamlı testleri, mevcut regresyonlar, gerçek masaüstü/telefon akışı,
iş kesme/devam ve yedekten geri dönüş. Üç farklı konuda gerçek örnek ve final MP4
denetimi. Sesin dinlenerek kabulü kullanıcıya ait gerçek bir kayıt olarak tutulur;
bağlanmamış YouTube hesabı veya dinlenmemiş ses tamamlandı diye işaretlenmez.
GitHub main'e push, gerçek panel güncellemesi, D: örnekleri ve outputs teslimi yetkilidir.
