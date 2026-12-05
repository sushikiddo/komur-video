# Sinema parça 5: vurucu cümleler ve dönüm noktasında ikinci resim

Tarih: 2026-12-05. Önceki parçalar: `2026-12-05-sinema-parca1-design.md`. Parça 2–4 (büyük altyazı, Kömür tepkisi, zincir/rakam) uygulandı.

## Amaç ve neden
Videolar daha çok tutsun. Parça 1–4 görünümü değiştirdi; parça 5 iki şeyi tamamlar: (a) konuşma daha kısa, vurucu cümlelerle ilerlesin, (b) videonun dönüm noktasında tek resmin yerine iki ayrı resim kesilsin ("önce / sonra" hissi).

## Kısıt: görsel kotası
Gemini görsel üretiminin ayrı bir kotası var (429 `ResourceExhausted`, birkaç saatte sıfırlanır; kullanım ekranında görünmez). Bu yüzden ikinci resim **videoda en çok 1 tane** olur. Ek resim üretilemezse sahne tek resimle (parça 1 kadrajları) çıkar, hata vermez.

## Kapsam dışı
Yeni harita bloğu, kotadan bağımsız üretim yolu, eski videoların yeniden işlenmesi, Gemini model ayarları.

## Tasarım

### A. Vurucu cümleler (yalnız metin kuralı ve denetim)
- `app/prompts/story-guide.md`: konuşma cümleleri ortalama en çok 10 kelime; hiçbiri 16 kelimeyi aşmasın; her sahnenin en az bir kısa (en çok 5 kelime) cümlesi olsun. Uzun açıklama, ikiye bölünen iki kısa cümleye dönüşsün.
- `check_scenes.py`: cümle 16 kelimeyi aşarsa UYARI (HATA değil; eski taslaklar çalışmaya devam eder). Onarım istemi uyarıyı zaten görür.
- Sayma sözcükleri ve klişe kuralları aynı kalır.

### B. İkinci resim
- `visual_plan` isteğe bağlı `second_prompt` alır (10–1600 karakter, aynı olayın **sonraki** anı; yalnız `layout: "sinema"` sahnesinde geçerli).
- `visuals.prepare` ikinci resmi aynı önbellek ve `generation_key` düzeniyle üretir (`second_key`); kota dolarsa `ImageQuotaError` yakalanır, sahne tek resimle kalır ve günlüğe nedeni yazılır.
- `support` yeni alan `second_src` taşır. `layouts.auto_shots` ikinci resim varsa kadrajların ikinci yarısını ona atar (kesme noktası sahnenin ortası; `shots[].image: 2` ile elle de verilebilir).
- `supporting.py`: ikinci resim aynı tam ekran çerçevede üst üste durur, kesme anında görünür olur (sert kesme, parça 1 ile aynı).
- `check_scenes.py`: `second_prompt` sinema dışında HATA; videoda birden fazla `second_prompt` HATA (kota bütçesi).
- Yazar istemi: ikinci resmi yalnız dönüm noktası sinema sahnesine yaz.

## Yaklaşımlar
1. **Seçilen:** yukarıdaki; mevcut `visual_plan`/`support`/`shots` sözleşmesini genişletir, geri uyumlu.
2. Sahne başına her zaman 2–3 resim: en sinematik ama kotayı 2–3 katlar, bugünkü kota sorununu büyütür. Reddedildi.
3. Resim yerine kadraj kesmeleriyle yetinmek: parça 1'de zaten var, "önce/sonra" etkisini vermez.

## Doğrulama
- Birim testleri: `second_prompt` doğrulaması, kota dolunca tek resim yedeği, `auto_shots` ikinci resim ayrımı, cümle uzunluğu uyarısı, `second_prompt` olmayan sahnenin çıktısının değişmemesi (golden).
- Sessiz prova: ikinci resim önbellekteki bir görselle sahte beslenir, kesme karesine bakılır; gerçek üretim kota açılınca bir kez denenir.

## Açık nokta
İlk kesme noktasının sahnenin tam ortası olması yeterli mi, yoksa metindeki dönüş kelimesine (`reveal_word`) bağlanmalı mı? Bağlamak daha doğal; ilk sürümde ortada tutup provada bakacağım.
