# Kömür proje hafızası

Son güncelleme: 29 Kasım 2026. Bu dosya doğrulanmış kararları ve devamlılık kurallarını taşır. API anahtarı, `.env` içeriği veya özel kimlik bilgisi içermez.

## Kullanıcının kalıcı tercihleri

- Tek yetkili depo: `sushikiddo/komur-video`, özel depo, `main`. İlerleme burada tutulur; force push kullanılmaz.
- Geliştirme: `C:\Users\PC\Documents\Codex\2026-11-27\git\work\komur-video`. Çalışan kurulum: `C:\Users\PC\Projects\komur-video`. Site: `http://127.0.0.1:8765/`.
- Fikri ve senaryoyu Gemini üretir. Yazar `gemini-4-hydrogen-medium`, denetçi `gemini-4-neon-medium`; kullanıcı istemedikçe model kimlikleri değiştirilmez.
- Anlatım doğal Türkçe, karar/engel/sonuç ve dürüst merak üzerine kurulur. Kömür'ün ölçülü, meraklı bir bakış açısı vardır. Açılışın vaadi kapanışta karşılanır; zorunlu yorum/takip çağrısı yoktur.
- Gerçek kişilere uydurma konuşma, iç düşünce, niyet, zaman veya sağlamlık derecesi atfedilmez. "Film kurtuldu"dan "zarar görmedi" sonucu çıkarılmaz.
- Anlatılan olay güçlü ve ilgili görüntüyle desteklenir. Konuya özel gerçekçi canlandırma veya animasyon gerekir; aynı dekor ikonları, noktalar ve kutular her hikâyenin yedeği olmaz.
- Üretim türü etiketleri ("Açıklayıcı model" gibi) videoda ve konuşmada görünmez. Canlandırma ve gerçek kayıt ayrımı paylaşım açıklamasında/kaynak metadata'da doğru tutulur.
- Kömür sadece sağa sola gitmez. Sabit ayak, anlamlı bakış, baş/gövde/pati hareketi, kısa hazırlık ve durulma kullanılır. Ciddi konularda abartı küçülür. Normal geniş görsel sahneleri otomatik taraf değiştirmez.
- Kullanıcı işlerin bölünmeden tamamlanmasını ister; bu görev için alt ajanlara açık izin verdi. İlgili beceriler kullanılabilir. Her iş sonunda doğrulanmış sonuçlar bu hafızaya eklenir.
- Alp tam metin TTS ve ses önbelleği korunur. Kullanıcı A/B seslerini henüz dinlediğini söylemedi; dinleme veya insan onayı uydurulmaz. Sessiz testte TTS çağrılmaz.
- `D:\Kömür Video` yalnız videolar/kapaklar içindir. Senaryo, ses, rapor ve kaynaklar `D:\Kömür Kaynak Video Bilgileri` altında tutulur.
- Fotoğraflar uygulamasının ses düzeyi işi kullanıcı tarafından iptal edildi; tekrar sürdürülmez.

## Üretim sahipliği ve son davranış

- 29–30 Kasım 2026 üç fazlı yükseltme (Faz 1–3):
  - **Faz 1 (Genel Reels, Fikir/Kaynak, Mimikli Kömür):** Anlatım yalnız Claude Code/AI değil genel yüksek-tutmalı Reels/Shorts formatına genişletildi (`perde-arkasi`, `tek-karar`, `gorunmeyen-ayrinti` serileri; anti-klişe fikir filtresi; yeni kategoriler ve stiller). SSRF korumalı `source_fetch.py` (`POST /api/source/fetch`) Wikipedia ve kamuya açık HTTPS makalelerden doğrulanmış metin paketi çeker. Kömür SVG rig'ine ayrı kulaklar, ifade kaşları, üst/alt göz kapakları, göz bebeği ölçeği, çoklu ağız ifadesi, bıyık seğirmesi ve beyaz uçlu kuyruk (`blocking.expression_animation`) eklendi; tümü sonlu ve seek-safe'dir.
  - **Faz 2 (Saf Gemini Görsel Üretim + Özel Kapak):** `visuals.py` Codex bağımlılığından çıkarılıp tamamen Antigravity CLI (`agy`) üzerinden Gemini `image-generator` alt ajanına taşındı; 3 işçiye kadar paralel üretim, video-çaplı `visual_bible` stil tutarlılığı ve manuel tekrar dene (`POST /api/visuals/retry`) eklendi. `cover.py` altyazısız yüksek-kontrastlı 1080×1920 özel poster kapak üretir (`cover_mode: "poster"`).
  - **Faz 3 (Edge TTS Ücretsiz Prova, Çoklu Taslak Kuyruğu, Ölçüm ve Deploy):** `edge_preview.py` (`POST /api/preview-free`) ElevenLabs kredisi harcamadan Türkçe Edge TTS (`tr-TR-AhmetNeural`) ile taslak ses provası sunar. `draft_queue.py` (`.studio/drafts/`) 30'a kadar çoklu taslak saklayıp yükler. `app/ideas.py` mevcut `.engagement/metrics.json` verisini fikir üretimine bağlar. `tools/deploy_live.ps1` canlı `.env`, `.voice-cache/`, `app/draft/` ve `.studio/` dosyalarını koruyarak güvenli fast-forward deploy yapar.

