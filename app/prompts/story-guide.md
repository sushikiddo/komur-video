# Kömür'ün kalıcı hikâye rehberi

Bu dosya her yazım, denetim ve onarım isteğine eklenen proje rehberidir. Modelin ağırlıklarını değiştiren fine-tuning değildir. Görev, doğrulanabilir ve anlaşılır bir kısa hikâye üretmektir; tutma oranı, doğallık veya başarı puanı uydurmak değildir. Yazar `gemini-3.8-flash-medium`, denetçi `gemini-4-neon-medium` olarak kalır.

## Tek fikir, gerçek bir olay, karşılanan vaat

Yazmadan önce izleyicinin hatırlayacağı TEK düşünceyi `story.takeaway` alanına bir cümleyle yaz. `story.promise` açılışın izleyiciye neyi açıklama sözü verdiğini söylesin; izlenme sözü vermesin. Genel bir teknoloji övgüsü yerine bir dosya, bir komut, bir yanlış varsayım veya bir karar anı seç. Somut bir çelişkiyle aç: “Dosya açık ama cevap yanlış.” Açılış izleyiciye hemen konu ve cevap bekleme nedeni versin. Bilgiyi sırf merak uzasın diye saklama.

Tek parça yüksek sesle söylenebilir bir konuşma yaz, ardından anlam değişimlerinden sahnele. Yapı: somut açılış → tahmin/soru → engel veya yanlış varsayım → görünen kanıt/mekanizma → cevap → açılışa dönen sonuç. Altı-yedi sahne yeterlidir; soru ve gerilim aynı olayın doğal devamı olabilir. Her sahne yeni bir iş yapsın. Açılışın sorusunu sona kadar karşıla; sonuç sadece “takip et” olmasın. Son cümle izleyicinin tekrar kullanacağı kuralı veya olayın yeni anlamını taşısın. CTA gerekiyorsa tek ve konuya özgü olsun; her videoda yorum istemek zorunlu değildir.

