# Kömür Video Uygulaması Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fikri yazınca Gemini'ye senaryo yazdırıp denetleten, kullanıcı onayından sonra `build.py --render` çalıştıran, Claude'u hiç çağırmayan yerel bir web uygulaması.

**Architecture:** `app/` altında Python stdlib HTTP sunucusu (127.0.0.1:8765) ve tek HTML sayfa. Saf mantık `app/core.py`'de, dış süreçler (Gemini runner, check_scenes, build.py, git) `app/procs.py`'de, adımları sıralayan ve tek-iş kilidini tutan iş makinesi `app/pipeline.py`'de. Gemini proje kökünde `-Edit -HideSecrets` ile çalışır ama yalnızca `app/draft/` altına yazar; canlı `scenes.json` sadece render'da güncellenir.

**Tech Stack:** Python 3 stdlib (http.server, threading, subprocess, json, unittest/pytest), vanilla HTML/JS, PowerShell 5.1 (Gemini runner), git.

**Spec:** `docs/superpowers/specs/2026-11-27-video-uygulamasi-design.md`

## Global Constraints

- Claude hiçbir adımda çağrılmaz.
- Yeni bağımlılık yok: Python stdlib, mevcut ffmpeg/npx/agy. Testler pytest ile (projede zaten kullanılıyor).
- Sunucu yalnızca `127.0.0.1`'e bağlanır, port `8765`.
- Aynı anda tek iş: Gemini çalıştırması veya render. Gemini çalışırken render başlatılamaz (`.env` saklıdır).
- Gemini: `powershell -NoProfile -ExecutionPolicy Bypass -File %USERPROFILE%\.claude\skills\gemini-delegate\gemini-run.ps1 -Dir <proje> -Edit -HideSecrets -Model <model> -Prompt <kısa istem>`; uzun istem `app/draft/task.md` dosyasına yazılır, kısa istem "app/draft/task.md dosyasındaki görevi yap" der.
- Modeller `app/config.json`: yazar `gemini-3.8-flash-medium`, denetçi `gemini-4-neon-medium`, Gemini zaman aşımı 600 sn.
- Taslak: `app/draft/scenes.json`, değişiklik listesi `app/draft/audit.json` (`[{"scene","field","old","new","why"}]`). `app/draft/` git'e girmez (`.gitignore`).
- Sabit ses alanları (`engine`, `voice`, `model`, `cover_at`, `max_pause`, `gap`) `git show HEAD:scenes.json`'dan gelir ve taslağa uygulama yazar.
- Render: taslak → kök `scenes.json`, sonra `python build.py --render`. Başarılıysa yalnızca `git commit -m "Video NN: <title>" -- scenes.json index.html assets/voice.m4a`. Push yok.
- Çıktı klasörü: `KOMUR_OUT` ortam değişkeni, yoksa `out/` (build.py ile aynı).
- Arayüz metinleri Türkçe.

## Review Focus

1. Gemini çalışırken uygulama kapatılır/çöker → `.env` saklı kalır; bir sonraki render öncesi `restore_secrets()` geri koymalı, koyamazsa render başlamamalı. (Test: Task 3)
2. Gemini taslak dışında bir dosyayı değiştirir veya yeni dosya bırakır → değişiklik geri alınmalı, ekranda listelenmeli; kullanıcının önceden var olan değişikliklerine dokunulmamalı. (Test: Task 3)
3. Render başarısız (ElevenLabs/npx hatası) → commit olmamalı, taslak durmalı, hata son satırlarıyla görünmeli. (Test: Task 4)
4. Kullanıcı ekranda `text`'i değiştirip `say`'i unutur veya rakam yazar → `say` otomatik eşitlenmeli, rakam `check_scenes` hatası olarak render'ı kapatmalı. (Test: Task 2 ve Task 4)
5. `KOMUR_OUT` sürücüsü takılı değil → numara git log'dan bulunmalı, sayfa uyarı göstermeli, çökmemeli. (Test: Task 2)

---

### Task 1: check_scenes.py uyarı kuralları

Gemini'nin geçici kopyada yazıp 14/14 test geçen sürümü projeye alınır.

**Files:**
- Modify: `check_scenes.py` (geçici kopyadaki sürümle değiştir)
- Create: `tests/test_check_scenes.py` (geçici kopyadan)

Kaynak: `%TEMP%\claude\...\scratchpad\komur-test` (git worktree, detached). Diff: `git -C <worktree> diff -- check_scenes.py`.

