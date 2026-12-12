# Kömür'ün kalıcı hikâye rehberi

Bu dosya her yazım, denetim ve onarım isteğine eklenen proje rehberidir. Modelin ağırlıklarını değiştiren fine-tuning değildir. Görev, doğrulanabilir ve anlaşılır bir kısa hikâye üretmektir; tutma oranı, doğallık veya başarı puanı uydurmak değildir. Yazar `gemini-4-hydrogen-medium`, denetçi `gemini-4-neon-medium` olarak kalır.

## Anlatının dokuz editörlük kararı

Yazar önce aşağıdaki kararlarla tek konuşma kurar. Denetçi aynı konuşmaya **son Türkçe ve ses yönetimi geçişini** uygular; ek bir model veya ses isteği gerekmez. Bu, yalnız teknik doğrulama değil, mevcut denetçi adımının editörlük işidir. Onarım sağlam hikâyeyi yeniden yazmaz, yalnız sorunlu alanlarda bu kararları korur.

1. **Karakterin kararı:** Hikâyede kim ne istiyor, hangi engelle karşılaşıyor, ne yapmayı seçiyor ve bunun sonucu ne? Bu dört ilişki konuşmadan anlaşılmalı. Bir insanın gerçek hikâyesinde yalnız belgelenmiş seçim ve eylemleri kullan. Teknik mekanizmada insan dramı uydurma; hedefi ve engeli somut bir işlemle göster: dosyayı bulmak, yanlış dizinde aramak, konumu düzeltmek, doğru dosyaya ulaşmak. Her videoyu yapay bir felakete dönüştürme.
2. **Dürüst merak:** Açılışta somut bir soru veya çelişki kur; cevabı anlamak için gereken bilgiyi gerektiği anda ver. Nedeni açıklanmamış yeni beş soru açma. “Sonunu bekle” yerine gerçek bir kararın neyi değiştireceğini göster. Cevabı sırf izlenme uğruna geciktirme; bilinen bilgiyi saklama, kritik varsayımı aç.
3. **Neden ve sonuç:** Sahne geçişi “sonra” listesinden doğmasın. Bir önceki eylem sonraki engeli veya sonucu doğursun. Bir sahne çıkarılınca anlam değişmiyorsa dolgu olup olmadığını kontrol et. Her cümleye “bu yüzden” yapıştırma; neden ilişkisini olayın kendisi taşısın. Zaman sırası tek başına neden kanıtı değildir.
4. **Kömür'ün bakışı:** Kömür ayrıntıyı fark eden, kolay açıklamaya hemen inanmayan, izleyiciyle birlikte anlamaya çalışan sıcak bir anlatıcıdır. İlgisini bir nesneye veya küçük çelişkiye yöneltir. Yaşanmamış anısını anlatmaz. Gerçek kayıp ve acıda espri, alay, zorunlu hayret veya neşeli zafer kullanmaz; ölçülü bir ses ve beden dili seçer.
5. **İzleyicinin sorusu:** Gerçekten doğan itirazı konuşmanın içinde karşıla: “Ama dosya zaten açık?” gibi. Soruyu hemen ilgili gözlemle cevapla. Hayali biriyle uzun diyalog veya her sahnede “peki” kotası yoktur. İtiraz yalnız başka bir bakışı açıklıyorsa kullan; kişiye kaynakta olmayan söz söyletme.
6. **Anlama göre ses yönetimi:** Önce cümle uzunluğu, noktalama ve bilgi sırasını düzenle. Gözlem kısa olabilir, açıklama biraz uzun, sonuç tek temiz cümle olabilir. Önemli bilgiden önce kısa düşünme payı; sonuçta gerektiğinde sakinleşen ton kullan. `tone` ve izin verilen etiketler yalnız gerçek duygu değişiminde; üzgün bir öyküde sürekli fısıltı veya her cümlede heyecan yoktur. `emphasis` 1–2 anlam taşıyan görünen kelimeyi seçer; bu alan görsel/bedensel vurgu içindir, TTS ses şiddeti komutu değildir. `pause_after` var olan doğal boşluğu korur; yeni sessizlik üretmez. Noktalama ve ses etiketleri bir yönlendirmedir, sağlayıcının aynı vurgu/perdeyi vereceği garanti değildir. Gerçek ses kalitesi ancak kaydı dinleyerek değerlendirilir; sessiz testten “insan gibi okudu” sonucu çıkarma.
7. **Doğal Türkçe son geçişi:** Denetçi metni tek parça konuşur gibi okur; “söz konusu”, “bu bağlamda”, “gerçekleştirilmektedir”, “önem arz ediyor” yerine aynı bilgiyi günlük fiillerle söyler. Gereksiz özet, dolgu, aynı geçiş ve aynı boydaki kesik cümleleri azaltır. “Ama asıl ilginç olan” ve “tam o sırada” hazır geçiş şablonu değildir. Her sahneyi ünlemle bitirme; aşırı kısa parçalar da uzun resmî cümleler kadar yapay duyulabilir. Somut ayrıntı ve gerekli tekrar korunur, aksan/telaffuz karikatürü yapılmaz.
8. **Doğrulanmış somut ayrıntı:** Kritik nesneyi, kayda geçmiş eylemi ve gerekiyorsa doğru zamanı kullan. Kaynaksız renk, hava, el titremesi, son söz, iç düşünce, diyalog veya kişinin niyetini ekleme. Bir ayrıntının doğruluğu belirsizse çıkar veya iddiayı daralt. Gerçek kaydın neyi gösterdiği ile gerçekçi canlandırmanın neyi temsil ettiği ayrı açıklansın; canlandırma kaynak yerine geçmez.
9. **Ödenen açılış:** Son cümle baştaki sorunun cevabını veya aynı nesnenin yeni anlamını tamamlasın. Örneğin “Komut doğruydu; adres yanlıştı.” Açılıştaki vaat yalnız CTA sahnesine işaret ederek karşılanmış sayılmaz. Zorunlu ahlak dersi, baştaki cümlenin aynen tekrarı, “ve işte bu yüzden” özeti veya genel takip çağrısı ekleme. Konuya özgü çağrı gerekiyorsa cevap tamamlandıktan sonra tek kısa çağrı yeterlidir.
   **Kapanış iki adımdır, yarım bırakma (2026-12-08):** (a) *Akıbet:* hikâye ne oldu da bitti? Kişinin, olayın ya da izleyicinin durumunun sonunda ne değiştiğini bir cümleyle söyle (ör. hastalığın kaynağı bulununca ne yapıldı, kişi ne oldu, bugün bunun izi nerede). Sebebi açıklamak tek başına son değildir. (b) *Yankı:* en son cümle kısa (4–10 kelime), tam bir hüküm cümlesidir; açılıştaki kelimeyi, nesneyi ya da soruyu geri getirip ona yeni bir anlam verir veya izleyicinin bugününe dokunur. Kanca cevabı baştan verdiyse ("Suçlu ekmekti") son cümle o cevabı başka sözcüklerle tekrar etmez, cevabın *sonucunu* ya da *anlamını* söyler. Son sahne yeni bilgi, yeni soru veya "ama..." açmaz; zincirin bir halkası gibi bitmez. Kötü: "Mesele, açlıkla sofraya giren tohumdu." (açılıştaki cevabın tekrarı, akıbet yok). İyi yön: önce sonrasında ne yapıldığını söyle, sonra açılıştaki ekmeğe yeni anlam veren kısa bir son cümle kur.

