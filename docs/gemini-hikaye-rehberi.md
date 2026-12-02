# Gemini için kalıcı hikâye rehberi

Gemini'nin her senaryo işinde aynı kuralları kullanması için proje içinde iki kalıcı kaynak bulunur:

- `app/prompts/story-guide.md`: tek ana fikir, karşılanan vaat, üç açılış alternatifi, dört seri, kanıt, açıklayıcı görsel ve Kömür'ün anlamlı hareketi.
- `app/prompts/story-examples.json`: somut kötü/iyi örnekler ve düzeltmenin gerekçesi.

`storytelling.training_context()` bu iki dosyayı her çağrıda UTF-8 olarak okur ve içeriklerini tek metinde birleştirir. Dosyalar değişince sonraki yazımda yeni kurallar kullanılır. Yazar, denetçi ve onarım şablonlarındaki `{storyguide}` alanına bu metin konur. Bu yöntem kalıcı proje talimatı ve örneklerle yönlendirmedir; model ağırlıklarını değiştiren fine-tuning değildir. Yazar `gemini-4-hydrogen-medium`, denetçi `gemini-4-neon-medium` olarak kalır.

## Yeni taslağın hikâye alanları

`story` içindeki `series` şu kimliklerden biridir: `deniyor`, `dogru-sanilan`, `bir-soru`, `nerede-hata`. `takeaway` izleyicinin hatırlayacağı tek düşünceyi, `promise` açılışta açıklanacağı söylenen şeyi taşır; ikisi de en çok 240 karakterdir. `payoff_scene` mevcut bir sahne id'sidir. `beat` ilk sahnede `hook`, son sahnede `payoff` veya `callback` olur. Ara sahneler `question`, `tension`, `proof`, `reveal` ile yaptıkları işi belirtir.

`hooks` 2–3 alternatif içerir; yeni üretimde üçü istenir. Her alternatifte dolu `label`, `text` ve tam iki satırlık `head` bulunur. Sınırlar sırasıyla 60, 1000 ve satır başına 50 karakterdir. `hook_index` 0 tabanlı tam sayıdır; verilmezse 0 kabul edilir. Konuşmanın içine bütün alternatifler eklenmez.

`storytelling.validate(cfg)` iki liste döndürür: `(errors, warnings)`. Biçim hataları render öncesinde düzeltilebilir. Editoryal uyarılar eksik tahmin/gerilim veya görünür kanıtı işaret eder; başarı ya da doğallık puanı üretmez. `story`, `hooks` ve `beat` bulunmayan eski taslaklar kabul edilir. Hikâye alanları varsa bütünlüğü denetlenir. Sahne konuşması, destek görseli ve hareket sözleşmelerinin ayrıntılı doğrulaması ilgili modüllerin sorumluluğudur.

## Açılış seçimi

`storytelling.choose_hook(cfg, index)` taslağın derin kopyasını döndürür. İlk sahnenin `text`, `say` ve `head` alanlarını seçili alternatife göre değiştirir. İlk sahnedeki eski `emphasis` ve `pause_after` işaretlerini ve kökteki `voice_take` seçimini kaldırır. Sonraki sahneler, telaffuz sözlüğü ve diğer alanlar korunur.

İlk sahnenin `support.at_word` ve `support.reveal_word` tam sayı bağlantıları yeni metindeki görünen kelime sayısına sınırlandırılır; ses etiketleri sayılmaz. Bu işlem taşmayı engeller. Yeni açılışta görselin hangi kelimeyi anlattığı editörde gözden geçirilebilir. Geçerli aralıkta kalan bağlantılar ve destek görselinin içeriği korunur.

## Rehberi geliştirmek

Gerçek bir kayıt/ölçüm olmadan kişisel deneyim, terminal sonucu, hız veya viral olma iddiası eklenmez. Gerçek yerel görsel yoksa “Açıklayıcı model” etiketi olan diyagram kullanılır. Kömür soru sorarken, görseli gösterirken ve sonuca tepki verirken anlamlı hareket eder; yazı ve kanıtı kapatmaz.

Yeni bir editoryal ders öğrenildiğinde rehbere kuralı, örnek dosyasına kötü cümleyi, gerekçesini ve iyi karşılığını ekle. Yerel izlenme verisi varsa yalnız aynı platform/test grubunu karşılaştır; verisiz kazanan seçme. Ölçüm özeti bir yazım girdisidir, otomatik model eğitimi değildir.

Yerel sözleşme kontrolü:

```powershell
python -m pytest tests/test_storytelling.py -q -p no:cacheprovider --basetemp=.test-story-agent
```