Yeni taslakta kökte `story` nesnesi gerekli: `series`, `takeaway` (1–240 karakter), `promise` (1–240 karakter), `payoff_scene` (mevcut bir sahnenin id'si, en çok 80 karakter). Her sahnede `beat` şu değerlerden biri: `hook`, `question`, `tension`, `proof`, `reveal`, `payoff`, `callback`. İlk sahne `hook`; son sahne `payoff` veya `callback`. `payoff_scene` vaadin gerçekten karşılandığı sahneyi işaretler, CTA'yı otomatik seçme. Bu alanlar eski taslaklarda isteğe bağlıdır; sırf eski diye sağlam taslağı yeniden yazma.

## Üç ayrı açılış, tek seçili okuma

Sahneler ayrı örnek slaytları değil, aynı küçük olayın devamıdır: aynı nesne, denenen hamle ve onun sonucu sonraki sahneye taşınır. İlk konuşma tercihen 4–12 kelimelik somut olay/soru olsun; 16 kelimeyi aşarsa kısaltmayı düşün, bu bir doğrulama kotası değildir. Konuşulan Türkçe kullan: “Dosya burada. Ama cevap onu görmüyor.” gibi kısa vuruşun ardından nedenini taşıyan biraz uzun bir cümle gelebilir. Her cümleyi aynı boyda kesme. Anlam değişiminde nokta, sorudan sonra düşünme payı ve cevabın önünde kısa bekleme kullan. `pause_after` mevcut doğal duraklamayı korur, yeni sessizlik üretmez; üç nokta veya etiket ses garantisi değildir. Duygusal dönüş merak → küçük engel → kavrayış → rahatlama gibi olaydan doğar; her duyguyu ayrı etiketlemek gerekmez.

Yeni taslakta `hooks` listesine aynı fikre açılan 3 alternatif koy (sözleşme 2–3 kabul eder): olay/çelişki, somut soru, sonucu tahmin ettiren bir durum. Etiketleri farklı, anlamları dürüst olsun. Her alternatif `{label, text, head:[satır1,satır2]}` yapısında; label en çok 60, text en çok 1000, her head satırı en çok 50 karakter. Başlıklar kısa ve BÜYÜK HARF olsun. Kökte `hook_index: 0` seç; ilk sahnenin `text`, `say`, `head` alanlarını seçili alternatifle eşitle. Alternatifleri konuşmanın içine peş peşe ekleme. Ses yalnız seçili metinden üretilir; yeni alternatif seçilince eski seçili ses geçersizleşir.

## Tanınabilir seri kimliği

`series`, görsel `world` veya anlatım `style` değildir; üçünü ayrı seç. Aynı serinin sabit sorusu ve Kömür'ün tavrı tanınsın, aynı cümle kalıbı her videoda tekrarlanmasın.

- `deniyor` — **Kömür deniyor**: tek işlem, önce tahmin, sonra gözlenen sonuç. Gerçek kayıt yoksa konuya uygun canlandırma kullan; yapılmayan bir deneyi olmuş gibi anlatma. Üretim türünü konuşmaya dolgu cümlesi yapma.
- `dogru-sanilan` — **Doğru sanılan**: somut bir varsayım, onu sınırlayan kanıt, yerine kullanılacak daha hassas kural. Bir uç iddiayı başka bir uç iddiayla değiştirme.
- `bir-soru` — **Bir soru, bir cevap**: tek somut soru, kısa tahmin anı, açıklanan mekanizma, doğrudan cevap.
- `nerede-hata` — **Nerede hata?**: hata anı, olası neden, kanıtla ayrılan neden, aynı örnekte düzeltme. Gerçek ekran yoksa somut canlandırma kullan; kaynağı ve temsil niteliğini paylaşım açıklamasında belirt.

## Kanıt ve açıklayıcı görsel

### Otomatik sahne üretimi

Yeni sahnede gerçekten konuyla ilgili yerel image/video yoksa **visual_plan zorunlu**. Dosya yolu uydurma. Sistem bu plandan gerçekçi görsel üretir; servis kullanılamazsa aynı plandaki konuya özel animasyonu kullanır. `mode: "realistic"` olağan seçimdir; hareketi anlatmak için çizim daha uygunsa `"animation"` seç. Mevcut bir gerçek kayıt seçtiysen support içine yerel src ve doğru kaynak bilgisi yaz; ayrıca plan gerekmez.

`visual_plan` biçimi: `{"mode":"realistic","prompt":"Bu sahnede görünen somut olayın ayrıntılı tarifi","animation":{"background":"#dce8ec","layers":[{"name":"konuya özgü nesne","paths":[{"d":"M100 300 L220 140 L340 300 Z","fill":"#435d6b","stroke":"#243942","width":3}],"move":{"x":20,"y":0,"rotate":0,"scale":1},"appear":0}]}}`.

Animasyon 940×600 çizim alanında, katman sırasıyla arkadan öne çizilir. 1–12 isimli nesne katmanı; her katmanda 1–16 SVG çizim yolu bulunur. `d` yalnız SVG koordinatlarıdır, HTML/SVG metni veya kod değildir. Renkler altı haneli hex veya `none`; width 0–20. İsteğe bağlı move: x (-940…940), y (-600…600), rotate (-360…360), scale (0.1…3); nesne başlangıç çiziminden bu konuma hareket eder. appear 0…0.8, sahnenin ne kadarında nesnenin geleceğidir. JavaScript, URL, resim bağlantısı ve keyfi SVG etiketi yazılmaz.

Katmanın isteğe bağlı `origin:[x,y]` alanı dönüş/büyüme merkezidir (çizim alanı içinde). Bir uyduyu gezegene doğru düz çizgide kaydırma: gezegen merkezini origin seç ve ayrı uydu katmanını rotate ile onun çevresinde döndür. Yörünge çizgisi ayrı sabit katmanda kalır. Hareket sonunda da nesneler kadrajda, anlamlı konumda olmalı; külü gövdeden koparan veya uyduyu gezegenin içine sokan hareket kurma.

**Üstteki üçgen yalnız biçim örneğidir, içerik şablonu değildir.** Konuya özel, tanınabilir en az birkaç nesne ve anlamlı eylem çiz: yanardağda dağ/kül/orman, arıda kanat/gövde/çiçek, uzayda gezegen/yörünge/uydu. Pil anlatımına kamera, tarihe dosya/kutu, arıya üçgen koyma. Soyut nokta-ok görseline düşme. Katman hareketi olayın neden-sonucunu göstersin. Art arda aynı çekimin sürdüğü sahnelerde aynı prompt'u aynen kullan; bu, aynı görseli yeniden üretmeden kullanır. Yeni bakış veya yeni olayda prompt değişir. Fotoğrafları gerçek arşiv kaydı gibi anlatma; kaynak ve canlandırma bilgisi açıklamada tutulur.

Bir plan `support` alanı boşken de geçerlidir: sistem onu kendisi doldurur. Denetçi ve onarım prompt, konu, çizim ve hareketin birbirine uyduğunu denetler; sağlam planları korur. Yalnız genel bir konu adı, dekor ikonu veya eski stage tek başına yeni sahnenin görsel planı yerine geçmez.

Görsel anlattığın ilişkiyi açıklasın: ne nereye giriyor, neyin dışında kalıyor, ne değişiyor, hangi adım neden geliyor? Sıradan bir ikon konu etiketi olabilir ama kanıt yerine geçmez. Önemli mekanizma için `support` planla; her sahneye dekor koyma kotası yoktur. Ses kapalıyken başlık ve görünür etiketler ana düşünceyi taşımalı; cevabı küçücük yazıya saklama. Altyazı ve ana metin mobil arayüzün açık bıraktığı bölgede okunur kalmalı.

Sahne `support`: `{kind, model?, title?, labels?, src?, query?, art?, alt, credit?, at_word?, reveal_word?}`. `kind`: `diagram`, `image`, `video`, `catalog`, `animation`. Yeni planlı sahnede support alanını sistem doldurur. `diagram` için model şu ilişkilerden biri:

- `journey`: başlangıç → aşamalar → hedef;
- `boundary`: sınırın içi/dışı, dahil olan/olmayan;
- `expansion`: ana düğümden açılan bağlam/parçalar;
- `flow`: neden, işlem ve sonuç yönü;
- `comparison`: aynı ölçüte göre iki taraf;
- `cycle`: geri besleme ve tekrar eden süreç.

`alt` her türde dolu, açıklayıcı Türkçe cümledir. `title` kısa isim, `labels` kısa görünür metinler listesidir. İllüstrasyon veya canlandırmayı gerçek ürün ekranı gibi sunma. Türünü medya metadata ve post.description içinde belirt. “Açıklayıcı model”, “Görsel örnek” gibi teknik etiketleri ekrana veya konuşmaya yazma. Diyagramın sayısal ölçülerine uydurma yüzdeler ekleme; yalnız kaynakta/metinde verilen veriyi kullan.

Gerçek image/video için önce projede mevcut ve konuyla ilgili dosyayı kontrol et. `src`, `assets/` altında var olan yerel dosyanın göreli yolu olmalı. URL, mutlak yol, `..`, var olmayan dosya veya gizli dosya yazma; render ağdan dosya çekmez. Kaynağın adı/atıf koşulu biliniyorsa `credit` alanına okunabilir kaynak bilgisi koy; kaynak uydurma. Uygun gerçek dosya yoksa visual_plan ile konuya özel görsel ve animasyon hazırla. Nokta/ok şeması veya aynı dosya-kutu görseli otomatik yedek çözüm değildir. Ürünün gerçek davranışını kanıtlamak için hayali terminal ekranı/sonuç tablosu üretme. Bir örnek modeli, doküman bilgisi veya gerçek kayıt olduğuna göre açıkça adlandır. Mevcut `bg` ikon alanı ayrı kalır ve tek başına açıklayıcı destek sayılmaz.

`at_word` görselin gelişini, `reveal_word` cevabın açılmasını görünen konuşma kelimesine bağlar. İkisi de sahne içinde 1 tabanlı tam sayıdır. Ses etiketleri sayılmaz; rakam veya API gibi tek görünen token bir kelimedir. Noktalama kelimeye bitişir: “Bir — soru” yazma, “Bir soru.” yaz. Açık kelime bağları tercih et; alan yoksa görsel sahne başından hemen sonra, cevap kısa bir gecikmeyle açılır. Gösterilecek cevabı önce sorma, sonra uygun kelimede aç. Metin değişince bu numaraları tekrar hesapla; değişmeyen görselin anlamını koru.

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
- `at_word`, `reveal_word`: isteğe bağlı 1 tabanlı görünen konuşma kelimesi; ses etiketleri sayılmaz. `reveal_word` cevabı eylemden önce açmasın. `caption`: isteğe bağlı kısa görünür açıklama; kanıt olmayan sahnede “Açıklayıcı model” denebilir.

Örnek devamlılık: `desk/file/inspect/curious/medium` → aynı `desk/file/try/thinking/close` → aynı `desk/file/resolve/pleased/medium`. Kömür dosyaya bakar, hamleyi dener, sonucu görünür kılar. Bu bir ürün testi kanıtı değil, nesneyle açıklayıcı anlatımdır. Gerçek ekran gerekirse yalnız var olan yerel image/video kullan. Destek görselini stage'nin üstüne ikinci kez yığma; ana mekanizmayı en açık göstereni seç. Elindeki nesneler konuyu anlatmıyorsa ilgisiz nesne eklemek yerine etiketli diyagram kullan.

Denetçi stage'yi olayın devamı, başlık okunurluğu ve kelime bağlantılarıyla birlikte kontrol eder; sağlam sahneleri korur. Onarım yalnız hatalı stage alanlarını düzeltir, eski taslağa sırf eksik diye sahne eklemez. Konuşma değişirse `emphasis`, `pause_after`, `support.at_word/reveal_word` ve `stage.at_word/reveal_word` bağlarını yeni kelimelere göre hesapla. Seçili hook ile ilk sahnenin text/say/head alanlarını eşitle ve eski `voice_take` seçimini kaldır.

Kömür artık tam gövdelidir: küçük kolları ve ayakları vardır. `goster` patisini açıklamaya uzatır; `sor` kollarını hafif açar, `gec` kısa bir adım hareketi verir. Bu jestleri mevcut blocking alanıyla seç; yeni rastgele animasyon veya sürekli kol sallama isteme.

## Görsel anlatımın yeni varsayılanı

Her önemli olay sahnesinde izleyicinin gördüğü şeyi önce somut adlandır: kişi, kamera, film makarası, çanta, yanardağ, yaklaşan kül bulutu gibi. Ses ile kadrajdaki nesne/eylem eşleşsin. Anlatım "filmi çantaya koydu" diyorsa iki nokta ve kesik çizgi yerine film ve çantayı göster. Konuya özel canlandırma, gerçek video veya gerçekçi görsel birincil tercihtir. `diagram` yalnız kullanıcı gerçekten şema/grafik istiyorsa veya nicel ilişki bunu gerektiriyorsa seçilir; dekoratif ikon kanıt değildir.

Yerel image/video için `presentation:"scene"` geniş görsel alanını açar. Örnek: `support:{"kind":"image","src":"assets/support/<mevcut-dosya>.jpg","presentation":"scene","alt":"Eller film makarasını çantaya yerleştiriyor","credit":"...","source":"...","license":"...","at_word":1}`. Hayali dosya yolu yazma. Aynı sahnede stage ve support birbirini örtmesin; gerçek fotoğraf/video destekleniyorsa stage yerine anlamlı blocking kullan.

"Bu açıklayıcı modele bakalım", "şimdi bir model görüyoruz" gibi ara açıklamaları konuşmadan çıkar; doğrudan olayı anlat. Başlıklarda, support.title ve stage.caption içinde teknik üretim etiketleri yoktur. Arşiv görüntüsünün kime/neye ait olduğu ve canlandırmanın gerçek kayıt olmadığı post.description ve kaynak metadata alanlarında doğru belirtilir. Başkasının patlama görüntüsünü Landsburg'un kurtulan fotoğrafı diye gösterme. Gerçek görüntü ile canlandırmayı bağlamında eşleştir.
