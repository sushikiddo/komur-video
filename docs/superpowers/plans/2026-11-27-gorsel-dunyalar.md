# Görsel Dünyalar Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every video picks one of 21 hand-made visual worlds (`scenes.json` → `world`), and the app makes Gemini choose one not used in the last 10 videos.

**Architecture:** `build.py`'s fixed CSS becomes the `gece` world plus a variable-driven base. A new `worlds/` package holds one file per world (CSS, fonts, motion, transition, decor, Kömür accessory/position); `build.py` applies the chosen world. `check_scenes.py` validates the world id and an optional banned list; the app computes the banned list from git history and passes it to the writer prompt and the check.

**Tech Stack:** Python 3.13 stdlib, HyperFrames 0.9.40 (`npx hyperframes`), GSAP 3.15 (CDN, already used), Google Fonts woff2 files stored locally, pytest.

**Spec:** `docs/superpowers/specs/2026-11-27-gorsel-dunyalar-design.md`

## Global Constraints
- 1080×1920; render stays deterministic: no `Math.random`, no `Date.now`, no network fonts.
- Text-bearing elements (`.head`, `.card`, `.sub span`) stay inside the safe zone: ≥150 px from top, ≥420 px from bottom (y ≤ 1500), ≥160 px from right, ≥60 px from left. Kömür and decor may leave it.
- Kömür identity fixed: black cat, yellow eyes, star on forehead; only accessory, position and scale change.
- Every world renders all 10 kinds: `none, meter, models, agents, chat, skills, lie, ask, list, made`.
- Fonts must cover Turkish (latin + latin-ext subsets, incl. U+0131 ı, U+0130 İ, ğ ş).
- No `world` in `scenes.json` → `gece`, byte-identical HTML to today's output.
- Rendering with ElevenLabs is never run during this work (credits); previews use the existing `assets/voice.m4a`.
- Work on branch `gorsel-dunyalar`; restore the tracked `index.html` (`git checkout index.html`) after previews.

## Review Focus
1. A world's long text (e.g. a 4-item list with long items, a long `ask`) overflowing the card or the safe zone → must wrap and stay inside; demo fixture includes long text.
2. Turkish glyphs falling back to a system font in some world → demo fixture shows "ĞÜŞİÖÇ ğüşıöç" in head, card and subtitle.
3. Re-rendering an already committed video (same NN) bans its own world → `recent_worlds` excludes the current NN.
4. Gemini writing `world` outside the allowed list or omitting it → check errors, repair prompt runs.
5. `visual: "none"` scenes (Kömür scales ×1.55) colliding with the subtitle or head when Kömür sits in a corner → safe-zone check runs on a `none` scene in every world.

---

### Task 1: World plumbing and `gece` (no visual change)

**Files:**
- Create: `worlds/__init__.py`, `worlds/gece.py`, `tests/fixtures/demo_timed.json`, `tests/fixtures/gece_golden.html`, `tests/test_worlds.py`
- Modify: `build.py:236-555` (VISUALS untouched; TEMPLATE, `scene_js`, `komur_js`, `build_html`)

**Interfaces:**
- Produces: `worlds.World` dataclass: `id: str, name: str, desc: str, fonts: list[Font], css: str, motion: dict[str, str], transition: str, decor: str, komur_pos: dict[str, str], accessory: str`. `worlds.Font(family: str, stem: str, weight: str)`. `worlds.WORLDS: dict[str, World]` (insertion order = listing order). `worlds.get(world_id: str | None) -> World` (None → `gece`, unknown → `KeyError`).
- Produces: `build.build_html(cfg, total)` reads `cfg.get("world")`.
- `motion` keys: `l1`, `l2`, `card` (GSAP `from` vars as JS object literal strings). `gece` values are today's literals exactly.

