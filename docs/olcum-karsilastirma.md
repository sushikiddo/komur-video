# Yerel ölçüm ve açılış karşılaştırması

Verileri aynı platformdan, aynı zaman aralığından ve aynı izlenme tanımıyla alın.
`test_id` karşılaştırılan konuyu ve ölçüm dönemini tanımlar; `variant` açılış adıdır.
Farklı platformlar ayrı gruplarda kalır. Her kayıt ayrı ve çakışmayan bir ölçüm
örneklemi olmalı. Aynı yayının birikimli sayısını yenilerken eski kaydı kimliğiyle
güncelleyin; yeni satır eklemek izlenmeleri iki kez sayar. Ayrı bir dönem için
yeni test kimliği kullanın.

`views` zorunludur. `viewed_3s` ve `completions`, bu `views` içinden ilgili eşiğe
ulaşan izlenme sayılarıdır. Platform aynı tanımı sağlamıyorsa alanı boş bırakın.
Paylaşım ve kaydetme olay sayıları izlenme sayısını aşabilir. Bilinmeyen ölçümü
göndermeyin; sıfır, gözlenmiş sıfır anlamına gelir. Boş alanı `null` veya `""`
olarak göndermeyin. İlk saniyeler ve tamamlama oranında izlenmelerin tanımının
uyuşması kullanıcının sorumluluğundadır.

Oranlar, ilgili sayının girildiği satırların toplamı / yalnız bu satırların
izlenmeleri olarak hesaplanır. Dolayısıyla her oranın paydası farklı olabilir.
Özet hem paydayı hem ölçüm girilen kayıt sayısını verir; sıfır payda için oran
`None` olur. Eksik sayının toplamı `None`, girilmiş sıfırın toplamı `0` olur.

Ortalama izleme süresi, yalnız bu alanı sağlayan kayıtların izlenmeleriyle
ağırlıklandırılır. `watch_ratio`, hem ortalama hem video süresi girilen satırlarda
`avg_watch_seconds / duration_seconds` oranının izlenmeyle ağırlıklı ortalamasıdır.
Tekrar izleme nedeniyle 1'i aşabilir; gerçek tekrar izleme sayısı değildir.
Doğrudan tekrar izleme sayısı bu modülde toplanmaz; platform sağlamıyorsa türetilmez.
Bu gözlemler nedensellik, istatistiksel anlamlılık veya otomatik kazanan sağlamaz.

`engagement.py` arayüzü:

- `validate_record(record)` Türkçe hata listesini döndürür; boş liste geçerlidir.
- `save_record(path, record)` yeni kayda 32 karakter hex kimlik ve UTC tarih ekler.
  Mevcut bir `id` verilirse o satırın tamamını değiştirir; bulunmayan kimliği
  reddeder. Güncellemede tarihi korumak için tam mevcut kaydı gönderin.
- `read_records(path)` yoksa boş liste, varsa doğrulanmış kayıtları döndürür.
- `summarize(records)` platform/test/alternatif gruplarını döndürür; oranlar
  0–1 kesirleridir, paylaşım/kaydetme ve süre oranları 1'i aşabilir.
- `training_summary(records)` Gemini'ye veri olarak verilebilen olgusal metindir;
  boş girişte boş metin döner, en fazla 30 grubu aktarır ve fazlasını belirtir.

Kayıt alanları: `slug`, `platform` (`youtube|instagram|tiktok`), `test_id`,
`variant`, `views`; isteğe bağlı `id`, `recorded_at`, `viewed_3s`, `completions`,
`shares`, `saves`, `avg_watch_seconds`, `duration_seconds`. Slug/test kimliği
1–120 ASCII harf/rakam/tire/alt çizgi, alternatif adı 1–120 kontrol karaktersiz
karakterdir. Sayılar mantıksal değer olamaz; sayımlar 0–10¹² tam sayı, süreler
sonlu ve en fazla 604800 saniyedir. Video süresi sıfırdan büyük olmalıdır.
`recorded_at` saat dilimi içeren ISO tarih/saattir.

Özet anahtarları: `platform`, `test_id`, `variant`, `record_count`, `views`;
`viewed_3s`, `completions`, `shares`, `saves` toplamları; `viewed_3s`,
`completion`, `share`, `save` öneklerinin her biri için `_rate`, `_views`,
`_records`; `avg_watch_seconds`, `avg_watch_views`, `avg_watch_records`;
`watch_ratio`, `watch_ratio_views`, `watch_ratio_records`.

Sunucu hedef yolu sabit `.engagement/metrics.json` olarak belirler; kullanıcıdan
dosya yolu almaz. Mevcut uygulama iş kilidi içinde `save_record` çağrılır. Modül
ayrıca süreçler arası `.json.lock` dosyasını özel oluşturarak eşzamanlı yazmayı
reddeder; beklemez veya eski kilidi kendiliğinden silmez. Çökme sonrası kilit
kalırsa başka yazarın çalışmadığını doğrulamadan kaldırmayın. Dosya aynı dizinde
geçici dosyaya yazılır, diske aktarılır ve atomik değiştirilir. Bozuk dosya,
bilinmeyen güncelleme kimliği ve kilit çakışması `ValueError`; işletim sistemi
yazma/okuma sorunları `OSError` üretir. Bozuk kayıt sessizce sıfırlanmaz.