- 29 Kasım 2026 Tunguska üretim hatası: `defter` dünyasında küçültülmüş başlık satırlarının yazı kutuları örtüşüp `text_occluded` hatası verdi. Hikâye başlıklarında açık satır yüksekliği/ikinci satır aralığı gerekir; denetim bastırılmaz. Başarısız üretim adımı `running` bırakılmaz; hata nedeni korunur ve önbellekli sesle güvenli sürdürme sunulur.

- Stüdyo dört ana adımdır: Fikir → Hikâye → Görünüm ve ses → Hazır video. `app/ideas.py` ve `app/static/workflow.js` Gemini fikir keşfi/favorileri, uygulanmamış sahne önerileri ve kelimeye tıklayarak zamanlamayı yönetir. Fikir ve öneri işi mevcut taslağı veya sesi kendiliğinden değiştirmez. Ayrıntı: `docs/studyo-ve-fikir-atolyesi.md`.
- Fikirler `.studio/ideas.json` altında atomik saklanır ve taşınabilir yedeğe dahildir. Kaynaklar doğrulanmamış araştırma önerisidir; URL/tarih/trend uydurulmaz. Öneri uygulanırken eski tam istek bağlamı ve özgün sahne kontrol edilir; değiştirilmiş taslağa eski öneri uygulanmaz.
- Yeni gerçekçi görsel planı sessiz provada kendi animasyon yedeğiyle gösterilir; prova görüntü/TTS servisi çağırmaz. Manuel medya ve mevcut uygun gerçek görseller korunur.

- Kalıcı anlatım rehberi: `app/prompts/story-guide.md`; iyi/kötü örnekler: `story-examples.json`. `storytelling.training_context()` yazar, denetçi ve onarımın tümüne girer. Bunlar model ağırlıklarını değiştiren fine-tuning değildir.
- `narration.py` danışma uyarıları verir; metni veya önbellekteki sesi kendiliğinden yeniden yazmaz. Doğal konuşma ve anlamlı ses yönlendirmesi mevcut Gemini denetçi geçişindedir.
- `blocking.py` kelime zamanlı oyunculuğu, `direction.py` nesneyle teması, `build.py` iç içe SVG baş/gövde rig'ini yönetir. Şapka/gözlük başa, papyon gövdeye bağlıdır. Hareketler sonlu, deterministik ve seek-safe kalır.
- `visuals.py` planı gerçekçi görsele/önbelleğe veya animasyona çözer. Antigravity CLI (`agy`) üzerinden Gemini `image-generator` alt ajanını izole klasörde ve en fazla 3 paralel işçiyle kullanır; yalnız ilgili oturum kimliğine ait yeni PNG/JPEG/WebP kabul edilir. Hizmet hatasında 6 saat tekrar deneme beklemesi (manuel tekrar dene ile aşılabilir) ve konuya özel animasyon vardır.
- `support.focus` / `visual_plan.focus`: `{x:0..100,y:0..100,scale:1..1.35}`; geniş image/video/animation sahnesinde anlatılan ayrıntıya yaklaşır. `reveal_word` anında yaklaşır, sonra durur. Koordinat senaryoda belirlenir; otomatik nesne tespiti değildir. Kamera değişikliği aynı görüntüyü yeniden ürettirmez.
- `visual_plan.at_word/reveal_word` ve `animation.layers[].at_word` görünür konuşma kelimesine bağlıdır. Plan iki anahtardan birini verirse çifti plan yönetir; eski support kelime değerleriyle karışmaz. Katman hareketi kelimede başlar, eylemden sonra okunabilir biçimde durur.
- Elle seçilen medya, kaynak/atıf ve ses önbelleği korunur. Yeni görsel düzenleyicisi odak ve kelime bağlarını hem plana hem çözülen desteğe yazar. Hook değişiminde kelime bağları yeni metnin sınırlarına getirilir; anlamının insan/model editör tarafından tekrar kontrolü gerekir.

## İlgili belgeler ve kabul örnekleri