- [ ] **Step 1:** Create `tests/fixtures/demo_timed.json`: a timed cfg (fields as written by `build_voice`: `start`, `dur`, `speech`, no `wt`) with 11 scenes covering all 10 kinds once plus a second `list` with four long items; head of scene 1 is `["ĞÜŞİÖÇ", "ğüşıöç"]`; `title`, `slug: "00-demo"`.
- [ ] **Step 2:** On the unchanged code, generate `tests/fixtures/gece_golden.html` with a one-off call `build_html(demo_cfg, total)` (copy the written `index.html`, then `git checkout index.html`).
- [ ] **Step 3: Failing test** `test_gece_output_unchanged`: build with demo cfg (no `world`) into a temp ROOT (monkeypatch `build.ROOT`/`build.TMP`), assert text equals golden. `test_world_gece_explicit_same`: `world: "gece"` gives the same text. `test_unknown_world_raises`: `world: "yok"` → `KeyError`. Run `python -m pytest tests/test_worlds.py -q` → FAIL (no `worlds`).
- [ ] **Step 4:** Implement `worlds/__init__.py`, move today's `:root`, background, `.dots`, head/card/sub/komur CSS into `worlds/gece.py` (`css`), keep structural CSS in TEMPLATE, inject `{world_css}`, `{fonts_css}` (gece fonts: Anton, Inter with today's `@font-face` text). `scene_js` takes `world` and uses `world.motion`. `build_html` resolves `worlds.get(cfg.get("world"))`.
- [ ] **Step 5:** Run tests → PASS; run full `python -m pytest -q` → all pass.
- [ ] **Step 6: Commit** `worlds: dünya altyapısı, mevcut görünüm gece dünyası`.

### Task 2: Engine features worlds need

**Files:** Modify `build.py`, `worlds/__init__.py`; Test `tests/test_worlds.py`

**Interfaces:**
- Produces: `worlds.font_face_css(fonts: list[Font]) -> str` (two `@font-face` per font: `assets/fonts/<stem>-latin.woff2` and `<stem>-latin-ext.woff2`, the unicode ranges already in `build.py:483-491`).
- Produces: `World.decor` HTML placed right after `<div class="dots">` (static, CSS-animated only via GSAP in JS if needed).
- Produces: transitions as `worlds.transition_js(kind: str, starts: list[float]) -> str` acting on a `<div id="fx">` overlay (one per page, after subtitles, before Kömür); kinds: `none, flash, wipe, static, glitch, iris, page, zoom`. Nothing at the first scene.
- Produces: `World.komur_pos` CSS for `#komur` (`left`, `bottom`, `width`, `margin-left`), `World.accessory` SVG fragment inserted before `</svg>` of `KOMUR_SVG` inside `<g id="acc">`.

