# Anlatım, oyunculuk ve görsel odak

29 Kasım 2026. Kullanıcı dokuz anlatım önerisinin tamamını, Kömür'ün duruş ve hareketlerinin geliştirilmesini, güçlü görsel desteği ve iş sonunda kalıcı hafıza kaydını istedi. Tekrar onay beklemeden uygulama ve alt ajan kullanımı açıkça yetkilendirildi.

## Uygulama kararı

Mevcut Gemini yazar → doğrulama/onarım → denetçi → görsel hazırlama → üretim hattı genişletilir. Yeni bir model servisi veya ayrı editör aşaması eklenmez. Kalıcı rehber ve mevcut denetçi, olay örgüsü ile doğal Türkçe düzeltmesini üstlenir. Yeni jest motoru yerine mevcut kelime zamanlı blocking/stage ve SVG rig geliştirilir. Görseller için mevcut support/visual_plan/scene_art katmanları kullanılır.

## Anlatımın dokuz ilkesi

1. İnsanın veya açıklanan nesnenin amacı, engeli, kararı ve sonucu.
2. Dürüst merak; açılışta verilen vaadin karşılanması.
3. Ardışık bilgi yerine neden ve sonuç.
4. Meraklı, ayrıntıyı fark eden ve hassas konularda ölçülü Kömür.
5. İzleyicinin doğal sorusuna veya itirazına cevap.
6. Anlam taşıyan kelimelerde vurgu, nefes ve tempo yönlendirmesi.
7. Metni tek parça konuşma olarak okuyan doğal Türkçe editörlüğü.
8. Doğrulanmış somut ayrıntı; uydurma düşünce, konuşma ve kayıt yok.
9. Açılışın sorusunu veya duygusunu tamamlayan son; zorunlu CTA yok.

## Korunacak davranışlar

- Yazar `gemini-4-hydrogen-medium`, denetçi `gemini-4-neon-medium` kalır.
- Alp tam metin TTS, önbellek ve kullanıcının dinlemediği ses alternatifleri korunur. Sessiz kabul örnekleri TTS çağırmaz.
- Eski taslaklar geçerlidir; mevcut açık proje ve videolar yeniden yazılmaz.
- Kullanıcının seçtiği yerel medya ve kaynak/atıf bilgileri korunur. Canlandırma arşiv görüntüsü diye sunulmaz.
- Üretim etiketleri videoda ve konuşmada görünmez; kaynak açıklamada tutulur.
- GSAP sonlu ve seek-safe kalır; hareket rastgele veya sürekli dikkat dağıtıcı döngü değildir.
- D diskinin video klasöründe yalnız videolar/kapaklar; kaynak metin ve raporlar kaynak klasöründe tutulur.

## Kanıt ve teslim

İlgili doğrulama, prompt akışı, animasyon güvenliği ve eski taslak testleri çalıştırılır. Birkaç sessiz örnek gerçek kompozisyon denetiminden ve kare incelemesinden geçer; MP4'lerde ses akışı olmadığı doğrulanır. Doğallık, izlenme başarısı veya sesin insan tarafından dinlenmesi hakkında ölçülmemiş sonuç iddia edilmez. Son değişiklikler GitHub ve çalışan yerel kuruluma aktarılır; gerçek sonuçlar bu dosyaya ve proje hafızasına eklenir.

## Tamamlanan davranış ve doğrulama

- Dokuz ilke kalıcı rehbere, iyi/kötü örneklere ve mevcut yazar/denetçi/onarım adımlarına işlendi. Çelişen zorunlu CTA, hazır geçiş cümlesi ve teknik etiket talimatları temizlendi. Danışma uyarıları metni kendiliğinden değiştirmez.
- Baş ve gövde ayrı eklemlerle hareket eder; ayaklar sahnede sabit kalır. Bakış jestten önce gelir, ardından hareket ve durulma olur. Ciddi tonda abartı küçülür. Normal geniş görsel sahneleri kendi kendine sağ/sol değiştirmez; açık seçim ve amaçlı yaklaşma/geçiş korunur. Kostüm parçaları ilgili baş/gövde eklemine bağlıdır.
- Yakınlaşma yalnız yazılmış `focus` planıyla, anlatımdaki ayrıntı kelimesinde gerçekleşir. Nesne katmanlarının `at_word` bağı hareketi konuşmaya bağlar. Sürekli ve anlamsız fotoğraf yakınlaşması kaldırıldı. Odak koordinatları yazılmıştır; otomatik nesne tespiti değildir.
- Düzenleyici odak ve kelime bağlarını saklar. Yalnız görsel düzenlemenin ses isteğini değiştirmediği API kaydetme/geri okuma testiyle doğrulandı. Plan değişikliği denetçi fark listesinde görünür.
- Nihai test paketi: **944 geçti, 3 atlandı**. Tek uyarı kasıtlı yinelenen ZIP girdisi testinden gelir. JavaScript sözdizimi ve diff denetimi geçti; gizli anahtar taraması bulgu üretmedi.
- Dört HyperFrames tam kontrolü hatasız; ilgili kareler ve gerçek MP4'lerden çözülmüş kareler incelendi. Yeni baş/gövde/pati hareketlerinde sahne sınırındaki çakışmalar düzeltildi. Mevcut ağız zarfının milisaniyelik örtüşme ve tek dosyalı kompozisyon yoğunluğu uyarıları gözden geçirildi.
- Kullanıcının rehber ve tek senaryo aktarımı için açık onayından sonra gerçek Gemini yazar/denetçi denemesi yapıldı. Altı sahne, 87 kelime; yerel şemada sıfır hata/uyarı. İlk denetim 17 alanı düzeltti. Anlamsal incelemede kalan "film kurtuldu → hasarsızdı" çıkarımı aynı senaryoda hedefli ek denetimle düzeltildi; bu çıkarım ve tüm hook alternatiflerinin kontrolü kalıcı rehbere eklendi. Üretim hattına ayrı otomatik model çağrısı eklenmedi.

| Sessiz örnek | Süre | Gösterdiği davranış |
| --- | --- | --- |
| `01-anlatim-ayrinti` | 10.2 sn | Gerçekçi görüntüde polen ayrıntısı, soru/cevap, sabit yerde jest |
| `02-anlatim-eylem` | 10.93 sn | Anlatımdaki kelimeye bağlı kül hareketi, ciddi beden dili |
| `03-komur-oyunculuk` | 13.63 sn | Lamba düğmesine pati teması, aynı nesnede eylem/sonuç |
| `04-gemini-hikaye` | 37.97 sn | Gerçek Gemini hikâyesi, gerçek USGS kaydı ve kaynaklı canlandırma |

MP4 ve kapaklar `D:\Kömür Video\Anlatım ve Oyunculuk Testleri`, senaryo ve raporlar `D:\Kömür Kaynak Video Bilgileri\Anlatım ve Oyunculuk Testleri` altındadır. Hepsi 1080×1920, sıfır ses akışı; TTS çağrılmadı. Canlı Video19 taslağı ve Alp okuması bu örnekler için değiştirilmedi.

Sesin doğallığı dinlenmiş sayılmaz; bu teslim sessiz görsel/anlatım provasıdır. Yönerge ve denetçi modelin her gelecekteki faktüel iddiasını garanti etmez. USGS kaydı Don Swanson'a, üretilen fotoğrafçı/film görüntüleri canlandırmaya aittir; Landsburg'un kurtulan fotoğrafları kullanılmıyor.
