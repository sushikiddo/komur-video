# Hikâyeli Kömür örneği — 28 Kasım 2026

Gemini'nin gerçek yazar/denetçi akışı yeni rehberle çalıştırıldı. Üç hook, altı sahne, story/beat/support/blocking alanları üretildi; sonuç ready, errors=[], warnings=[]. Model kimlikleri değiştirilmedi. Örnek, bu taslağın konuşma dili ve bilimsel sınırlar açısından editoryal olarak düzeltilmiş halidir. Kalıcı rehber model ağırlığı eğitimi değildir.

41,7 saniyelik örnek aynı roket sorusunu sürdürür; görüş sınırı modelini açıklar ve açılışa döner. Müze dünyası, yerel katalog roketi ve etiketli açıklayıcı diyagramlar kullanılır. Kömür tam gövdelidir; kol/pati jestleri ve ayakları vardır. Görsel, altyazı ve karakter ayrı alanlarda tutulur. Eski düzenlerde SVG'nin eski dış boy oranı korunarak tam gövde eski yerleşime sığdırılır.

569 test geçti. Editörde hook seçimi, 29 dünya, görsel yükleme/kredi, kayıt, ölçüm girişi ve final ses önizlemesi tarayıcıda doğrulandı; konsol hatası yok. Bağımsız incelemedeki eski/yeni sahne arası y sıfırlaması, dosya türü algılama ve timed video nesting düzeltildi. Gerçek H.264 test klibiyle HyperFrames kontrolü tüm kategorilerde sıfır hata verdi.

HyperFrames 0.9.104 örnek kontrolü: lint/runtime/layout/contrast/craft/audio sıfır hata. Kontrast ve güvenli başlık alanları düzeltildi; 5/23/30/39/41,45 saniye kareleri ve hareket yolları incelendi. Tutulan uyarılar: mevcut tek dosyalı kompozisyonun Studio düzenleme yapısı, müze dekorunun sağ kenarda bilinçli kırpılması, konuşmayla eşleşen “Ama bu sınır,” altyazısının 0,97 saniyelik kısa görünmesi. Bu son kısa altyazı, önerilen okuma eşiğinin biraz altında; sesle eşzamanlı kalması tercih edildi.

Ses gerçek ElevenLabs kaydıdır. Hizalama/sessizlik ve ses varlığı teknik olarak kontrol edildi; insan kulağıyla doğallık değerlendirmesi yapılmadı. Instagram referansı da yalnız gerçekten incelenen kareler ve açıklama üzerinden değerlendirildi; sesi dinlenmiş gibi yorumlanmadı.

En zayıf sahne, “duvarın arkasında ne var?” varsayımını genel karşılaştırma modeliyle gösteren ikinci sahne. Konuya özel çizilmiş bir duvar/ufuk kesiti bunu daha somut anlatabilir. Mevcut örnekte bu açıkça açıklayıcı model olarak etiketlidir; gerçek gözlem/deney diye sunulmaz.

Son kullanıcı isteği: dünya seçimine 135×240 resim önizlemesi eklendi. Gerçek kompozisyonlardan oluşturulan 29 WebP toplam 299.420 bayt; çevrimdışı paketlenir. Sunucu/varlık testlerinin 10’u geçti, 29 dosya tarayıcıdan HTTP 200 ile okundu, Sera/Neon/Yağmur seçimi sırasında resim/alt metin güncellendi. Eksik resim geri dönüşü ve yol kaçışı kontrol edildi. Tarayıcıdaki tek 404 favicon isteğidir.
