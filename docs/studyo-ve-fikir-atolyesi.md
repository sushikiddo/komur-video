# Sade stüdyo ve Fikir bul

29 Kasım 2026. Kullanıcı daha anlaşılır stüdyo akışını ve Gemini ile fikir keşfini birlikte uygulamayı onayladı; yeni sürümü bu işlemden sonra kendisi deneyecek.

## Kullanım

1. **Fikir:** Kendi konunu yaz veya **Fikir bul** ile konu ve anlatım yönü seçerek beş öneri iste. Kartın özeti, merak sorusu, açılışı ve görsel yaklaşımı birlikte görünür. Benzer fikir veya başka açı istenebilir. Kaydettiğin fikirler tekrar açıldığında ve taşınabilir yedekte korunur.
2. **Hikâye:** Metni düzenle; Gemini'den cümleyi doğallaştırma, ilk açılışı güçlendirme veya görsel önerisi iste. Öneri önce karşılaştırılır; **Öneriyi uygula** ile taslağa alınır. Hikâye değişmişse eski öneri uygulanmaz. Başka düzenleme yapılmamışsa öneri geri alınabilir.
3. **Görünüm ve ses:** Dünya ve anlatım yönünü seç. **Sessiz provayı hazırla** ses kredisi kullanmaz. Ses dinleme bölümü aynı ana adımın altındadır; yeni kayıt üretimi ayrıca işaretlidir.
4. **Hazır video:** Çıktıyı, kapağı, açıklamayı ve etiketleri kontrol et; sonra üret. Uygun ses önbelleği varsa kullanılır. Yeni okuma gerekebileceği üretim düğmesi/hint ve ses bölümünde açıklanır.

Konuşmadaki kelimeye tıklayarak görselin gelmesini, cevabın/ayrıntının açılmasını, nesne temasını, yazı vurgusunu veya doğal duraklama bağını seçebilirsin. Nesne teması seçeneği yalnız stage kullanan sahnede görünür. Yazı vurgusu doğrudan ses perdesi komutu değildir. Ayrıntılı sahne, karakter, arşiv, kaynak ve ölçüm ayarları açılır bölümlerde korunur.

## Sahiplik ve değişmezler

- `app/ideas.py`: kart sözleşmesi, kaynak güvenliği, favori deposu, model işi ve uygulanmamış sahne önerileri. Yalnız mevcut yazar `gemini-4-hydrogen-medium` kullanılır; ana senaryo denetçisi ve Alp hattı değişmez.
- `app/static/workflow.js`: dört adım, fikir kartları, öneri karşılaştırması, eski öneri koruması ve kelime seçimleri. Ana `studio.js`/`release.js` girişleri korunur.
- Her model işi UUID adlı ayrı `.build/studio-assistant/` klasöründe çalışır; gerçek `app/draft` dosyasını yazmaz. Mevcut üretim kilitleri aynı anda kaydetme/yazma/render ile çakışmayı önler.
- `.studio/ideas.json`: beş son kart ve en fazla yüz favori; atomik yazılır. Bozuk kayıt sessizce ezilmez. Şema doğrulaması disk okumaları ile ZIP içe aktarma/geri yüklemede ortaktır.
- Kaynaklar yalnız herkese açık HTTPS bağlantılarıdır. Yerel ağ, kullanıcı/parola, ters eğik çizgi ve sayısal/kaçışlı host geçişleri reddedilir. Sunucu bağlantıları indirmez; modelin kaynak önerisi doğrulanmış kaynak değildir. URL/tarih veya trend bilgisi uydurulması istenmez; emin değilse kaynak listesi boş kalır.
- Fikir seçimi yalnız fikir alanını doldurur; kartın kaynak önerileri de metne taşınır. Var olan taslak silinmez. Yeni hikâye üretmek ayrıca **Hikâyeyi yaz** işlemini gerektirir.
- Gemini önerisi otomatik uygulanmaz veya ses üretmez. Uygulama, özgün sahne ve tam istek bağlamı değişmediyse yapılır. İlk sahne başlığı/metni seçili hook ile eşitlenir. Konuşma değiştiyse eski kelime bağları ve seçili ses kaydı geçersizleşir; ses önbelleği silinmez.
- Gerçekçi yeni görsel önerisi sessiz provada kendi planındaki animasyonla gösterilir. Bu adımda görüntü veya ses servisi çağrılmaz. Gerçekçi görüntü üretim sırasında hazırlanır. Kullanıcının elle seçtiği medya korunur.
- Taşınabilir yedek favorileri ve yeni istemlerin kaynak kopyalarını içerir. Yüklenen kaynak kodu restore sırasında kurulmaz/çalıştırılmaz.

## Doğrulama

- Tam test paketi: **988 geçti, 3 atlandı**. Son favori-yedek ve sessiz prova entegrasyonu ayrıca ilgili paketlerde **114 geçti, 1 atlandı**. Beklenen tek uyarı yinelenen ZIP girdisi testidir. Gizli anahtar taramasında bulgu yoktur.
- Gerçek Gemini yazarına yalnız genel bilim isteği gönderildi; beş kart üretilip şemadan geçti. Özel senaryo/rehber/geçmiş aktarılmadı. Model kesin bilmediği kaynakları eklemedi (sıfır kaynak); bütün kartlar doğrulanmamış işaretli kaldı. TTS ve medya üretimi çağrılmadı.
- Ayrı yerel tarayıcı ortamında test yanıtlarıyla favori, kaynakların fikir alanına taşınması, öneriyi inceleme/uygulama/geri alma, eski öneriyi engelleme, hook eşleme, kelime bağı, kaydetme, yeni görsel planının sessiz animasyon provası ve ton tercihi kontrol edildi. Bu deneme gerçek Gemini çıktısı gibi sunulmaz.
- Tarayıcıda masaüstü 1440×900 ve 1440×1000, telefon 390×844 ve 375×812, yatay telefon 844×390 incelendi; yatay taşma yok. Dört ana adım ve ses alt adımı, sekmelerde Home/End/ok tuşları ve görünür odak doğrulandı. Konsolda hata/uyarı yok. Masaüstünde prova düğmesi, çerçeve ve oynatma kontrolleri alt çubuğun üstünde kalır.

Sesli üretim veya yeni sesin dinlenmesi bu stüdyo kabulünün parçası değildir. Modelin verdiği bilgi ve önerilen kaynaklar bağımsız olgu kontrolü yerine geçmez. Kullanıcının gerçek kullanım değerlendirmesi henüz alınmadı.