- [ ] **Step 1:** Worktree'deki `check_scenes.py` ve `tests/test_check_scenes.py`'yi projeye kopyala.
- [ ] **Step 2:** Run: `python -m pytest -q tests/test_check_scenes.py` → Expected: `14 passed`.
- [ ] **Step 3:** Run: `python check_scenes.py` → Expected: `0 hata, 3 uyarı`, exit 0.
- [ ] **Step 4:** Commit: `git add check_scenes.py tests/test_check_scenes.py && git commit -m "check_scenes: proje iddiası, kesin ifade ve tekrar eden slug uyarıları"`. Worktree'yi kaldır: `git worktree remove --force <worktree>`.

### Task 2: Saf mantık — `app/core.py`

**Files:**
- Create: `app/__init__.py` (boş), `app/core.py`
- Test: `tests/test_app_core.py`

**Interfaces — Produces:**
- `FIXED_KEYS = ("engine", "voice", "model", "cover_at", "max_pause", "gap")`
- `next_number(out_dir: Path | None, git_log: str, current_slug: str) -> int` — `out_dir` içindeki `NN-*.mp4`, `git_log` içindeki `Video NN` ve `current_slug`'ın NN'inden en büyüğü + 1; `out_dir` None veya yoksa atlanır.
- `previous_videos(out_dir: Path | None, git_log: str) -> list[str]` — önceki slug/başlık listesi (yazar istemine girer).
- `apply_fixed(draft: dict, committed: dict) -> dict` — `FIXED_KEYS` değerlerini `committed`'dan kopyalar.
- `sync_say(draft: dict) -> dict` — her sahnede `say = text`.
- `diff_scenes(old: dict, new: dict) -> list[dict]` — sahne id'sine göre `head`, `text`, `ask`, `note`, `file`, `title`, `items` alanlarındaki farklar; `{"scene","field","old","new","why": ""}`; silinen/eklenen sahneler `field: "sahne"`.
- `parse_check(output: str, exit_code: int) -> dict` — `{"ok": exit_code == 0, "errors": [...], "warnings": [...]}`; `HATA:`/`UYARI:` ile başlayan satırlar.
- `writer_prompt(idea: str, nn: int, previous: list[str], template: str) -> str`, `auditor_prompt(warnings: list[str], template: str) -> str`, `repair_prompt(errors: list[str], template: str) -> str` — şablondaki `{idea}`, `{nn}`, `{previous}`, `{warnings}`, `{errors}` yer tutucularını doldurur.

- [ ] **Step 1: Failing tests** (`tests/test_app_core.py`):
  - `test_next_number_uses_max_of_sources`: out_dir'de `01-a.mp4`, `04-b.mp4`; git_log `"x Video 05: y"`; current_slug `"03-c"` → `6`.
  - `test_next_number_without_out_dir`: `next_number(None, "a Video 02: b", "02-x") == 3`; olmayan yol da aynı sonucu verir.
  - `test_apply_fixed_overrides_gemini_values`: draft `voice="X"` → committed `voice` değeri; diğer alanlar dokunulmaz.
  - `test_sync_say`: `text="a"`, `say="b"` → `say == "a"`.
  - `test_diff_scenes_reports_changed_text_and_removed_scene`.
  - `test_parse_check`: `"HATA: [x] a\nUYARI: [y] b\n1 hata, 1 uyarı"`, 1 → `ok False`, 1 hata, 1 uyarı.
  - `test_writer_prompt_fills_placeholders`.
- [ ] **Step 2:** Run `python -m pytest -q tests/test_app_core.py` → FAIL (modül yok).
- [ ] **Step 3:** `app/core.py`'yi yukarıdaki imzalarla yaz (stdlib, I/O yok; `next_number`/`previous_videos` yalnızca `out_dir.glob("[0-9][0-9]-*.mp4")` okur).
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `app/__init__.py app/core.py tests/test_app_core.py`.

### Task 3: Dış süreçler — `app/procs.py`

**Files:**
- Create: `app/procs.py`
- Test: `tests/test_app_procs.py`

