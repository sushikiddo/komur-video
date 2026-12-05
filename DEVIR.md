# Devir notu (2026-12-05)

Yeni oturum önce `CLAUDE.md`, `docs/proje-hafizasi.md` ve bu dosyayı okusun. Kullanıcıya "hünkarım" denir, Türkçe yanıt verilir.

## Amaç
Kullanıcının hedefi: videolar tutsun ve üretim büyük ölçüde otomatik olsun. Site açılınca her şey basitçe kontrol edilebilsin; önemsiz işleri Gemini kendisi halletsin. Yapay zekânın gücü süslü site tasarımına değil, video kalitesine ve otomasyona harcansın.

## Bitenler (bu oturum, commit edildi)
- **Fikir bul çalışmıyordu:** Gemini runner, silinen `~/.claude/skills/gemini-delegate` klasöründeydi. Artık `tools/gemini-run.ps1` ve `tools/gemini-run.py` (`app/procs.py`).
- **Fikir bul eski fikirleri tekrar getiriyordu:** Artık tüm videolar, siteden üretilen bölümler, açık taslak ve daha önce gösterilen fikirler (`ideas.json` → `seen`) dikkate alınıyor (`app/ideas.py`).
- **Arayüz ilk sadeleştirme:** İkincil paneller "Ayarlar ve araçlar" çekmecesinde, "Gelişmiş" bölümlerinde. Kullanıcı bunun istediği sadeleştirme OLMADIĞINI söyledi; asıl istek aşağıdaki 2. iş.
- 1049 test geçti, 5 atlandı.

## Kalanlar (bu sırayla, birini bitirmeden ötekine geçme)
1. **Video kalitesi: A yolu "tam ekran sinematik" (kullanıcı seçti).** Kareleri incelenen son iki videonun (20, 21) teşhisi:
   - Görsel küçük bir kartta (ekranın ~1/4'ü); ekranın yarısı boş.
   - Aynı durgun resim 8–10 sn kalıyor; hareket yok.
   - Kömür sabit bir çıkartma gibi; aynı köşe, aynı poz, olaya tepki yok.
   - Altyazı küçük ve görselin altında; ortada büyük, kelime kelime vurgulu altyazı yok.
   - Grafik/animasyonlu anlatım yok (ör. "ilaç → sivrisinek → kertenkele → kedi → sıçan" zinciri canlandırılabilirdi).
   A yolu: tam ekran görsel + sürekli yavaş yakınlaşma/kayma; sahne başına 2–3 görsel, 2–3 sn'de kesme; ortada büyük kelime kelime altyazı; Kömür olaya göre ifade/poz, görsele bakma/işaret; Gemini'nin zincir/sayı/harita/karşılaştırma anlarında hazır grafik animasyonu seçmesi; anlatımın daha kısa ve vurucu cümlelere sıkılaşması. Parça parça uygulanır, her parça örnek bir videoyla (sessiz prova, ses kredisi harcamadan) kullanıcıya gösterilir. İlgili kod: `build.py` (motor), `layouts.py`, `blocking.py`, `direction.py`, `bgart.py`, `visuals.py`, `captions.py`, `app/prompts/story-guide.md`. HyperFrames registry'de hazır blok ve geçişler var (`/hyperframes-registry`).
   Süreç: brainstorming → kısa tasarım belgesi (`docs/superpowers/specs/`) → kullanıcı onayı → plan → uygulama.
   **Durum 2026-12-05: A yolunun 5 parçası kodlandı ve commit edildi (`70da8db`…`df3ba9d`, 1129 test).** `layout: "sinema"` (tam ekran, kadraj kesmeleri, ortada büyük altyazı, Kömür tepkisi, görsel yoksa normal düzene düşer), `visual: "chain"` / `"number"`, dikey görsel istemi, ikinci resim (`visual_plan.second_prompt`), uzun cümle UYARISI. Kalan: Gemini görsel kotası dolu olduğu için gerçek görselli bir senaryoda sinemanın seçilmesi ve ikinci resim doğrulanmadı; sesli tam render hiç denenmedi. Kota açılınca bir fikirle senaryo üret, sinema/ikinci resim/zincir kullanımına bak, sonra sesli render.
   **2026-12-05 Krakatoa denemesi (`92b89d7`):** arşiv görseli kancada çalıştı; diğer 2 sinema sahnesine arşiv bulunamadı (kota dolu, zayıf SVG'ye düştü). Zincir/rakam kartı gizlenme, Kömür'ün karta binmesi, `ust` kenar taşması, sayacın seek'te 0 kalması ve beyaz rakam düzeltildi. Kalan: kamu malı fotoğrafı bol konuyla (Titanik/Apollo 11) yeni deneme, sonra sesli render. Not: kod değişince `app.server` yeniden başlatılmalı; `.build/visual-previews/<anahtar>` önbelleği silinmeden prova yenilenmez.
2. **Basit kontrol ekranı ve otomasyon:**
   - Tek "Video yap" akışı: fikir → Gemini hikâyeyi yazıp denetler ve kendi onarır → ücretsiz sessiz prova → **onay durağı** (ses kredisi harcanmadan önce; kullanıcı aksini söylemedi) → ses, render, kapak otomatik → izle ve paylaş.
   - Ekranda yalnız: şu anki aşama, Gemini'nin kendiliğinden düzelttikleri listesi, bir sonraki büyük düğme. Ayrıntılı düzenleme "Düzenle" arkasında kalır.
   - **Paylaşım butonu (kullanıcı onayladı):** YouTube'a gerçek API (`youtube.upload`, mevcut `app/youtube_analytics.py` OAuth akışına ek, kullanıcı bir kez yeniden izin verir; denetimsiz projede yüklemeler özel kalabilir). TikTok ve Instagram yarı otomatik: açıklamayı ve etiketleri panoya kopyala, video klasörünü aç, platformun yükleme sayfasını aç. Yayın yalnız kullanıcı butona basıp onaylayınca olur; test için hiçbir şey yayınlanmaz. Token git dışı yerel dosyada, sohbete yazılmaz.
3. **Yeni renk paleti:** Sade ve göze hoş. 2. iş arayüzü zaten yeniden kuracağı için en sona bırakıldı.

## Çalışma kuralları
- Ajan dağılımı (`~/.claude/CLAUDE.md`): planlama, denetim ve son kontrol Claude'da. Büyük kod Gemini 4 Neon'da (`agy`). Codex ikinci seçenek ya da denetçi. Okuma işi haiku/Hydrogen'de.
- Proje kökünde `.env` var; dış ajana kök verilmez. Dış ajan için `git worktree add ../komur-video-<iş> HEAD` açılır, iş denetlenip buraya alınır, worktree silinir.
- Kullanıcı kimin ne yaptığını terminalden izlemek istiyor: bir terminal sekmesinde adım günlüğü, çalışan `agy`/`codex` süreçleri ve worktree diff'i gösterilir.
- Sunucu: `python -m app.server` (http://127.0.0.1:8765). Python kodu değişince yeniden başlatılmalı.
- Commit/push yalnız kullanıcı isteyince.

## Bilinen
- Takipsiz `assets/support/*.json` ve `avenox-100-video.md` bu işle ilgili değil; dokunma.