- `docs/anlatim-ve-oyunculuk.md`: bu değişikliğin kapsamı ve kanıtları.
- `docs/otomatik-gorsel-uretim.md`: güvenli görsel sözleşmesi ve servis/önbellek davranışı.
- `examples/01-anlatim-ayrinti.json`: gerçekçi arı görüntüsündeki polen ayrıntısı, soru/cevap ve sabit oyunculuk.
- `examples/02-anlatim-eylem.json`: sıcak gaz/kül, konuşma kelimesine bağlı nesne hareketi ve ciddi oyunculuk.
- `examples/komur-oyunculuk-karanlik-masa.json`: aynı lamba ile amaç/hamle/sonuç, pati teması ve nesne sürekliliği.
- `examples/04-gemini-hikaye.json`: gerçek Gemini yazar/denetçi kabul çıktısı; altı sahne, 87 kelime, aynı onaylı senaryoda olgu düzeltmesiyle tamamlandı. Sesli dinleme onayı değildir.
- Bu sürümde 944 test geçti, 3 atlandı. Dört sessiz 1080×1920 örnek ve kapakları D diskinin `Anlatım ve Oyunculuk Testleri` alt klasörlerinde doğrulandı; kaynak raporları video klasörüne konmadı.
- Önceki Video19 görselleri: USGS patlama kaydı Don Swanson'a aittir. Üretilen fotoğrafçı/film/çanta görüntüleri canlandırmadır; Landsburg'un kurtulan gerçek fotoğrafları diye sunulmaz.

## Hafıza bağlantısı

Kullanıcının 29 Kasım 2026 tarihli güncel talimatı tek kasayı `C:/Users/PC/Documents/Beyin` olarak belirler. Skill bu kasadaki `.agents/skills/beyin/SKILL.md`, güvenli CLI `py -3 C:/Users/PC/Documents/Beyin/beyin.py` dosyasıdır. Dış proje kodu ve bağımlılıkları kasaya taşınmaz; yalnız kaynak bağlantılı karar/sonuç notları ve receipt yazılır. Bu repo notu teknik devamlılık içindir, ikinci bir Beyin kasası değildir. Eski claude-mem hizmeti kapalıydı; genel eklenti tercihi değiştirilmedi.

## Kancalar (2026-12-05)

Hook kütüphanesi (avenoxai/hook-kutuphanesi, CC BY 4.0) uyarlandı: 10 mekanizma, kısa video kuralları ve kanca kapısı `app/prompts/story-guide.md` içinde; `hooks[].mechanism` doğrulaması `storytelling.py`, danışma kontrolleri `editorial.py`, kart arayüzü `app/static/studio.js`. Ölçüm olmadan hiçbir mekanizma "kazanan" sayılmaz.

## Claude Code skill ve konsol uyarıları (2026-12-05)

Üretim siteden yapılır; Claude Code skill'i 2026-12-05'te silindi. `build.py --render` kalite uyarılarını artık `UYARI:` satırı olarak yazar (rapor dosyası başarıdan sonra silindiği için). 1043 test geçti, 7 atlandı.

## Kanca performansı (2026-12-05)

Render edilen bölüm, kullanılan açılışın `mechanism` değerini `.studio/episodes.json` içine yazar (son 100 bölüm). Ölçüm ekranındaki "Hangi kanca tutuyor?" tablosu bunu slug ile ölçümlere bağlar: platform başına, video başına en çok izlenmeli tek kayıt (`engagement.by_mechanism`). 1045 test geçti, 7 atlandı.

## Fikir bul düzeltmesi ve sade arayüz (2026-12-05)

- "Fikir bul" ve Gemini senaryo yazımı, `~/.claude/skills/gemini-delegate` kaldırılınca durmuştu (runner bulunamıyordu). Runner artık projede: `tools/gemini-run.ps1` / `tools/gemini-run.py` (`KOMUR_GEMINI_RUNNER` ezer).
- Arayüz sadeleştirildi, özellik silinmedi: kanal/yedek/karakter/bölüm hafızası/taslak sürümleri/kuyruk, YouTube Analytics ve ölçüm/kanca tablosu üst çubuktaki "Ayarlar ve araçlar" çekmecesinde (`#toolsDrawer`). Fikir kartında yalnız "Bu fikri kullan" + kaydet görünür, gerisi "Daha fazla" altında. Sahne kartında ikincil ayarlar "Gelişmiş sahne ayarları"nda (açık kalması sahne id'sine göre hatırlanır). Ses ve Hazır video ekranlarında ikincil alanlar "Gelişmiş" bölümlerinde.
- "Fikir bul" artık yalnız son 10 git videosuna bakmaz: tüm "Video NN:" commit'leri, `.studio/episodes.json` (siteden üretilenler), açık taslak, kaydedilenler ve daha önce gösterilen fikirler (`ideas.json` içinde isteğe bağlı `seen`, en çok 300) hem Gemini'ye verilir hem süzülür. Türkçe ekler yüzünden benzerlik 4 harflik köklerle ölçülür (3 ortak kök ya da Jaccard ≥ 0.5 = aynı konu). 1049 test geçti, 5 atlandı.
