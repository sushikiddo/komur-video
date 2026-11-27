# Hikâye ve ilgi implementation plan

**Goal:** Implement all eight accepted engagement proposals plus explanatory visuals, moving mascot, and persistent Gemini guidance.
**Spec:** ../specs/2026-11-27-hikaye-ve-ilgi-design.md
**Architecture:** Extend the current Python/HTML pipeline. `storytelling.py` owns editorial metadata/hooks/series. `engagement.py` owns local measurements. `supporting.py` owns explanatory visual validation, markup and timing; `blocking.py` owns deterministic stage movement. Existing build/core/pipeline/editor integrate these modules. No new provider/model, no speculative social API.

## Constraints and review focus

- One whole-script voice and the existing safe cache/timing contract remain intact.
- Local media stay inside assets; invalid schema/path is rejected before paid TTS.
- Story/hook changes cannot reuse a stale selected voice; visual-only edits can.
- New metadata is optional for old drafts. Render animations remain deterministic.
- Saved metrics and hook/series operations use the existing same-origin JSON and busy lock.
- Metrics are user supplied; no fabricated performance or cross-platform winners.

## Work

- [x] Independent editorial module/tests and permanent guide/examples; integrate with Gemini writer/auditor/repair.
- [x] Independent measurement module/tests; integrate UI/API and optional measured feedback in writer context.
- [x] Explanatory visuals, media path validation and word-anchored reveals; moving mascot paths and meaning-based actions.
- [x] Editor controls for story/series/hooks/support/blocking and comparison measurements.
- [x] Full tests, browser flows, independent final review, updated sample MP4 and PR/ZIP.

The writing-plans and dispatching-parallel-agents skills are used: isolated file ownership for the independent pure editorial and metric modules; orchestration/render integration remains with the primary agent.

## Tamamlama kanıtı — 28 Kasım

569 test geçti. Gerçek Gemini akışı yeni rehberle ready durumuna ulaştı. Tarayıcıda editör/kanca/görsel yükleme/ölçüm/önizleme doğrulandı. Bağımsız inceleme bulguları giderildi. MP4 destek katmanı gerçek test klibiyle sıfır HyperFrames hatası verdi. Kullanıcının ek isteğiyle Kömür’e kol, pati, bacak ve sonlu jestler eklendi. İnceleme ayrıntısı REVIEW.md; örnek examples/12-hikayeli-komur.json ve index.html.
