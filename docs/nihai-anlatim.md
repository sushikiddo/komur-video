# Kalıcı Kömür anlatımı

Kanal profili `.studio/channel.json`, tamamlanan bölüm hafızası `.studio/episodes.json`
içinde atomik olarak saklanır. Profil alanları `version:1`, `name` (80), `identity`
(4000), `personality` (2000), `voice_notes` (2000), `favourite_notes` (2000),
`listened` (boolean) ve `favourite` (null veya `{request_key:64hex,id:32hex}`)
şeklindedir. Kısmi kaydetme mevcut alanları korur. `listened` render/ffprobe veya
otomatik değerlendirme sonucu true olmaz; yalnız kullanıcının açık kaydıdır.
Farklı ses referansı seçilirken açık dinleme kaydı gelmediyse false olur.
Favori notları yeni yazara rehber olur; eski take kimliği yeni metne uygulanmaz.
Gemini model seçimi ve Alp tam metin TTS/önbellek sözleşmesi değişmez.

`channel.profile(root)`, `save_profile(root,data)`, `context(root)`, `episodes(root)`
ve `remember_episode(root,cfg,manifest,*,output_root=None)` arayüzleri vardır.
Sonuncusu yalnız `ok:true`, mevcut MP4, güvenilir çıktı kökü ve doğru SHA-256 ile
başarılı render kaydeder. Manifest `video`, `sha256`, `id`, `created` alabilir.
Harici D: çıktı klasörü uygulamanın yapılandırdığı `output_root` ile verilir;
manifestin kendisi güvenilir kök belirleyemez. Aynı slug/hash tekrar çoğalmaz.
Son 100 kayıt tutulur; son 8 bölümün gerçek nesneleri ve anlatılan olayları
istemlere girer. Bu kayıtlar yayın, izlenme veya gerçekten yapılmış deney kanıtı değildir.

`app.core.writer_prompt`, `auditor_prompt`, `repair_prompt` isteğe bağlı `root`
alır. Üretim uygulaması kendi kökünü geçer; testler/diğer çağırıcılar eski
imzaları kullanabilir. Rehber kullanıcı notlarını ve gerçek bölüm hafızasını taşır.

## Nesne ve devamlılık

`stage.prop` yeni seçenekleri: `battery`, `magnet`, `gear`, `scale`, `globe`.
Pil devresi ışık verir, mıknatıs demiri çeker, iki dişli ters yönde döner,
terazi kefesi ağırlıkla değişir, Dünya modeli yörüngeyi gösterir. Yeni
`support.model` seçenekleri `circuit`, `orbit`, `balance`, `network` gerçek
mekanizmayı ayrı, kelimeyle zamanlanan hareketlerle açıklar.

Ardışık aynı nesne için `stage.object_id` kullanılır (1–48 küçük ASCII harf,
rakam/tire; harfle başlar). `direction.prepare(cfg)` özel çalışma durumunu
her seferinde yeniden türetir. Sonraki sahnenin başında önceki görünür nesne
durumu açıkça kurulmuştur; ortadan seek edildiğinde oynatma geçmişi gerekmez.
`stage.reset:true` yeni denemedir. `stage.camera_reason` kadraj değişiminin
nedenini açıklar; `direction.continuity_warnings(cfg)` tutarsız set/tür ve
gerekçesiz kadraj değişimini editoryal uyarı olarak verir. Nesne kimliği olmayan
eski sahnelere devamlılık eklenmez.

## Yerel medya ve ses

`media_store.import_media(root,name,data,metadata=None)` eski `assets/support/...`
dizesini döndürür. PNG/JPG/WebP ve H.264 MP4/MOV, VP8/VP9/AV1 WebM korunur.
MP3/WAV/M4A için ffprobe içerik/kapsayıcı/kodek ve sonlu, pozitif, en fazla
bir saat süreyi doğrular; tüm dosyalarda üst sınır 50 MB'dir. `metadata` yalnız
`source`, `credit`, `license` metinlerini (500 karakter) kabul eder. Eksikler
`unknown` olarak gösterilir; lisans izni uydurulmaz. Her dosyanın
`<dosya>.<uzantı>.json` yan kaydı taşınabilir yedeğe dahil edilmelidir.
`media_store.library(root)` `{path,name,kind,bytes,source,credit,license}` listesi
döndürür. Eski kaynaksız dosya da açıkça unknown gösterilir.

Yeni ses yalnız `sound_design:{enabled:true}` ile açılır. İsteğe bağlı
`ambience:{src:"assets/support/oda.wav",volume_db:-32}` gerçek yerel kaydı
döngüler. Kazanç -60…-18 dB aralığındadır. Sahne `sound:{quiet:true}` ile
temas/sonuç sözcükleri arasında müzik ve ambiyansı 9 dB geri çeker. Görünür
temasta `accent:"contact"`, anlamlı sonuçta `accent:"reveal"` seçilebilir.
`at_word` açık bir kelime numarasıdır. Kaynak efekt yoksa uydurulmaz; eski
otomatik kesim sesleri yeni tasarımda kullanılmaz.

`sfx.validate(cfg,root)` ücretli ses öncesi doğrulamaya eklenir.
`sfx.soundtrack(cfg,root)` mixer için `events:[(Path,saniye,dB)]`, `ambience`,
`ambience_db`, `quiet:[(başlangıç,bitiş,dB)]` verir. `music.mix_graph` yeni
anahtarları `ambience`, `ambience_db`, `quiet`; `music.mix_command` anahtarı
`ambience` alır. Girdi sırası anlatıcı, varsa müzik, efektler, varsa ambiyanstır.
Anlatıcıya quiet uygulanmaz; ses ve görsel aynı kelime saatini kullanır.