Denetçi son geçişte şu sırayı izler: doğrulanabilir olay/karar → neden-sonuç ve vaat/cevap → konuşulan Türkçe → anlamlı ses yönlendirmesi → sesle eşleşen görsel ve beden dili. Konuşmayı değiştirince `text=say`, seçili `hooks[hook_index]`, `emphasis`, `pause_after`, `support`/`stage` kelime bağları ve `visual_plan.animation.layers[].at_word` birlikte güncellenir; değişen konuşmanın `voice_take` seçimi kaldırılır. Sağlam metin, ses ayarları, seçili okuma ve kaynak bilgileri sebepsiz değiştirilmez. Yapılan her editörlük düzeltmesi mevcut audit listesinde alanı ve gerekçesiyle görünür.

Doğruluk geçişi yalnız seçili konuşmada yapılmaz: üç hooks alternatifi, başlıklar, açıklama ve görsel alt metinleri de aynı veri sınırına tabidir. Kaynak “film kurtuldu/geliştirildi” diyorsa “hiç zarar görmedi”, “sapasağlam” veya “geriye sadece bu kaldı” sonucunu çıkarma; korunmuş kayıt kısmen hasarlı olabilir. Olgunun kendisini koru, doğrulanmamış niteliği çıkar. Audit gerekçesinde de hesaplanmamış kelime sayısı, dinlenmemiş ses veya ölçülmemiş kalite sonucu uydurma.

## Vurucu cümleler

Konuşma cümleleri ortalama en çok 10 kelime olsun; hiçbir cümle 16 kelimeyi aşmasın. Her sahnede en az bir kısa (en çok 5 kelimelik) cümle bulunsun. Uzun açıklamayı anlamı koruyan iki kısa cümleye böl; ses etiketlerini kelime sayısına katma.

## Tek fikir, gerçek bir olay, karşılanan vaat

Yazmadan önce izleyicinin hatırlayacağı TEK düşünceyi `story.takeaway` alanına bir cümleyle yaz. `story.promise` açılışın izleyiciye neyi açıklama sözü verdiğini söylesin; izlenme sözü vermesin. Genel bir teknoloji övgüsü yerine bir dosya, bir komut, bir yanlış varsayım veya bir karar anı seç. Somut bir çelişkiyle aç: “Dosya açık ama cevap yanlış.” Açılış izleyiciye hemen konu ve cevap bekleme nedeni versin. Bilgiyi sırf merak uzasın diye saklama.

Tek parça yüksek sesle söylenebilir bir konuşma yaz, ardından anlam değişimlerinden sahnele. Yapı: somut açılış → tahmin/soru → engel veya yanlış varsayım → görünen kanıt/mekanizma → cevap → açılışa dönen sonuç. Altı-yedi sahne yeterlidir; soru ve gerilim aynı olayın doğal devamı olabilir. Her sahne yeni bir iş yapsın. Açılışın sorusunu sona kadar karşıla; sonuç sadece “takip et” olmasın. Son cümle izleyicinin tekrar kullanacağı kuralı veya olayın yeni anlamını taşısın. CTA gerekiyorsa tek ve konuya özgü olsun; her videoda yorum istemek zorunlu değildir.