**Interfaces — Consumes:** `core.parse_check`. **Produces:**
- `ROOT: Path` (proje kökü), `DRAFT: Path = ROOT/"app"/"draft"`.
- `run_gemini(short_prompt: str, model: str, timeout: int, runner: Path | None = None) -> tuple[int, str]` — runner'ı Global Constraints'teki komutla çağırır; `(exit_code, birleşik çıktı)`. `runner` testte sahte betik için.
- `run_check(path: Path) -> dict` — `python check_scenes.py <path>`, `core.parse_check` sonucu + `"text"`.
- `run_render(log: Callable[[str], None]) -> int` — `python build.py --render`, satırları `log`'a akıtır, exit kodunu döner.
- `git_snapshot() -> set[str]` — `git status --porcelain` satırları.
- `revert_outside_draft(before: set[str]) -> list[str]` — çalıştırmadan sonra yeni ortaya çıkan, `app/draft/` dışındaki değişiklikleri geri alır (takipli → `git checkout -- <yol>`, yeni takipsiz dosya → sil) ve listesini döner; `before`'da olan satırlara dokunmaz.
- `restore_secrets() -> bool` — `%LOCALAPPDATA%\gemini-delegate\hidden\*\manifest.json` içinde `dir == ROOT` olanları geri taşır (gemini-run.ps1'deki `Restore-Stash` ile aynı mantık); sonunda `ROOT/".env"` varsa True.
- `commit_video(nn: int, title: str) -> str` — Global Constraints'teki pathspec commit'i; commit hash'i döner.
- `open_folder(path: Path) -> None` — `explorer` ile açar.

- [ ] **Step 1: Failing tests** (geçici git deposu `tmp_path`'te kurulur, `ROOT` monkeypatch'lenir):
  - `test_run_gemini_uses_runner_and_returns_exit`: sahte `.ps1` `exit 3` → `(3, ...)`.
  - `test_revert_outside_draft_keeps_preexisting_changes`: önceden değişmiş `a.txt` korunur; çalıştırma sırasında değişen `b.txt` geri alınır; yeni `c.txt` silinir; `app/draft/scenes.json` kalır; dönen liste `["b.txt", "c.txt"]`.
  - `test_restore_secrets_moves_stash_back`: sahte stash + manifest → `.env` geri gelir, stash klasörü silinir, True.
  - `test_restore_secrets_false_when_no_env`.
  - `test_commit_video_commits_only_three_paths`: başka değişmiş dosya commit'e girmez.
  - `test_run_check_parses_output` (gerçek `check_scenes.py` ile, geçici taslak dosyası).
- [ ] **Step 2:** Run `python -m pytest -q tests/test_app_procs.py` → FAIL.
- [ ] **Step 3:** `app/procs.py`'yi yaz; `subprocess.run(..., capture_output=True, text=True, encoding="utf-8", errors="replace")`.
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit; `.gitignore`'a `app/draft/` ekle (aynı commit).

### Task 4: İş makinesi — `app/pipeline.py`

**Files:**
- Create: `app/pipeline.py`, `app/config.json`, `app/prompts/writer.txt`, `app/prompts/auditor.txt`, `app/prompts/repair.txt`
- Test: `tests/test_app_pipeline.py`

**Interfaces — Consumes:** `core.*`, `procs.*`. **Produces:** `class Pipeline` (tek örnek, `threading.Lock` ile tek iş):
- `status() -> dict`: `{"state": "idle"|"writing"|"checking"|"auditing"|"ready"|"rendering"|"done"|"error", "step": str, "started": float|None, "draft": dict|None, "changes": list, "warnings": list, "errors": list, "reverted": list, "message": str, "log": list[str] (son 40 satır), "video": str|None, "rendered_before": bool, "out_ok": bool, "dirty_scenes": bool}` — `dirty_scenes`: kök `scenes.json`'da commit edilmemiş değişiklik var (ör. başarısız render sonrası); sayfa bunu uyarı olarak gösterir.
- `start_write(idea: str) -> bool` — meşgulse False. Arka planda: istem → `run_gemini(yazar)` → taslak yoksa/bozuksa hata → `revert_outside_draft` → `apply_fixed` + `sync_say` → `run_check`; hata varsa `repair` istemiyle bir kez daha Gemini + check → denetçi istemiyle `run_gemini(denetçi)` (model hatasında yazar modeline düş, `message`'a yaz) → `revert_outside_draft` → `apply_fixed`/`sync_say` → `audit.json` oku, yoksa/bozuksa `diff_scenes(önce, sonra)` → `run_check` → `state="ready"`. Gemini çıkışı ≠ 0 → taslak önceki hâline döner, `state="error"`.
- `start_rewrite() -> bool` — son fikirle `start_write`.
- `save_draft(scenes: dict) -> dict` — `apply_fixed`, `sync_say`, yaz, `run_check` sonucu döner; meşgulse hata.
- `start_render() -> bool` — meşgulse veya son check'te hata varsa False. Arka planda: `restore_secrets()` False ise `state="error"` ("`.env` bulunamadı"); taslak → kök `scenes.json`; `run_render`; exit 0 → `commit_video`, `video` = `<out>/<slug>.mp4`, `state="done"`; aksi `state="error"`, commit yok.
- İstem şablonları: `writer.txt` video 05'te kullanılan istemi temel alır (bağlam, tarz, önceki konular `{previous}`, `{idea}`, slug `{nn}-` ile, altı-yedi sahne, ~yüz-yüz yirmi kelime, ilk sahne kanca, son sahne cta, rakam yok, `text`=`say`, sadece `build.py`'nin desteklediği `visual` türleri) ve çıktıyı **yalnızca `app/draft/scenes.json`'a** yazdırır. `auditor.txt`: editör rolü, CLAUDE.md'yi okuyup proje iddialarını kontrol et, doğru olmayan/abartılı/kanıtsız cümleleri kurallara uyarak düzelt, `{warnings}`'i dikkate al, `app/draft/scenes.json`'u güncelle ve her değişikliği `app/draft/audit.json`'a yaz. `repair.txt`: `{errors}`'u gider, yalnızca hatalı sahneleri değiştir.

- [ ] **Step 1: Failing tests** (`procs` fonksiyonları monkeypatch'lenir; Gemini sahtesi taslak dosyası yazar):
  - `test_write_flow_reaches_ready_with_changes`
  - `test_write_retries_repair_once_on_check_errors` (sahte check önce hata sonra temiz → Gemini 3 kez çağrılır: yazar, onarım, denetçi)
  - `test_gemini_failure_restores_previous_draft`
  - `test_busy_lock_rejects_second_job`
  - `test_render_blocked_when_check_has_errors`
  - `test_render_failure_does_not_commit`
  - `test_render_refuses_without_env`
  - `test_save_draft_syncs_say_and_keeps_fixed_keys`
  - `test_auditor_model_fallback`
- [ ] **Step 2:** Run → FAIL. **Step 3:** Yaz. **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit.

### Task 5: Sunucu — `app/server.py`

**Files:**
- Create: `app/server.py`
- Test: `tests/test_app_server.py`

**Interfaces — Consumes:** `Pipeline`. **Produces:** `make_server(pipeline, port=8765) -> ThreadingHTTPServer`, `main()`.
- `GET /` → `app/static/index.html`; `GET /api/status` → `pipeline.status()` JSON.
- `POST /api/write {"idea": str}`, `POST /api/rewrite`, `POST /api/save {"scenes": dict}`, `POST /api/render`, `POST /api/open-folder` → `{"ok": bool, ...}`; meşgulse HTTP 409.
- `GET /video/<ad>` ve `/cover/<ad>` → yalnızca çıktı klasöründeki dosyalar (yol dışına çıkış reddedilir, 404); `Range: bytes=a-b` → 206 + `Content-Range`.
- `main()` sunucuyu başlatır ve `webbrowser.open("http://127.0.0.1:8765")`.

- [ ] **Step 1: Failing tests:** `test_status_json`, `test_write_returns_409_when_busy`, `test_video_range_returns_206`, `test_video_path_traversal_rejected` (`/video/..%2F.env` → 404), `test_bind_is_localhost`.
- [ ] **Step 2–4:** FAIL → yaz → PASS.
- [ ] **Step 5:** Commit.

### Task 6: Arayüz ve başlatıcı

**Files:**
- Create: `app/static/index.html`, `Video Yap.bat`
- Modify: `CLAUDE.md` (bir satır: uygulamanın varlığı ve başlatılması)

Sayfa (tek dosya, sade tek sütun):
1. Fikir kutusu + "Senaryo yaz".
2. Durum satırı: adım adı ve geçen süre (`/api/status` 2 sn'de bir); hata mesajı + "Tekrar dene".
3. Hazır olunca sahne kartları: `head` (iki satır), türüne göre kart alanları (`ask`/`note`/`file`/`title`/`items`), `text`; "Sil". `say` gösterilmez.
4. Denetçi değişiklikleri (sahne, eski → yeni, neden), uyarılar (sarı), hatalar (kırmızı), geri alınan dosyalar.
5. Düğmeler: "Kaydet", "Tekrar yaz", "Render et" (hata varsa kapalı; `rendered_before` ise "ElevenLabs kredisi yeniden harcanır" onayı).
6. Render'da canlı log; bitince `<video>` + kapak + "Klasörü aç".
7. `out_ok` false ise üstte "Çıktı klasörü bulunamadı" uyarısı; `dirty_scenes` true ise "scenes.json'da kaydedilmemiş bir önceki iş var" uyarısı.

`Video Yap.bat`: proje köküne geçip `python -m app.server`.

- [ ] **Step 1:** Yaz.
- [ ] **Step 2: Elle uçtan uca kontrol** (sahte runner ile, kredi harcamadan): `config.json`'da runner yolunu sahte betiğe çevirip akışı sayfada yürüt: fikir → hazır → düzenle → kaydet; render düğmesinin hata varken kapalı olduğunu gör. Config'i geri al.
- [ ] **Step 3: Gerçek deneme** (Gemini ile, render'sız): bir fikir yaz, senaryo + denetim değişiklikleri ekranda görünür, `git status` yalnızca beklenenleri gösterir. Render, kullanıcı onayıyla yapılır (ElevenLabs kredisi).
- [ ] **Step 4:** Commit.
