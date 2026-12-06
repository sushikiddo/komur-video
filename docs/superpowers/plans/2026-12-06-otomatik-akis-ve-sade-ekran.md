# Otomatik akış ve sade ana ekran — uygulama planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Onur fikri seçince video ses onayına kadar sunucuda kendiliğinden ilerlesin, onaydan sonra render/kapak/açıklama bitsin; ana ekran Gece paletli "Üretim föyü" olsun.

**Architecture:** Yeni `app/auto.py` içinde `AutoFlow` durum makinesi; `Pipeline`'ın mevcut `_run_write` (yazım + denetim + onarım + `visuals.prepare` zaten içinde), `composition_preview.create` ve `_run_render` parçalarını sırayla çağırır, durumu `app/draft/auto.json`'a yazar. Sunucu üç yeni uç ve `/api/status` içinde `auto` alanı sunar. Ön yüz: `index.html`'e föy görünümü + yeni `app/static/auto.js`; eski stüdyo "Metni düzenle" arkasında kalır.

**Tech Stack:** Python 3 (stdlib `http.server`, `threading`), düz HTML/CSS/JS, pytest.

**Spec:** `docs/superpowers/specs/2026-12-06-otomatik-akis-ve-sade-ekran-design.md`

## Global Constraints

- Ses (ElevenLabs) Onur'un `approve-voice` çağrısı olmadan asla üretilmez.
- Denetimde HATA varsa akış sese geçmez (`blocked`).
- Tek kilit `pipeline.lock`; otomatik iş çalışırken elle uçlar mevcut "meşgul" yanıtını verir. Elle akış (`/api/write`, `/api/render`, …) davranışı değişmez.
- Render öncesi `procs.gemini_busy()` / `procs.restore_secrets()` korumaları `_run_render` içinde zaten var; atlanmaz.
- Gemini model ayarlarına dokunulmaz. `.env` içeriği hiçbir yere yazılmaz.
- Palet: zemin `#121214`, metin `#ecebe6`, ikincil `#8d8c86`, çizgi `#2a2a2e`, vurgu `#e9b949` (yalnız beklenen iş + birincil düğme), başarı `#7fb48f`. Emoji, gradyan, gölge yığını yok; başlık serif; sayılar `tabular-nums`; 44px dokunma hedefi, görünür odak halkası.
- Testler: `py -3 -m pytest -q` (Mac'te `uvx --with pillow --with numpy pytest -q`); tüm takım geçer.

## Review Focus

1. Sunucu `awaiting_voice` iken yeniden başlar → föy yine "ses onayı bekliyor" açılmalı, ses üretilmemeli (Task 2 testi `test_restore_awaiting_voice`).
2. Onur eski stüdyoda metni düzenler, föye döner → eski prova onaylanamamalı; akış provayı yeniler (Task 2 `test_stale_draft_rebuilds_preview`).
3. Onay anında taslakta HATA belirmiş → sese geçmemeli (Task 2 `test_approve_rechecks_errors`).
4. Kalan kredi tahmine yetmiyor → onay reddedilmeli; kredi okunamıyorsa onay açık + uyarı (Task 3 `test_approve_refused_when_quota_short`, `test_quota_unknown_allows`).
5. Otomatik iş sürerken elle `/api/write` → "meşgul" (Task 3 `test_manual_write_busy_during_auto`).

---

### Task 1: Görsel sonrası uyarıları yeniden hesapla (DEVIR açık nokta c)

**Files:**
- Modify: `app/pipeline.py` (`_run_write` sonu, ~783-795)
- Test: `tests/test_app_pipeline.py`

**Interfaces:** Produces: `_run_write` bittiğinde `_status['warnings']` görseller hazırlandıktan *sonraki* `_check` sonucunu + `visuals.prepare` uyarılarını içerir.

- [ ] **Step 1: Failing test** `test_warnings_recomputed_after_visuals`: `visuals.prepare`'ı monkeypatch'le sahneye `support.src` yazan ve `[]` dönen sahte yap; `_check`'i ilk çağrıda `{'errors':[],'warnings':['sinema düzeninin gerçek görseli yok']}`, ikincide `{'errors':[],'warnings':[]}` dönecek şekilde sahte yap; `sync=True` ile `_run_write` sonrası `assert 'sinema düzeninin gerçek görseli yok' not in pipe.status()['warnings']`.
- [ ] **Step 2:** Çalıştır, FAIL gör.
- [ ] **Step 3:** `visuals.prepare` + `draft_store.save` sonrasında `_check(draft_path, require_visual_plan=True)` yeniden çağır; `warnings = yeni_check['warnings'] + prepare_uyarıları`, `errors = yeni_check['errors']`.
- [ ] **Step 4:** Test ve tüm `tests/test_app_pipeline.py` PASS.
- [ ] **Step 5:** Commit `Taslak uyarıları görseller hazırlandıktan sonra yeniden hesaplanır`.

### Task 2: `AutoFlow` durum makinesi

**Files:**
- Create: `app/auto.py`
- Modify: `app/pipeline.py` (`__init__` içinde `self.auto = AutoFlow(self)`; `status()` çıktısına `'auto': self.auto.snapshot()`)
- Test: `tests/test_app_auto.py`; `tests/test_app_pipeline.py` içindeki `STATUS_KEYS` kümesine `'auto'` ekle.

**Interfaces:**
- Consumes: `Pipeline._run_write(idea)`, `Pipeline._check(path, require_visual_plan=True) -> {'errors','warnings'}`, `Pipeline._run_render()`, `Pipeline._status`, `Pipeline.lock`, `Pipeline.sync`, `Pipeline.draft_dir`, `composition_preview.create(cfg, root) -> {'ok', 'url', ...}`, `draft_store.remember`.
- Produces:
  - `STEPS = ('writing','preview','awaiting_voice','rendering','done')`; ek durumlar `'idle','blocked','error','cancelled'`.
  - `AutoFlow.start(idea: str) -> dict` (`{'ok':bool,'message':str}`; kilit doluysa `{'ok':False,'message':'meşgul'}`; boş fikir `ok:False`)
  - `AutoFlow.approve_voice(quota_remaining: int | None) -> dict`
  - `AutoFlow.cancel() -> dict`, `AutoFlow.retry() -> dict`
  - `AutoFlow.snapshot() -> dict` = `{'state','step','idea','history':[{'step','at','note'}],'preview_url','characters','message','stale':bool}`
  - `AutoFlow.restore() -> None` (`__init__`'te çağrılır)
- Kalıcılık: `draft_dir/'auto.json'` = snapshot + `draft_hash` (taslak `scenes.json` baytlarının sha256'sı, prova anındaki).

Davranış (her biri bir test):
- `writing`: `_run_write(idea)`; sonra `_status['errors']` boş değilse `blocked` (mesaj = ilk hata), `_status['state']=='error'` ise `error`; yoksa history notu: onarım/denetim özeti (`_status['changes']` varsa ilk 3'ü, yoksa "denetimden geçti") → `preview`.
- `preview`: `composition_preview.create(draft, root)`; `ok` değilse `error`; ok ise `preview_url`, `characters = len(build.voice_request(draft)['text'])`, `draft_hash` yaz → `awaiting_voice`.
- `awaiting_voice`: bekler. `snapshot()` taslak hash'i değişmişse `stale=True` döner; `approve_voice` stale iken provayı yeniden kurar (`preview` adımı) ve `{'ok':False,'message':'Metin değişmiş; prova yenileniyor.'}` döner.
- `approve_voice`: durum `awaiting_voice` değilse red; `_check` yeniden; HATA varsa `blocked`; `quota_remaining is not None and quota_remaining < characters` ise red, mesaj kalan/gereken sayılarıyla; yoksa `rendering` → `_run_render()` → `_status['state']` `done`→`done` (history'ye video yolu), `ready`+step `Durduruldu`→`cancelled`, diğer→`error`.
- `cancel`: `rendering`'de mevcut render iptal yolunu çağırır (sunucudaki render-iptal ucunun kullandığı fonksiyon); diğer adımlarda iptal bayrağı koyar, çalışan adım bitince akış `cancelled` olur (yazım çağrısı yarıda öldürülmez; `_run_write` zaten kendi sonunda `restore_secrets` yapar — kuran bunu doğrulasın, yapmıyorsa `finally` ile ekle). Taslak silinmez.
- `retry`: `blocked/error/cancelled`'dan; hata `writing`'deyse `start(idea)`, değilse son başarısız adımdan sürdür.
- `start` mevcut taslak varsa önce `draft_store.remember` ile yedekler.
- `restore`: auto.json yoksa `idle`; `awaiting_voice`/`done` aynen; `writing`/`preview`/`rendering` ise `error` + mesaj "Sunucu yeniden başladı, iş yarıda kaldı; yeniden dene."

- [ ] **Step 1: Failing tests** (`sync=True` pipeline, `_run_write`/`_run_render`/`composition_preview.create`/`_check` monkeypatch'li sahteler; sahte `_run_render` çağrıldığını sayaçla kaydeder):
  - `test_happy_path_stops_at_awaiting_voice`: `start('x')` → state `awaiting_voice`, render sayacı 0.
  - `test_errors_block_before_preview`: sahte yazım `errors=['HATA: x']` → `blocked`, preview çağrılmadı, render 0.
  - `test_approve_runs_render_and_done`: approve(None) → `done`, render 1.
  - `test_approve_rechecks_errors`: `awaiting_voice`'ta `_check` HATA döndürsün → approve → `blocked`, render 0.
  - `test_approve_refused_when_quota_short`: characters=1000, approve(500) → `ok False`, state hâlâ `awaiting_voice`, render 0.
  - `test_quota_unknown_allows`: approve(None) → render 1.
  - `test_stale_draft_rebuilds_preview`: awaiting'de `scenes.json`'u değiştir → `snapshot()['stale'] is True`; approve → `ok False`, preview ikinci kez çağrıldı, render 0.
  - `test_restore_awaiting_voice`: akışı `awaiting_voice`'a getir, yeni `Pipeline(root, sync=True)` kur → `auto.snapshot()['state']=='awaiting_voice'`.
  - `test_restore_midway_marks_error`: auto.json'a `state:'writing'` yaz, yeni pipeline → `error`.
  - `test_render_cancel_maps_to_cancelled`: sahte render `_status` `ready/Durduruldu` bıraksın → `cancelled`.
  - `test_retry_from_blocked_rewrites`: blocked sonrası retry → yazım ikinci kez çağrıldı.
  - `test_start_busy_when_locked`: `pipe.lock.acquire()` tutulurken `start` → `{'ok':False,'message':'meşgul'}`.
- [ ] **Step 2:** `py -3 -m pytest tests/test_app_auto.py -q` → FAIL (modül yok).
- [ ] **Step 3:** `app/auto.py`'yi yaz. Arka plan: `pipe.sync` değilse `threading.Thread(daemon=True)`; adım zinciri kilidi tutar, `awaiting_voice`'ta bırakır, approve'da yeniden alır. Her geçişte auto.json yaz (atomik: geçici dosya + `replace`).
- [ ] **Step 4:** `tests/test_app_auto.py` ve `tests/test_app_pipeline.py` PASS.
- [ ] **Step 5:** Commit `Otomatik akış: sunucu durum makinesi, ses onayında durur`.

### Task 3: Sunucu uçları ve kredi bilgisi

**Files:**
- Modify: `app/server.py` (POST yönlendirme bloğu, `/api/write` yanına)
- Test: `tests/test_app_server.py`

**Interfaces:**
- Consumes: Task 2 `AutoFlow` yöntemleri; `production.quota(key)` → `{'state','remaining',...}`; `build._eleven_key()`.
- Produces: `POST /api/auto/start {idea}`, `POST /api/auto/approve-voice {}`, `POST /api/auto/cancel {}`, `POST /api/auto/retry {}`; `GET /api/auto/quota` → `production.quota` sonucu (anahtar dışarı sızmaz). Yanıt kodları mevcut kalıp: meşgul 409, ok 200, diğer 400. `approve-voice` kredi okumayı sunucuda yapar ve `quota_remaining`'i (bilinmiyorsa `None`) `approve_voice`'a verir.

- [ ] **Step 1: Failing tests** (mevcut `test_app_server.py` kalıbıyla, `production.quota` ve `AutoFlow` yöntemleri monkeypatch'li):
  - `test_auto_start_route`: POST `/api/auto/start {"idea":"x"}` → 200, `start` 'x' ile çağrıldı.
  - `test_auto_start_empty_idea_400`.
  - `test_approve_passes_quota_remaining`: quota `{'state':'known','remaining':700}` → `approve_voice(700)`; `unknown` → `approve_voice(None)`.
  - `test_manual_write_busy_during_auto`: kilit tutulurken `/api/write` → 409.
  - `test_status_has_auto`: GET `/api/status` JSON'unda `auto` anahtarı.
- [ ] **Step 2:** FAIL gör.
- [ ] **Step 3:** Uçları ekle.
- [ ] **Step 4:** `tests/test_app_server.py` PASS.
- [ ] **Step 5:** Commit `Otomatik akış uçları ve ElevenLabs kredi sorgusu`.

### Task 4: Üretim föyü ekranı ve Gece paleti

**Files:**
- Create: `app/static/auto.js`
- Modify: `app/static/index.html` (föy görünümü en üstte; mevcut stüdyo bir kapsayıcıya alınıp varsayılan gizli), `app/static/studio.css` (`:root` renk değişkenleri Gece paletine; föy stilleri), `app/server.py` (`/static/auto.js` izinli dosyalar listesine)
- Referans: `.superpowers/brainstorm/1178-1796555649/content/ana-ekran-v2.html`, seçenek A.

**Interfaces:** Consumes Task 3 uçları ve `/api/status` → `auto`. Mevcut `studio.js` / `workflow.js` / `release.js` değişmez; föy ile stüdyo arası geçiş yalnız görünürlük (`hidden` sınıfı) ve `location.hash` (`#studio` ↔ boş).

Föy durumları (spec "Ana ekran" bölümü):
- `idle`: fikir alanı — "Fikir bul" mevcut `/api/ideas/generate` + kartlar (kartın metni `idea` olur), elle yazma alanı, "Videoyu başlat".
- `writing`/`preview`/`rendering`: adım listesi (✓ biten + saat, ● çalışan, ○ bekleyen), history notları adım altında küçük; "Durdur".
- `awaiting_voice`: solda 9:16 prova (`preview_url` iframe), "≈N karakter", üstte kalan kredi (`/api/auto/quota`); "Sesi üret ve bitir" (kredi yetmiyorsa pasif + neden; `stale` ise "prova yenileniyor"), "Metni düzenle" (`#studio`).
- `blocked`/`error`/`cancelled`: ilgili satırda mesaj; "Metni düzenle", "Yeniden dene".
- `done`: video oynatıcı, "Açıklamayı kopyala" (mevcut açıklama dosyası; panoya), "Klasörü aç" (mevcut klasör açma ucu).
- 2 sn aralıkla `/api/status` yoklaması (mevcut stüdyonun yoklama aralığıyla aynı); ilk kaydedilmemiş düzenleme kontrolü için `start` öncesi mevcut `confirm` metni.

- [ ] **Step 1:** `auto.js` + HTML + CSS yaz.
- [ ] **Step 2:** `py -3 -m pytest -q` tüm takım PASS (statik dosya rotası testleri dahil).
- [ ] **Step 3:** Uygulamayı aç (`py -3 -m app.server`), tarayıcıda föyü `idle` ve sahte `awaiting_voice` (auto.json elle yazılarak) durumlarında ekran görüntüsüyle kontrol et: 1440 ve 390 genişlik, kontrast, Tab ile odak halkası, "Metni düzenle" eski stüdyoyu açıyor ve geri dönülüyor.
- [ ] **Step 4:** Commit `Ana ekran: Üretim föyü, Gece paleti`.

### Task 5: Belgeler

**Files:** Modify `CLAUDE.md` (Uygulama maddesine bir cümle: föy, otomatik akış, ses onayı, `app/auto.py`, `auto.json`), `DEVIR.md` (1. açık nokta c kapandı; 2–3. işlerin durumu; YouTube yükleme sonraki iş).

- [ ] **Step 1:** Yaz. **Step 2:** Commit `Belgeler: otomatik akış`.