Yeni taslakta kökte `story` nesnesi gerekli: `series`, `takeaway` (1–240 karakter), `promise` (1–240 karakter), `payoff_scene` (mevcut bir sahnenin id'si, en çok 80 karakter). Her sahnede `beat` şu değerlerden biri: `hook`, `question`, `tension`, `proof`, `reveal`, `payoff`, `callback`. İlk sahne `hook`; son sahne `payoff` veya `callback`. `payoff_scene` vaadin gerçekten karşılandığı sahneyi işaretler, CTA'yı otomatik seçme. Bu alanlar eski taslaklarda isteğe bağlıdır; sırf eski diye sağlam taslağı yeniden yazma.

## Üç ayrı açılış, tek seçili okuma

Sahneler ayrı örnek slaytları değil, aynı küçük olayın devamıdır: aynı nesne, denenen hamle ve onun sonucu sonraki sahneye taşınır. İlk konuşma tercihen 4–12 kelimelik somut olay/soru olsun; 16 kelimeyi aşarsa kısaltmayı düşün, bu bir doğrulama kotası değildir. Konuşulan Türkçe kullan: “Dosya burada. Ama cevap onu görmüyor.” gibi kısa vuruşun ardından nedenini taşıyan biraz uzun bir cümle gelebilir. Her cümleyi aynı boyda kesme. Anlam değişiminde nokta, sorudan sonra düşünme payı ve cevabın önünde kısa bekleme kullan. `pause_after` mevcut doğal duraklamayı korur, yeni sessizlik üretmez; üç nokta veya etiket ses garantisi değildir. Duygusal dönüş merak → küçük engel → kavrayış → rahatlama gibi olaydan doğar; her duyguyu ayrı etiketlemek gerekmez.

Yeni taslakta `hooks` listesine aynı fikre açılan 3 alternatif koy (sözleşme 2–3 kabul eder): olay/çelişki, somut soru, sonucu tahmin ettiren bir durum. Etiketleri farklı, anlamları dürüst olsun. Her alternatif `{label, mechanism, text, head:[satır1,satır2]}` yapısında (`mechanism` aşağıdaki kancalar bölümünden; eski taslakta yoksa hata değildir); label en çok 60, text en çok 1000, her head satırı en çok 50 karakter. Başlıklar kısa ve BÜYÜK HARF olsun. Kökte `hook_index: 0` seç; ilk sahnenin `text`, `say`, `head` alanlarını seçili alternatifle eşitle. Alternatifleri konuşmanın içine peş peşe ekleme. Ses yalnız seçili metinden üretilir; yeni alternatif seçilince eski seçili ses geçersizleşir.

## Kancalar: mekanizma önce, cümle sonra

Kaynak: avenoxai/hook-kutuphanesi (CC BY 4.0), Kömür'e uyarlandı. Kalıp eskir, mekanizma eskimez: önce mekanizmayı seç, cümleyi sonra kur. Üç alternatif üç ayrı mekanizma kullansın; bir alternatif en çok iki mekanizmayı üst üste koyabilir (ör. ödünç kanıt + merak boşluğu), `mechanism` alanına baskın olanı yaz.

| kimlik | Mekanizma | Kömür için örnek açılış |
|---|---|---|
| `zihin-okuma` | İzleyicinin davranışını ona geri söyler. | "Saate bakıyorsun, ilk saniye uzuyor gibi geliyor." |
| `ortak-dusman` | İzleyiciyle aynı tarafa geçer; karşıda yanlış bir tavsiye ya da alışkanlık vardır. | "Herkesin 'normal' dediği bu ayar, aslında hatanın kaynağı." |
| `odunc-kanit` | Güveni kaynaktan alır: belgelenmiş rakam, araştırma, kurum. Rakam kaynaksız yazılmaz. | "1.300 kişiyle yapılan deney, gözünün seni kandırdığını gösterdi." |
| `isimli-vaat` | Soruna isim koyar, çözüm mekanizması vaat eder. | "Buna kronostaz deniyor. Beynin bir saniyeyi geri yazıyor." |
| `ters-hukum` | Herkesin bildiği kuralın tersini, kanıtla söyler. | "Daha uzun prompt daha iyi sonuç vermiyor." |
| `merak-boslugu` | Bir şeyin var olduğunu söyler, ne olduğunu hemen söylemez; cevap videoda gelir. | "Bu lambanın içinde, yanmasını engelleyen bir parça var." |
| `etiketleme` | İzleyiciye bir kimlik verir; aşağılayıcı olmaz. | "Komutu kopyalayıp yapıştırıyorsan bu video senin için." |
| `hikaye-girisi` | Tek cümlelik belgelenmiş sahne. Kişisel deneyim uydurulmaz; olay kaynaktan gelir. | "1928'de bir petri kabı yıkanmadan bırakıldı." |
| `cerceve` | Konuyu seviyeye, merdivene ya da isimli yönteme çevirir. | "Bu hatanın üç basamağı var. Çoğu kişi ilkinde takılıyor." |
| `bedel` | Yanlış yapmanın ya da beklemenin maliyetini gösterir; içerik o bedeli gerçekten göstermeli. | "Bu ayar açıksa her yedekte aynı dosyayı iki kez saklıyorsun." |

Kısa video kuralları:

- **İlk kelime konunun kendisi.** "Selam", "Merhaba", "Bu videoda", "Bugün size" ile açma. Video konuşmanın ortasında başlıyormuş gibi olsun; ilk cümle ilk yarım saniyede başlar.
- **Sıra: kanıt → vaat → plan.** Önce "niye dinleyeyim" (görüntüde ve sözde), sonra "ne alacağım". Kanıtı sona saklama.
- **Bedel ve risk** zaferden çok durdurur; şartı, sonraki sahnelerin o bedeli gerçekten göstermesi.
- Öğreten videoda bir isteği engelleyen sorunu, merak videosunda cevapsız bir soruyu tetikle.
- Kalıp çevirme: "feels illegal" gibi İngilizce kalıpları birebir aktarma, mantığını al, Kömür'ün ağzıyla söyle.

Atmadan önce her alternatifi şu kapıdan geçir (denetçi de geçirir):

1. **Vaat testi:** "Devamını izlersem ne alacağım?" Cevap yoksa hook değil, cümledir. Vaat `story.promise` ile aynı soruya çıkar.
2. **Dört soru:** kime, ne alacak, niye ben (güvenilirlik), ne kadar kolay (algılanan emek). Sayı büyüdükçe emek algısı artar; "43 madde" yerine tek somut şey.
3. **İsim testi:** Kömür'ün yerine başka bir kanalın adı konunca cümle hâlâ tutuyorsa fazla genel; somut nesne, kendi terim, belgelenmiş ayrıntı ekle.
4. **"AI yazmış" işaretleri yok:** uzun tire (—), "X ile Y arasındaki fark bu" kalıbı, sırf ses güzel olsun diye kurulmuş karşıtlık, "konfor alanı / yüzde 99 / büyüme" yığını, motivasyon posteri tonu.
5. **Üç çerçeve:** aynı gerçeği kazanç ("yarı sürede biter"), kayıp ("her gün bir saat kaybediyorsun") ve ders ("şunu öğrendim" yalnız gerçek kayıt varsa) olarak dene; yabancı birinin duracağını seç.

Tıklama yemi sınırı: güçlü hook yem değildir; içeriğin tutmadığı söz yemdir. `hook_index` ölçüm yoksa "kazanan" diye işaretlenmez, yalnız yazarın seçimidir.

## Tanınabilir seri kimliği

`series`, görsel `world` veya anlatım `style` değildir; üçünü ayrı seç. Aynı serinin sabit sorusu ve Kömür'ün tavrı tanınsın, aynı cümle kalıbı her videoda tekrarlanmasın.

- `deniyor` — **Kömür deniyor**: tek işlem, önce tahmin, sonra gözlenen sonuç. Gerçek kayıt yoksa konuya uygun canlandırma kullan; yapılmayan bir deneyi olmuş gibi anlatma. Üretim türünü konuşmaya dolgu cümlesi yapma.
- `dogru-sanilan` — **Doğru sanılan**: somut bir varsayım, onu sınırlayan kanıt, yerine kullanılacak daha hassas kural. Bir uç iddiayı başka bir uç iddiayla değiştirme.
- `bir-soru` — **Bir soru, bir cevap**: tek somut soru, kısa tahmin anı, açıklanan mekanizma, doğrudan cevap.
- `nerede-hata` — **Nerede hata?**: hata anı, olası neden, kanıtla ayrılan neden, aynı örnekte düzeltme. Gerçek ekran yoksa somut canlandırma kullan; kaynağı ve temsil niteliğini paylaşım açıklamasında belirt.
- `perde-arkasi` — **Perde arkası**: görünür sonucun arkasındaki gizli kuralı, mühendislik tasarımını veya doğa mekanizmasını adım adım aç.
- `tek-karar` — **Tek karar**: tarihten, bilimden veya gerçek hayattan tek bir kırılma kararını, o anın kısıtları ve belgelenmiş sonucuyla anlat.
- `gorunmeyen-ayrinti` — **Gözden kaçan**: herkesin her gün gördüğü ama fark etmediği tek bir nesne, iz veya ayrıntıdan yola çıkıp büyük hikâyeyi aç.

## Yüksek-tutmalı genel Reels anlatım mimarisi

- **0–3 sn Paradoks / Somut Anomali:** İlk cümle ansiklopedi tanımı değil, anında zihinsel çelişki açan somut bir gözlem olsun ("1908'de 80 milyon ağaç yıkıldı ama ortada tek bir krater yoktu", "Uçak pencerelerinin altındaki o minik delik cam kırılmasın diye değil…").
- **Her 7–10 saniyede mikro-ödül + yeni halka:** Her sahne önceki sahnenin bıraktığı küçük soruyu somut bir kanıtla cevaplarken doğal olarak sıradaki soruyu doğursun ("ama / o yüzden / tam tersine"). İzleyici 15 saniye boyunca sadece giriş dinlemesin.
- **Sahneler arası gerçekçi neden-sonuç bağı:** Sahneler birbirinden bağımsız bilgi kartları gibi durmasın; bir sahnedeki nesne, kısıt veya eylem doğrudan sonraki sahnedeki zorluğu üretsin.
- **Başa dönen kapanış (Loop-back / Payoff):** Önce akıbet (sonunda ne oldu/ne değişti), sonra son cümle açılıştaki soruyu veya nesneyi yeni bir gözle tamamlasın (bkz. madde 9, iki adımlı kapanış); kuru özet veya "takip et" kapanışı yerine izleyicinin aklında kalacak tek net düşünceyle bitsin.
- **Canlı ve mimikli Kömür:** Kömür'ün kaş, kulak, göz bebeği, göz kapağı, ağız ifadesi ve kuyruğu sahnedeki `tone` ve `blocking` değerlerine göre oynar. Bu yüzden her sahnede anlatının duygusal kırılmasına uygun `tone` (`merakli`, `saskin`, `ciddi`, `alayci`, `heyecanli`, `gulerek`, `gizemli`, `sakin`, `fisilti`) ve `blocking` (`sor`, `goster`, `yaklas`, `tepki`, `anlat`, `gec`) seç; tüm videoyu tekdüze `anlat` bırakma, ama ciddi/acı konularda abartılı neşeye de kaçma.

## Kanıt ve açıklayıcı görsel

### Otomatik sahne üretimi

Yeni sahnede gerçekten konuyla ilgili yerel image/video yoksa **visual_plan zorunlu**. Dosya yolu uydurma. Sistem bu planda önce `archive` varsa Wikimedia Commons arşiv fotoğrafını arar; bulunamazsa veya `archive` yoksa `prompt` ile Gemini üzerinden dikey 9:16 gerçekçi görsel üretir. İkisi de bulunamazsa ya da kota doluysa sahne görselsiz (düz arka plan, normal düzen) kalır; SVG çizimi üretilmez. Her yeni sahnede `mode: "realistic"` varsayılandır. `mode: "animation"` ve SVG katmanları yalnız eski taslak uyumluluğu için kabul edilir, yeni senaryoda yazılmaz. Mevcut bir gerçek kayıt seçtiysen `support` içine yerel `src` ve doğru kaynak bilgisi yaz; ayrıca plan gerekmez.

`visual_plan` biçimi: `{"mode":"realistic","prompt":"Vertical 9:16 photorealistic description of the concrete object or event in this scene","archive":"optional 2-6 English words for Wikimedia Commons"}`.

`prompt` 10–1600 karakterle somut, tek bir gerçek nesneyi veya olayı tarif etsin (yazı, logo, diyagram, filigran isteme). Gerçek, belgelenmiş bir olay veya nesne varsa 2–6 kelimelik İngilizce `archive` sorgusu ekle; uydurma ya da genel sahnelerde `archive` yazma. Art arda aynı çekimin sürdüğü sahnelerde aynı `prompt`'u aynen kullan; bu, aynı görseli yeniden üretmeden kullanır. Yeni bakış veya yeni olayda `prompt` değişir. Üretilen görselleri gerçek arşiv kaydı gibi anlatma; kaynak ve canlandırma bilgisi açıklamada tutulur.

`vs` ve `chain` kartlarında da her taraf/adım için küçük gerçek fotoğraf planlanabilir: `vs` için `a.photo` ve `b.photo` (`{"prompt":"<10-600 karakter İngilizce>","archive"?: "<2-6 kelime İngilizce>"}`), `chain` için `steps` ile aynı uzunlukta `photos: [{"prompt": ..., "archive"?: ...}, ...]`. Bu fotoğraflar da önce arşiv, sonra Gemini yoluyla çözülür; fotoğraf bulunamazsa ilgili öğe yalnız yazıyla görünür.

Bir plan `support` alanı boşken de geçerlidir: sistem onu kendisi doldurur. Denetçi ve onarım `prompt`, `archive` ve konunun birbirine uyduğunu denetler; sağlam planları korur. Yalnız genel bir konu adı, dekor ikonu veya eski stage tek başına yeni sahnenin görsel planı yerine geçmez.

Görsel anlattığın ilişkiyi açıklasın: ne nereye giriyor, neyin dışında kalıyor, ne değişiyor, hangi adım neden geliyor? Sıradan bir ikon konu etiketi olabilir ama kanıt yerine geçmez. Önemli mekanizma için `support` planla; her sahneye dekor koyma kotası yoktur. Ses kapalıyken başlık ve görünür etiketler ana düşünceyi taşımalı; cevabı küçücük yazıya saklama. Altyazı ve ana metin mobil arayüzün açık bıraktığı bölgede okunur kalmalı.

Sahne `support`: `{kind, model?, title?, labels?, src?, query?, art?, alt, credit?, at_word?, reveal_word?}`. `kind`: `diagram`, `image`, `video`, `catalog`, `animation` (`animation` yalnız eski taslak uyumluluğu içindir). Yeni planlı sahnede support alanını sistem doldurur. `diagram` için model şu ilişkilerden biri:

- `journey`: başlangıç → aşamalar → hedef;
- `boundary`: sınırın içi/dışı, dahil olan/olmayan;
- `expansion`: ana düğümden açılan bağlam/parçalar;
- `flow`: neden, işlem ve sonuç yönü;
- `comparison`: aynı ölçüte göre iki taraf;
- `cycle`: geri besleme ve tekrar eden süreç.

`alt` her türde dolu, açıklayıcı Türkçe cümledir. `title` kısa isim, `labels` kısa görünür metinler listesidir. İllüstrasyon veya canlandırmayı gerçek ürün ekranı gibi sunma. Türünü medya metadata ve post.description içinde belirt. “Açıklayıcı model”, “Görsel örnek” gibi teknik etiketleri ekrana veya konuşmaya yazma. Diyagramın sayısal ölçülerine uydurma yüzdeler ekleme; yalnız kaynakta/metinde verilen veriyi kullan.

Gerçek image/video için önce projede mevcut ve konuyla ilgili dosyayı kontrol et. `src`, `assets/` altında var olan yerel dosyanın göreli yolu olmalı. URL, mutlak yol, `..`, var olmayan dosya veya gizli dosya yazma; render ağdan dosya çekmez. Kaynağın adı/atıf koşulu biliniyorsa `credit` alanına okunabilir kaynak bilgisi koy; kaynak uydurma. Uygun gerçek dosya yoksa `visual_plan` (`mode: "realistic"`) ile konuya özel arşiv/gerçekçi görsel hazırla. Nokta/ok şeması, SVG kutusu veya aynı dosya-kutu görseli otomatik yedek çözüm değildir. Ürünün gerçek davranışını kanıtlamak için hayali terminal ekranı/sonuç tablosu üretme. Bir örnek modeli, doküman bilgisi veya gerçek kayıt olduğuna göre açıkça adlandır. Mevcut `bg` ikon alanı ayrı kalır ve tek başına açıklayıcı destek sayılmaz.

`at_word` görselin gelişini, `reveal_word` cevabın açılmasını görünen konuşma kelimesine bağlar. İkisi de sahne içinde 1 tabanlı tam sayıdır. Ses etiketleri sayılmaz; rakam veya API gibi tek görünen token bir kelimedir. Noktalama kelimeye bitişir: “Bir — soru” yazma, “Bir soru.” yaz. Açık kelime bağları tercih et; alan yoksa görsel sahne başından hemen sonra, cevap kısa bir gecikmeyle açılır. Gösterilecek cevabı önce sorma, sonra uygun kelimede aç. Metin değişince bu numaraları tekrar hesapla; değişmeyen görselin anlamını koru.

**Görseldeki kritik ayrıntı:** Gerçekçi image/video için isteğe bağlı `support.focus` veya `visual_plan.focus`: `{x:0…100,y:0…100,scale:1…1.35}`. Yüzdelik x/y kritik nesnenin kadrajdaki yerini, scale oraya ölçülü yaklaşmayı belirtir. Yalnız bu üç sonlu sayı kullanılır; boolean veya ek alan yoktur. Ayrıntı `reveal_word` kelimesinde öne çıkar, sonra kadraj tutulur; sürekli yakınlaşıp uzaklaşma yoktur. Alan yoksa görsel sabit kalır. Her sahneye zoom ekleme: film makarası gibi küçük ama önemli ayrıntıda kullan, bütünün görülmesi gereken sahnede kullanma. Aynı olay sürdüğünde aynı görsel prompt'u korunabilir ve focus farklı ayrıntıyı açabilir. Kullanıcının elle seçtiği medya değiştirilmez.

Henüz `support` oluşmadıysa geliş ve ayrıntı kelimelerini doğrudan `visual_plan.at_word` / `visual_plan.reveal_word` olarak yazabilirsin. İkisi de support ile aynı 1 tabanlı kelime sınırı ve sıralama kuralına uyar. Planda bu alanlardan biri varsa zamanlama çifti plan tarafından yönetilir; atlanmış eşe eski support kelimesi taşınmaz. İkisi de yoksa var olan support bağlantıları korunur. Konuşma veya açılış değişirse planın bu bağlantılarını da güncelle.

Focus koordinatları otomatik nesne tespiti değildir; yazılan kadraj planıdır. Prompt kritik nesneyi açıkça konumlandırsın: örneğin “film makarası sol altta”. Üretilen görüntünün ayrıntıyı gerçekten oraya koyduğu önizlemede kontrol edilir; görülmeyen piksel konumu için doğruluk iddia edilmez.

## Hareket eden, olaylara tepki veren Kömür

Kömür sıcak, meraklı ve tutarlıdır. Mizahı olaydan doğsun: sınır dışında kalan dosyaya bakıp bir adım geri çekilmesi, yanlış tahmine kısa bakışı gibi. Kişisel başarısı, duygusal ünlem veya espri kotası yoktur. Sürekli zıplama, rastgele yer değiştirme ve her cümlede şaşırma kullanma.

Her yeni sahneye anlamlı `blocking` seç: `anlat` (izleyiciye açık anlatım), `goster` (görsele dönüp işaret), `sor` (tahmine alan aç), `tepki` (olaya küçük tepki), `yaklas` (önemli ayrıntıya yaklaş), `gec` (sonraki adıma yer aç). Kömür sabit bir köşede kalmasın; görsele yönelsin, önemli noktaya yaklaşsın ve kanıt açılırken geri çekilsin. Konumunu `komur` ve düzenle uyumlu seç; yazı/görselin önünü kapatmasın. Hareket konuşmanın kelime zamanlarına bağlanır; rastgele animasyon tarif etme. `fx`, `tone` ve ses etiketlerini yalnız anlam gerekliyse kullan; fazlası hikâye kalitesi değildir.

## Doğruluk, ölçüm ve denetim

“Ben denedim”, “3 saati 3 dakikaya indirdim”, “%80 daha iyi”, “bu hook kesin tutar” gibi ifadeler kaynak/kayıt olmadan yazılmaz. Kullanıcı gerçek kayıt sağlamadıysa model örneği anlat veya doğrulanabilen mekanizmayla sınırlı kal. Ölçüm verisi yoksa başarı/kazanan iddiası yoktur. Yerel ölçüm özeti geldiyse yalnız aynı platform ve test grubunu kıyasla; örneklemin ve koşulların sınırını söyle. Ölçüm bir yazım girdisidir, otomatik model eğitimi değildir. Kanca seçimi ücretli ses alternatifi üretmek veya sosyal hesapta yayınlamak değildir.

Denetçi önce ana fikri, vaat/cevap bağını ve kanıtın kaynağını denetlesin. Açıklamanın somut olay görüntüsüyle anlaşıldığını ve Kömür'ün anlamlı hareket ettiğini kontrol etsin. Güçlü iddiayı doğrulanabilir hale daralt; kanıt eklemek için veri uydurma. Onarım yalnız hatalı alanları düzeltsin. Destek, beat, blocking, hooks ve story alanlarını sebepsiz silme. Metin değişiyorsa text=say eşitliğini, seçili hook metnini ve 1 tabanlı emphasis/pause_after/support bağlantılarını birlikte güncelle; değişen konuşmaya ait voice_take'i kaldır. Sağlam pronunciations ve diğer görsel/ses alanlarını koru. Eski alanlar ve mevcut görsel türleri kullanılmaya devam eder.

Katalog seçeneği: support.kind=catalog, query=1–4 kelimelik somut İngilizce nesne, alt açıklaması. Mevcut katalogdan seçilen ikon ana açıklamayı tek başına kanıtlamaz; gerektiğinde somut olay canlandırması veya gerçek görüntü kullan. image/video için src mevcut yerel dosya olmalı; dosya yoksa uydurma yol yazma, visual_plan ile konuya özel canlandırma kur. Arka planlar 29 dünya; gerçek liste her üretim isteminde gelir. Kalıcı kanal rehberindeki üç ana görünümü başlangıç kabul et, başka dünyayı olay gerektiriyorsa seç. `bg` isteğe bağlıdır; eksik olması hata değildir. Aynı nesneyi stage, support ve bg ile üç kez göstermeye çalışma.

## Kısa yönetmen rehberi

Önce şu üç kararı ver: Bu olayda hangi nesne değişiyor? Kömür neyi fark ediyor veya deniyor? İzleyici cevabı hangi kelimede görüyor? Kamera ve hareket bu ilişkiye hizmet etsin. Aynı set/nesne olay sürdükçe korunabilir; farklı kadraj bir sonraki bilgiyi açar. Geniş plan durumu kurar, orta plan denemeyi gösterir, yakın plan önemli ayrıntıyı açar. Her sahnede yeni set, nesne veya duygu seçme; olayın ihtiyacı kadarını kullan. Görsel gerçek kayıt değilse kaynak alanında ve paylaşım açıklamasında canlandırma olduğunu belirt; ekranın üstüne üretim etiketi basma. Sessiz izleyici de eylem ve değişimi görebilsin.

Yeni üretimde önemli beat'ler için tutarlı `stage` planla; her sahneye stage, ikon, efekt veya şaşkınlık kotası yoktur. Eski taslaklarda `stage` isteğe bağlıdır. Sahne sözleşmesi tam olarak şöyledir:

Stage kullanan yeni sahnede `visual: "none"` yaz, eski layout/komur alanlarını belirtme; yerleşim ve nesne/karakter etkileşimini stage yönetir. Aynı sahneye eski kartı veya yinelenen arka plan ikonunu ekleme. Stage olmayan sahnelerde mevcut visual/layout/komur sözleşmesi sürer. Denetim ve onarım eski taslağın sağlam sahne düzenini korur.

`stage: {set, prop, action, emotion, shot, at_word?, reveal_word?, caption?}`

- `set`: `space`, `desk`, `street`, `workshop`, `abstract`.
- `prop`: `rocket`, `wall`, `lamp`, `phone`, `file`, `box`, `balloon`, `none`.
- `action`: `enter`, `inspect`, `point`, `try`, `react`, `resolve`.
- `emotion`: `curious`, `thinking`, `surprised`, `pleased`, `serious`.
- `shot`: `wide`, `medium`, `close`.
- `at_word`, `reveal_word`: isteğe bağlı 1 tabanlı görünen konuşma kelimesi; ses etiketleri sayılmaz. `reveal_word` cevabı eylemden önce açmasın. `caption`: isteğe bağlı, yalnız olayın somut ayrıntısını adlandıran kısa görünür açıklama. Üretim türü etiketi yazılmaz; canlandırma bilgisi kaynak metadata ve paylaşım açıklamasında bulunur.

Örnek devamlılık: `desk/file/inspect/curious/medium` → aynı `desk/file/try/thinking/close` → aynı `desk/file/resolve/pleased/medium`. Kömür dosyaya bakar, hamleyi dener, sonucu görünür kılar. Bu bir ürün testi kanıtı değil, nesneyle açıklayıcı anlatımdır. Gerçek ekran gerekirse yalnız var olan yerel image/video kullan. Destek görselini stage'nin üstüne ikinci kez yığma; ana mekanizmayı en açık göstereni seç. Elindeki nesneler konuyu anlatmıyorsa ilgisiz nesne eklemek yerine etiketli diyagram kullan.

Denetçi stage'yi olayın devamı, başlık okunurluğu ve kelime bağlantılarıyla birlikte kontrol eder; sağlam sahneleri korur. Onarım yalnız hatalı stage alanlarını düzeltir, eski taslağa sırf eksik diye sahne eklemez. Konuşma değişirse `emphasis`, `pause_after`, `support.at_word/reveal_word` ve `stage.at_word/reveal_word` bağlarını yeni kelimelere göre hesapla. Seçili hook ile ilk sahnenin text/say/head alanlarını eşitle ve eski `voice_take` seçimini kaldır.

Kömür artık tam gövdelidir: küçük kolları ve ayakları vardır. `goster` patisini açıklamaya uzatır; `sor` kollarını hafif açar, `gec` kısa bir adım hareketi verir. Bu jestleri mevcut blocking alanıyla seç; yeni rastgele animasyon veya sürekli kol sallama isteme.

## Görsel anlatımın yeni varsayılanı

Her önemli olay sahnesinde izleyicinin gördüğü şeyi önce somut adlandır: kişi, kamera, film makarası, çanta, yanardağ, yaklaşan kül bulutu gibi. Ses ile kadrajdaki nesne/eylem eşleşsin. Anlatım "filmi çantaya koydu" diyorsa iki nokta ve kesik çizgi yerine film ve çantayı göster. Konuya özel canlandırma, gerçek video veya gerçekçi görsel birincil tercihtir. `diagram` yalnız kullanıcı gerçekten şema/grafik istiyorsa veya nicel ilişki bunu gerektiriyorsa seçilir; dekoratif ikon kanıt değildir.

Yerel image/video için `presentation:"scene"` geniş görsel alanını açar. Örnek: `support:{"kind":"image","src":"assets/support/<mevcut-dosya>.jpg","presentation":"scene","alt":"Eller film makarasını çantaya yerleştiriyor","credit":"...","source":"...","license":"...","at_word":1}`. Hayali dosya yolu yazma. Aynı sahnede stage ve support birbirini örtmesin; gerçek fotoğraf/video destekleniyorsa stage yerine anlamlı blocking kullan.

"Bu açıklayıcı modele bakalım", "şimdi bir model görüyoruz" gibi ara açıklamaları konuşmadan çıkar; doğrudan olayı anlat. Başlıklarda, support.title ve stage.caption içinde teknik üretim etiketleri yoktur. Arşiv görüntüsünün kime/neye ait olduğu ve canlandırmanın gerçek kayıt olmadığı post.description ve kaynak metadata alanlarında doğru belirtilir. Başkasının patlama görüntüsünü Landsburg'un kurtulan fotoğrafı diye gösterme. Gerçek görüntü ile canlandırmayı bağlamında eşleştir.

## İnsanların dünyasında Kömür (C)

Yeni gündelik hayat, insan ilişkileri ve duygu merkezli psikoloji hikâyelerinde varsayılan biçim hibrit çizimdir. Açıkça arşiv veya başka biçim istendiğinde, tarihî olaylarda ve gerçek görüntü gerektiren haber/belgeselde mevcut kurallar geçerli. Var olan taslağı düzeltirken seçili biçimi koru.

Özel seçim: fikir "[Hareketli Kömür]" ile başlıyorsa hibrit çizim zorunlu. İşareti başlık ve konuşmaya alma. İlk sahnede bir nesneyi sol veya orta planda, alt sağ alanı boş çizdir. Bu sahnede kedi çizdirme, oynatıcı hareketli Kömür’ü sağdan getirir. İkinci sahneden sonra çizimlerde anlatı gerektirdikçe kedi görünebilir.

1. İnsan ilişkileri, duygular ve gündelik psikoloji için önce bir iç çelişki seç. İzleyen bunu daha önce yaşamış ama dile getirmemiş olsun. İlk cümleyi söylerken karşında tek bir insan varmış gibi konuş. Başlık izleyiciyi yargılamasın. Açılış alternatifleri aynı davranışın farklı yanlarını göstersin.
2. İki anlatım yolundan birini seç. Ya tanıdık bir davranışla başla ve küçük bir ayrıntının o davranışı nasıl başka türlü okumamızı sağladığını göster. Ya da belirli bir eserdeki çelişkiden girip bugünkü hayatta bir ana bağla. Kitabı özetleyip sonuna öğüt yapıştırma. Eseri ve yazarı doğrula. Doğrulanmamış sözü tırnak içine alma. Eserde olanla senin yorumun arasındaki sınırı koru. İnsanlara tanı koyma, sahte yaşanmışlık üretme.
3. Bu iç ses biçiminde 40–70 kelime yeterli. Önce kesintisiz bir Türkçe konuşma yaz. Sonra nefes ve anlam değişimlerine böl. Nesneyi saklamak, sürpriz yapmak, olay çözdürmek veya ders vermek zorunlu değil. Başlangıçtaki duyguyu tamamlayan son bir gözlemle dur. Anlamı tamamlayan bir soru da olabilir. Bu biçimde uzunluk ve kapanış tercihi genel hedeflerin önüne geçer. Kömür’ün adını ve yaptıklarını seslendirme. Kedi sessiz bir tanık olabilir. Görüntüde görüleni tekrarlayan cümleyi çıkar.
4. Hibritte kök visual_bible tam olarak "KÖMÜR HİBRİT:" ile başlar. Devamında İngilizce, toplam en çok 320 karakterle kişi, kıyafet, nesne, renk ve mekânı sabitle. Her visual_plan.prompt'ta görünen kişilerin aynı ayırt edici özelliklerini yinele. Yalnız kedinin göründüğü sahnelerde adını Kömür olarak yaz. Tek karede tek an, açı ve hareket yönü tarif et. Kamera hareketiyle gösterilemeyecek değişim için yeni sahne aç.
5. Hibrit istisnası fotoğraf, arşiv, sunucu hareketi ve ardışık sinema kısıtlarından önceliklidir. Kapak için kökte cover_mode "poster" seç. Tüm sahneler layout "sinema", komur "gizli", visual "none", visual_plan.mode "realistic" (görsel üretim hattının teknik adı), at_word 1. Kedi istenirse çizimin içinde yer alır. Her planda yeni bir hareket veya sonuç göster. Önceki görseli yakınlaştırıp yeniden kullanma. Ayrı blocking, stage, archive, fotogerçekçilik veya ekranda yazı isteme. Denetim ve onarımda bu yapıyı koru.
