# Faz 1 Tasarımı — Genel Reels Anlatımı, Güçlü Fikir/Hook Motoru, Kaynak Paketleyici ve Mimikli Kömür

Tarih: 2026-11-29  
Kapsam: Faz 1 / 3 (Faz 2: Saf Gemini görsel üretim + paralellik + stil tutarlılığı + özel kapak; Faz 3: Edge TTS taslak prova + çoklu taslak/kuyruk + YouTube geri besleme + temizlik/deploy).

## Amaç ve yön
- **Sadece Claude Code değil, genel yüksek-tutmalı (high-retention) Reels/Shorts anlatımı:** Bilim, tarih, psikoloji, doğa, teknoloji, mühendislik ve günlük hayatın gözden kaçan gerçek hikâyeleri.
- **Popüler/klişe olmayan ilgi çekici fikirler ve güçlü hook'lar:** "Herkesin bildiği popüler başlıklar" yerine tek bir somut nesne, karar, çelişki veya görünmeyen mekanizma etrafında kurulan şaşırtıcı fikirler; Veritasium/Johnny Harris/Cleo Abram çizgisinde paradoks, somut anomali ve yüksek bilgi yoğunluklu mikro-belgesel anlatımı.
- **Gerçek kaynak paketleyici:** Kullanıcının verdiği kamuya açık HTTPS/Wikipedia makalesini SSRF-güvenli biçimde okuyup düz metin özetine dönüştürerek Gemini yazarına doğrulanmış olgu girdisi sağlamak.
- **Mimikli, canlı ve daha aktif Kömür:** Mevcut SVG rig'inin (`#komur-upper`, `#komur-head`, `#leg-left`, `#leg-right`, aksesuar bağlantıları ve dudak senkronu `#mouth`) tüm sözleşmelerini koruyarak:
  - Ayrı sol/sağ kulak (`#ear-left`, `#ear-right`)
  - İfade kaşları (`#brow-left`, `#brow-right`)
  - İfade üst/alt göz kapakları (`#expr-lid-l`, `#expr-lid-r`, `#cheek-l`, `#cheek-r`) — göz kırpma `.lid` katmanıyla çakışmadan
  - Göz bebeği genişleme/daralma (`#pupil-l`, `#pupil-r`)
  - Çoklu ağız ifadesi (`#mouth-smile`, `#mouth-serious`, `#mouth-oh`) + bıyık seğirmesi (`#whiskers-l`, `#whiskers-r`) + canlı kuyruk (`#tail`)
  - Her sahnenin `tone`, `blocking`, `emphasis`, `at_word` ve `reveal_word` zamanlarına bağlı deterministik, sonlu ve seek-safe mimik animasyonları (`blocking.expression_animation`).

## Yaklaşımlar ve seçim
1. **Sadece prompt değişikliği** — Kömür mimik yapaylığını ve doğrulanmamış kaynak sorununu çözmez.
2. **Sıfırdan yeni SVG / yeni şema** — Mevcut 988 testi, 29 dünya aksesuarını ve eski taslakları kırar.
3. **Seçilen yaklaşım (Geriye dönük uyumlu zenginleştirme):** Mevcut şema, aksesuar bağlantıları ve test değişmezlerini koruyarak anlatım rehberi + fikir motoru + güvenli kaynak çekici (`source_fetch.py`) + katmanlı Kömür mimik rig'i eklenir.

## Dokunulacak modüller
- `app/prompts/writer.txt`, `app/prompts/auditor.txt`, `app/prompts/ideas.txt`, `app/prompts/story-guide.md`, `app/prompts/story-examples.json`, `storytelling.py`
- `source_fetch.py` (yeni — SSRF korumalı kamuya açık HTTPS/Wikipedia metin paketleyici), `app/server.py`, `app/static/index.html`, `app/static/workflow.js`, `app/ideas.py`
- `build.py` (mimikli `KOMUR_SVG` + `komur_js` mimik çağrısı), `blocking.py` (`expression_animation` + `rest_animation` sıfırlaması), `direction.py` (`reset_animation` sıfırlaması + sahne duygu eşlemesi)
- Yeni birim ve entegrasyon testleri + HyperFrames `npm run check` ve kare (`snapshot`) görsel doğrulaması.
