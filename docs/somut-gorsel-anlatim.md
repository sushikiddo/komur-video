# Somut görsel anlatım

Yeni senaryolar olayın kendisini somut animasyon, gerçek kayıt veya gerçekçi canlandırmayla gösterir. Nokta/ok şeması yalnız konu gerçekten bir ilişki ya da grafik gerektiriyorsa seçilir. Üretim etiketleri konuşmaya ve görüntüye eklenmez. Kaynak ve canlandırma bilgileri medya metadata alanlarında ve platform paylaşım açıklamalarında korunur.

`support.kind=image|video` için `presentation: scene` geniş görüntü yerleşimini açar. Eski taslaklar varsayılan `card` yerleşimini korur. Kömür geniş görüntünün altında hareket eder; resimdeki önemli nesneleri örtmez. Gerçekçi fotoğraflarda hafif ve zamana bağlı kamera yaklaşması kullanılır. Editörde iki yerleşim de seçilebilir.

Gemini yazarı, denetçisi ve onarımı aynı görsel politikayı kullanır. Mevcut yerel medya listesi yazım bağlamına eklenir; var olmayan dosya yolları üretilemez. Ses ve Gemini model seçimi değişmez.

Yeni senaryolarda konuya özel görsel hazırlama artık otomatik akışa bağlıdır: [otomatik görsel üretimi](otomatik-gorsel-uretim.md). Gerçekçi görüntü aracı kullanılamazsa senaryodaki katmanlı canlandırma çalışır.

## Video 19

`examples/19-gercek-gorselli-hikaye.json` taşınabilir örnektir. Konuşma korunmuştur. Patlama planları [USGS / Don Swanson, 18 Mayıs 1980](https://www.usgs.gov/media/videos/mount-st-helens-eruption-may-18-1980) kamu malı kaydından alınmıştır. Bunlar Robert Landsburg'un kendi çekimleri değildir. Fotoğrafçı, çanta ve film yakın planları bu proje için üretilmiş gerçekçi canlandırmalardır; Landsburg'un gerçek arşiv fotoğrafları kullanılmaz. Ayrım paylaşım açıklamasında açıkça belirtilir.

Kompozisyon ve amaçlı hareket için [filmmaker becerisi](https://github.com/dylantarre/animation-principles/tree/main/skills/03-by-role-persona/filmmaker) incelenip yerel Codex becerilerine kurulmuştur. Uygulama çalışırken bu beceriye veya yeni bir pakete bağımlı değildir.

Doğrulama: etiket filtreleme, geniş medya yerleşimi, maskot konumu, metadata atıfları ve Gemini yönergeleri regresyon testleriyle; gerçek zamanlamalı kompozisyon HyperFrames kontrolü ve kare önizlemeleriyle doğrulanır. Gerçek çıktı ayrıca standart üretim kalite kontrolünden geçer.
