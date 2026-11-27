# Kömür üretim stüdyosu — bütüncül sürüm

Kullanıcı sekiz önerinin tümünü ve modern üretim sayfasını hemen uygulamamızı, kullanılabilir tek sürüm teslim etmemizi istedi. Sorularla durmadan mevcut Python/vanilla HTML mimarisi genişletilir. Varsayılan Gemini modelleri ve Alp/ElevenLabs kimliği korunur. Sonuç kod, çalışan yerel panel, incelenmiş örnek video ve GitHub main güncellemesidir.

## Yaklaşım

Mevcut sistemi genişletmek seçildi: yeni frontend framework veya ücretli sağlayıcı gerektirmez, ses önbelleği ve zamanlama korunur. Baştan framework değişimi içerik kalitesini çözmez; yalnız prompt değiştirmek sahne etkileşimini gerçekleştirmez. Yerel, deterministik sahne yönetimi ve gerçek uygulama arayüzü birlikte geliştirilir.

## Bütünleşik davranış

- Sıcak, meraklı, küçük olay mizahı olan Kömür; kısa somut hook, tek örnek, neden-sonuç ve karşılanan vaat. Genel sunum modelleri yerine konuya uygun nesneler ve sahneler. Hayali kişisel deneyim, ölçülmemiş sonuç veya gerçek görüntüymüş gibi yapay ekran yok.
- Yeni isteğe bağlı sahne `stage`: `{set, prop, action, emotion, shot, at_word?, reveal_word?, caption?}`. set: space/desk/street/workshop/abstract; prop: rocket/wall/lamp/phone/file/box/balloon/none; action: enter/inspect/point/try/react/resolve; emotion: curious/thinking/surprised/pleased/serious; shot: wide/medium/close. Konu sahnesi bu sınırlı kütüphane veya mevcut yerel image/video ile anlatılır. Eski taslaklar çalışır.
- `direction.py` doğrulama, yerel özgün nesne/set çizimleri, kelimeye bağlı görsel ve karakter oyunculuğunu sahiplenir. Nesneye yaklaşma, bakış, kısa bekleme, patiyle deneme ve geri çekilme birbirine bağlıdır. Sürekli hareket kotası yok. Tam gövde/ifadeler korunur; sonraki eski sahnede eklem/gövde pozları sıfırlanır.
- Üç tanınabilir ana dünya önerilir; 29 seçenek kullanılabilir kalır. Son videolarda kullanıldı diye uygun dünya yasaklanmaz. Seri, dünya ve hikâye tarzı ayrı kavramlardır.
- Aynı kaydı yeniden dinlemek ücretsizdir. Kaydedilmiş okumalar karşılaştırılabilir; yeni okuma üretme kredi kullanımı açık belirtilir. Dinlenmemiş kayıt otomatik olarak "en doğal" ilan edilmez. Üretilmiş sesin yeniden kullanımı yeni metin üretmek değildir; Alp'in sınırsız klonu iddia edilmez.
- Modern Türkçe üretim stüdyosu: sabit üst iş durumu, fikir/hikâye/ses/görünüm/yayın çalışma alanları, sahne seçimi ve sıralaması, büyük görsel önizleme, belirgin kaydet/dinle/render eylemleri, okunur hatalar. Mobil, klavye, görünür odak ve reduced-motion desteklenir. Mevcut tüm editör alanları erişilebilir kalır.
- Ücretsiz görsel taslak önizlemesi gerçek kompozisyondan üretilir; ses/TTS yoktur ve kelime sürelerinin tahmini olduğu belirtilir. Seek/play/pause yerel önizleme sürücüsüne aittir, render HTML'ine saat/timer eklenmez.
- Tarayıcıda düzenleme kurtarma, sunucuda atomik taslak kayıtları ve son sürümlere dönüş. Başka sekme yeni kaydettiyse sessizce üstüne yazılmaz. Geçersiz veya eksik dosya, eski ses ve eşzamanlı ücretli işler önceden engellenir.
- Hazırlık kontrolü gerçek kuralları ve ölçümleri gösterir; yapay kalite puanı/viral başarı iddiası yok. Dosya yükleme/kaynak bilgisi, başlık/etiket/kapak seçimi ve çıktı indirme tek akışta tamamlanır.

## Sahiplik ve arayüzler

- `direction.py`: `validate(cfg)->list[str]`, `markup(scene)->str`, `animation(scene)->str`, `mascot_animation(scene,index,first=False)->str`, `CSS`, `SETS/PROPS/ACTIONS/EMOTIONS/SHOTS`.
- `brand.py`: önerilen dünyalar ve kalıcı karakter/kanal rehberi. `editorial.py`: `review(cfg)->dict` (`checks`, `notes`, `word_count`, `estimated_seconds`). Promptlar ve core bağlamı bunu kullanır.
- `draft_store.py`: atomik sürümler/geri yükleme ve revision kimliği. Pipeline bunu mevcut iş kilidi altında kullanır.
- `composition_preview.py`: saf tahmini zamanlandırma ve ayrı çıktı klasörüne gerçek build. Build varsayılan kök/ses dosyaları değişmez.
- `app/static/index.html`, `studio.css`, `studio.js`: yalnız arayüz. API: mevcut yollar + POST `/api/visual-preview` → `{ok,url,duration,timing:'estimated'}`; POST `/api/restore` `{id}`; GET `/voice-take/<id>.mp3` (yalnız güncel ses isteğine ait kayıtlar).
- Status ekleri: `draft_revision`, `history:{revisions:[{id,title,slug,created}]}`, `readiness` (editorial.review), `direction_options`, `brand`. Save isteğinde isteğe bağlı `base_revision`; uyumsuzluk 409 ve yerel düzenlemeler korunur.
- Önizleme iframe mesajları `{type:'komur-preview', action:'seek'|'play'|'pause', time?}`; yalnız aynı origin ve parent kabul edilir.

## Teslim doğrulaması

Mevcut testler + yeni sahne/ifade/geçiş, eski taslak, dosya sınırı, kayıt/geri dönüş, stale revision ve ücret harcamayan görsel önizleme testleri. Gerçek API ile masaüstü/mobil editör akışı, kaybolmayan düzenleme ve çıktı kontrolü. Yeni örnek sahne sahne incelenir; sesin gerçekten dinlenip dinlenmediği doğru raporlanır. Bağımsız bütün değişiklik incelemesi, main push, yerel panel güncellemesi, D:\Kömür Video çıktıları ve güncel ZIP teslimi.
