# Natural Narration Implementation Plan

> **For agentic workers:** Execute inline with executing-plans; one independent whole-branch review at the end. User authorized packages 1–3.

**Goal:** Natural speech, synchronized acting/captions, and reviewable reusable voice takes.

**Architecture:** Keep build.py as the composition orchestrator. Put PCM analysis and safe edits in speech_audio.py, speech-text mapping/validation in narration.py, persistent takes in voice_cache.py, and phrase grouping in captions.py. Extend the existing pipeline/server/editor rather than adding another service.

**Tech Stack:** Python stdlib, ffmpeg/ffprobe, existing pytest, HTML/GSAP/HyperFrames.

**Spec:** docs/superpowers/specs/2026-11-27-dogal-anlatim-design.md

## Global Constraints

- Preserve one whole-script TTS request and timestamp-derived scene/caption timing.
- No API secrets, generated voice cache or local settings committed.
- No automatic paid alternatives; cached takes survive render cleanup.
- Every visible animation is deterministic under timeline seeking.
- Keep old drafts usable and HTTP mutations same-origin JSON behind the existing job lock.

## Review Focus

- A non-speech reaction in an inter-word gap must survive pause trimming.
- Changed text/settings must never reuse or render a stale selected take.
- Preview must not mutate the committed scenario or share scratch with another running job.
- Multi-word pronunciations/repeated words must retain positional caption alignment.
- Malformed cache IDs, numeric settings and time ranges must fail before network calls.

### Task 1: Natural writing and speech-text contract

Files: app/prompts/*.txt, narration.py, tones.py, check_scenes.py, app/core.py, tests/test_narration.py.

- [x] Test optional tones, schema errors, multi-word pronunciation mapping, repeated opening/closing and experience warnings.
- [x] Implement consistent optional delivery fields and natural-language prompts; keep hard validation separate from editorial warnings.
- [x] Run focused tests and commit.

### Task 2: Safe audio and shared final processing

Files: speech_audio.py, voice_cache.py, build.py, tests/test_speech_audio.py, tests/test_voice_cache.py.

- [x] Test actual silence versus breath/reaction, time shifting, envelope closure, cache reuse/new alternatives/stale selection.
- [x] Implement PCM-based cuts inside verified silence with short fades, timestamp validation, persistent atomic take cache, shared rendering/preview path.
- [x] Test whole-script preview then local crop, no committed-config mutation, reusable final takes. Commit.

### Task 3: Captions and character acting

Files: captions.py, build.py, sfx.py, tests/test_captions.py, tests/test_acting.py.

- [x] Test phrase boundaries, long words, identical text retention, silence closure, deterministic acting and emphasis timing.
- [x] Use energy envelope and word times for acting; reduce repetitive transitions and subtitle bounce. Commit after proof.

### Task 4: Editor/API integration

Files: app/pipeline.py, app/procs.py, app/server.py, app/static/index.html, tests/test_preview.py, tests/test_app_server.py, new integration tests.

- [x] Test request validation, locking, take selection/invalidation, reload persistence and range-safe media access.
- [x] Add final/raw and scene-range preview, alternatives/selection, pronunciation/settings controls, per-scene emphasis/protected pauses and quality report.
- [x] Run focused server/pipeline tests and browser checks; commit.

### Task 5: End-to-end proof and delivery

- [x] Update CLAUDE.md and usage documentation. Run full suite and ffmpeg integration checks.
- [x] Build a local fixture composition, run HyperFrames checks, inspect snapshots; preserve current episode assets.
- [x] Commit, independent review, fix material findings and rerun relevant proof.
- [x] Push feature branch and open a draft PR if connection permits; provide installable source artifact and honest validation limits.

## Completion evidence

403 tests passed; 156 relevant tests passed again after HTML whitespace normalization. Browser checked final/raw preview, alternative selection, edit retention and updated word hints. Independent review findings were fixed with regression coverage. HyperFrames 0.9.104 check: zero errors. Real sample: 41.0 s, 1080x1920, 30 fps, H.264/AAC. Draft PR: https://github.com/sushikiddo/komur-video/pull/1. Main and the original local checkout remain unchanged.