- [ ] **Step 1: Failing tests:** `test_font_face_css_two_subsets`, `test_transition_js_skips_first_scene` (3 starts → JS for 2), `test_unknown_transition_raises`, `test_accessory_inside_svg` (a test World with accessory `<circle id="t"/>` → output has `<g id="acc"><circle id="t"/></g></svg>`), `test_build_deterministic` (two builds of the same cfg, any world, identical).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run `tests/test_worlds.py` and full suite → PASS (gece golden still equal: gece uses `transition="none"`, empty decor/accessory, today's position).
- [ ] **Step 5: Commit** `worlds: font, geçiş, süs ve Kömür aksesuarı desteği`.

### Task 3: Font fetch tool and font files

**Files:** Create `tools/fetch_fonts.py`, `tests/test_fetch_fonts.py`; Add `assets/fonts/*.woff2`

**Interfaces:**
- Produces: `fetch_fonts.parse_css(css: str) -> dict[str, str]` mapping subset name (`latin`, `latin-ext`) → woff2 URL (from the `/* latin */` comments Google puts before each block). `fetch_fonts.main(family: str, stem: str, weight: str)` downloads `https://fonts.googleapis.com/css2?family=<family>:wght@<weight>&display=block` with a modern browser User-Agent, saves `<stem>-latin.woff2` and `<stem>-latin-ext.woff2`; exits non-zero when `latin-ext` is missing.

- [ ] **Step 1: Failing test** `test_parse_css_picks_latin_and_ext` with a small sample CSS (cyrillic, latin-ext, latin blocks) → only the two subsets. Run → FAIL. Implement. Run → PASS.
- [ ] **Step 2:** Download fonts for every world (table below). If a family lacks `latin-ext`, use its listed alternate and record a ledger ruling.
- [ ] **Step 3: Commit** `fonts: dünyalar için yerel Türkçe destekli fontlar`.

| world | display (alt) | body (alt) |
|---|---|---|
| terminal | JetBrains Mono | JetBrains Mono |
| defter | Caveat | Patrick Hand (Kalam) |
| neon | Monoton (Bungee) | Rajdhani (Exo 2) |
| teknik | Space Mono | Space Grotesk |
| gazete | Playfair Display | Source Serif 4 |
| tuptv | VT323 | VT323 (Space Mono) |
| cizgiroman | Bangers | Patrick Hand |
| uzay | Exo 2 | Exo 2 |
| karatahta | Caveat Brush | Caveat |
| vaporwave | Righteous | Quicksand |
| piksel | Press Start 2P | Pixelify Sans |
| poster | Archivo Black | Archivo |
| pano | Permanent Marker (Gochi Hand) | Kalam |
| papirus | Cinzel | Cormorant Garamond |
| kraft | Fredoka | Nunito |
| laboratuvar | IBM Plex Sans | IBM Plex Mono |
| sinema | Bebas Neue | Oswald |
| japon | Shippori Mincho (M PLUS Rounded 1c) | M PLUS Rounded 1c (Nunito) |
| grafiti | Rubik Spray Paint (Rubik Wet Paint) | Rubik |
| okyanus | Baloo 2 | Nunito |

### Task 4: Preview tool and safe-zone check

**Files:** Create `tools/world_preview.py`, `tools/safe_zone.js`

**Interfaces:**
- Produces: `python tools/world_preview.py <world>` → writes root `index.html` from `tests/fixtures/demo_timed.json` with that world (uses `build.build_html`), prints each scene's mid time for snapshots.
- Produces: `tools/safe_zone.js`: run in the built-in browser pane on the previewed page; for each scene seeks the root timeline to its mid time and reports any `.head`, `.card`, visible `.sub span` rect outside the safe zone (Global Constraints) or overflowing its card; returns `[]` when clean.

- [ ] **Step 1:** Write both. Run `python tools/world_preview.py gece`, `npm run check`; open `index.html` in the browser pane (`npx hyperframes preview --background`), run `safe_zone.js`. Expected: `npm run check` clean; record any gece violations as a ledger ruling (gece is today's look and stays unchanged; its subtitle sits at y 1236, inside the zone).
- [ ] **Step 2:** `git checkout index.html`. **Commit** `tools: dünya önizleme ve güvenli alan kontrolü`.

### Tasks 5–9: Worlds, four per task

Each task: create `worlds/<id>.py` for its four worlds (spec list, accessory from spec), each differing from `gece` in at least one layout dimension (head place, card shape/angle, Kömür place, subtitle style) and having its own transition and motion. Register in `WORLDS` in spec order.

Per world, the same verification loop:
- [ ] `python tools/world_preview.py <id>` then `npm run check` → no errors (contrast warnings fixed).
- [ ] `safe_zone.js` in the preview → `[]`.
- [ ] `npx hyperframes snapshot --at <mid times of scenes 1,2,5,7,11>` and look at the frames: readable, Turkish glyphs in the world's font, no overflow, the world reads as its own place.
- [ ] Test `test_every_world_builds_all_kinds` (parametrized over `WORLDS`, builds the demo cfg, asserts each `#sc-*` and `#komur` present and the world's font stems referenced exist in `assets/fonts/`) passes.
- [ ] `git checkout index.html`; **Commit** `worlds: <ids>`.

- Task 5: `terminal, defter, neon, teknik`
- Task 6: `gazete, tuptv, cizgiroman, uzay`
- Task 7: `karatahta, vaporwave, piksel, poster`
- Task 8: `pano, papirus, kraft, laboratuvar`
- Task 9: `sinema, japon, grafiti, okyanus`

### Task 10: `check_scenes.py` world rules

**Files:** Modify `check_scenes.py`; Test `tests/test_check_scenes.py`

**Interfaces:**
- Produces: `validate_world(data, banned: list[str], require: bool) -> list[str]`; CLI `python check_scenes.py <path> [--banned a,b] [--require-world]`.

- [ ] **Step 1: Failing tests:** unknown world → `HATA` naming the allowed ids; banned world → `HATA` "son videolarda kullanıldı"; missing world with `--require-world` → `HATA`; missing world without it → no error; valid world → no error. Run → FAIL. Implement. Run full suite → PASS.
- [ ] **Step 2: Commit** `check: dünya alanı ve yasak listesi`.

### Task 11: App: choose, ban, show, change

**Files:** Modify `app/core.py`, `app/procs.py`, `app/pipeline.py`, `app/server.py` (status only if needed), `app/static/index.html`, `app/prompts/writer.txt`; Tests `tests/test_app_core.py`, `tests/test_app_procs.py`, `tests/test_app_pipeline.py`

**Interfaces:**
- Produces: `core.recent_worlds(entries: list[tuple[str, str | None]], n: int = 10, exclude_nn: int | None = None) -> list[str]` where `entries` are `(commit subject, scenes.json text at that commit or None)` newest first; only `Video NN:` subjects count, one per NN, `world` missing → `gece`, at most `n`.
- Produces: `procs.video_commits() -> list[tuple[str, str | None]]` (`git log --format=%H%x09%s -n 200` + `git show <hash>:scenes.json`).
- Produces: `procs.run_check(path, banned: list[str] | None = None, require_world: bool = False)`.
- Produces: `core.writer_prompt(idea, nn, previous, template, worlds: list[tuple[str, str]])` filling `{worlds}` with `id: desc` lines.
- Produces: status key `worlds: [{"id", "name", "allowed"}]`; draft edits keep `world` (not in `FIXED_KEYS`).

- [ ] **Step 1: Failing tests:** `test_recent_worlds_last_ten_unique_nn`, `test_recent_worlds_missing_world_is_gece`, `test_recent_worlds_excludes_current_nn`, `test_writer_prompt_lists_allowed_worlds`, `test_run_check_passes_banned_and_require` (spy on subprocess args), `test_pipeline_bans_recent_worlds_in_check` and `test_status_lists_worlds`. Run → FAIL.
- [ ] **Step 2:** Implement; writer.txt gains: "Kökte `world` alanı yaz: konuya en uygun dünyayı yalnızca şu listeden seç: {worlds}". UI: a select under the title in the review view, options = allowed worlds plus the current one, change marks the draft edited and is saved via the existing save flow.
- [ ] **Step 3:** Run full suite → PASS. Restart the server, open the app in the browser pane, check the select shows and saving keeps the chosen world (no render).
- [ ] **Step 4: Commit** `app: dünya seçimi, son 10 yasağı, arayüzde dünya seçici`.

### Task 12: Docs

- [ ] `CLAUDE.md`: one line under the pipeline bullets: worlds live in `worlds/`, `scenes.json` `world` picks one, preview with `tools/world_preview.py`. Commit `docs: dünyalar notu`.

### Final review
Per the user's rules, the whole-branch review read goes to Gemini (`gemini-delegate`, `-Model gemini-4-neon-medium`, `-HideSecrets`) with the review package, spec and Review Focus; Claude grades and fixes Critical/Important with RED→GREEN tests.
