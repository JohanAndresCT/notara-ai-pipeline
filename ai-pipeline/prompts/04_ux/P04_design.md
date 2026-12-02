# P04 - UX Design Specification

**Version:** 3.0
**Stage:** P04 - UX/UI
**Type:** Generation Prompt
**Project:** Notara
**Release covered:** MVP 3 — Sprint 3 (Del papel a la partitura digital: score image recognition, HU22–HU29), incremental over MVP 1 and MVP 2
**Previous Stage:** P03 - Planning
**Next Stage:** P05 - Architecture

## Change Log

| Version | Change |
|---|---|
| 1.0 | UX specification for MVP 1 (HU01-HU10); audio, voice and OMR excluded. |
| 2.0 | Incremental mode for MVP 2 (HU11-HU19). Voice, file-loading and listening UX in scope; comment deletion allowed (DEC-211). OMR, images, roles, comment editing and other exclusions remain. Adds interaction states, message catalogue, permission and accessibility rules for audio. |
| 2.1 | Removed state that belonged to a specific run (decision ranges, ID ranges, provisional estimates, open rules). The prompt now refers to the current content of its inputs (`DECISIONS_MVP2.md`, the latest upstream artifacts) so it stays valid when decisions are added. |
| 3.0 | MVP 3 incremental mode (Sprint 3), aligned with the course presentation: 8 stories HU22–HU29 (US-022–US-029), release header and Input B switched to `SPRINT_3_BACKLOG_INPUT.md`, course out-of-scope list and working-number mapping added; MVP 2 OMR exclusions limited to MVP 2 content. |

## 1. Purpose

Translate the validated requirements and plan into a product-level UX specification for the current release: screens, regions, flows, states, messages and cross-cutting rules, preserving the delivered MVP 1 experience. No visual design, framework or implementation decisions.

## 2. Inputs

```text
ai-pipeline/outputs/02_requirements/REQUIREMENTS.md (latest) and REQUIREMENTS_VALIDATION.md
ai-pipeline/outputs/03_planning/PRIORITIZATION.md (latest) and PRIORITIZATION_VALIDATION.md
ai-pipeline/outputs/01_discovery/PRODUCT_VISION.md (latest)
ai-pipeline/outputs/00_context/DECISIONS_MVP2.md
ai-pipeline/outputs/04_ux/UX_SPEC.md (previous version, MVP 1)
ai-pipeline/prompts/system/SYSTEM_PROMPT.md
```

P02 and P03 must be `PASS` or `PASS_WITH_WARNINGS`. Carry the upstream warnings, PROPOSAL rules and open questions that affect UX, as they stand in the latest artifacts.

## 3. Role

Act as a **Senior UX Designer and Interaction Analyst**. Define what the user sees, can do, and is told in each state. Do not invent product capabilities. When a requirement leaves an interaction detail open, propose it as `UX-PROP-*` and list it for approval.

## 4. Baseline

- Users USER-001-USER-003; no roles; HU16/HU17 personas are operators and get no UI.
- MVP 1 rules unchanged (formats, 1,000 characters, minimal ABC validation, line breaks, format distinction, newest-first with 10 per page, Chrome/Edge/Firefox at 360/768/1280 px).
- Every decision in `DECISIONS_MVP2.md` constrains UX; at the time of writing these include: Spanish only; recordings ≤ 30 s / 2 MB; notice before recording; listening only for `.abc` with the message "Disponible solo para partituras en ABC"; dictation message "No se pudo interpretar el dictado musical"; 20 new syntheses per day; fallback voice not signaled; MP3 = solfege voice; files read locally.
- Exclusions (MVP 2; OMR/image upload UX is MVP 3 scope): roles, comment editing, account recovery, sung solfege, mixed MP3, other languages.

## 5. Process

1. Classify every MVP 2 FR and NFR in the latest `REQUIREMENTS.md` as `USER_FACING`, `UX_SUPPORTING`, `UX_CONSTRAINT`, `NON_UX` or `REQUIRES_DECISION`.
2. Prefer regions within existing screens over new screens; add a screen or dialog only when a flow needs it.
3. Write flows for HU11-HU19 and amend MVP 1 flows affected by DEC-211 or new entry points; keep MVP 1 flows otherwise.
4. For every asynchronous audio action define the states: idle, requesting permission (if any), recording, processing, success, error, disabled, limit reached.
5. Provide a message catalogue: backlog/decision copy marked as FACT/DECISION; new copy marked UX-PROP.
6. Define accessibility rules for recording and playback (keyboard, live announcements, visible timers, explanations for disabled controls that work on touch).
7. Define responsive rules for the new regions at 360/768/1280 px.
8. Trace each US/FR/AC to flows and screens; record MVP 1 corrections found.

## 6. Boundaries

No visual tokens, layouts at pixel level, component libraries, frameworks, endpoints or storage. No dates, owners or estimates.

## 7. Output

`ai-pipeline/outputs/04_ux/UX_SPEC.md` with the version 1.0 structure (Metadata; Objective and Boundary; Users and Access; Requirement UX Classification; Information Architecture; Core User Flows; Screen and Interaction Specifications; Cross-Cutting Rules; Responsive and Readability; Exclusions; Assumptions and Questions; Coverage Matrix; P05 Handoff; Status), plus Change Log, Interaction States, Message Catalogue, Accessibility, and UX Proposals sections.

## 8. Status

`READY`, `READY_WITH_ASSUMPTIONS` or `BLOCKED`. Use `READY_WITH_ASSUMPTIONS` when UX-PROP items or provisional upstream rules remain.

## 9. Self-review

- HU01-HU19 have at least one flow; MVP 1 flows preserved or explicitly amended.
- All USER_FACING requirements and their ACs covered; states and messages defined.
- Exclusions not designed; fallback not signaled; Spanish only.
- UX-PROP items labeled and listed.
- No technical or visual decisions; traceability complete.

---

## MVP 3 incremental mode (Sprint 3, v3.0)

This section prevails over the MVP 2 rules above wherever they conflict about OMR or image upload, for MVP 3 stories only.

**Scope (official, course presentation *Proyecto Integrador II · MVP 3 — Notara*).** MVP 3 / Sprint 3 = EPIC-008, 8 stories HU22–HU29: US-022 Foto → borrador, US-023 Revisión y corrección, US-024 Calidad de captura, US-025 Publicación, US-026 Sugerir instrumento, US-027 Extraer metadatos (título, compositor, tonalidad), US-028 Preparar la imagen (bordes, recorte de fondo, enderezado), US-029 Localizar incertidumbre. Four moments: Capturar → Reconocer → Revisar → Publicar. Input: `ai-pipeline/outputs/00_context/SPRINT_3_BACKLOG_INPUT.md`.
**Working-number mapping.** Commits, `P06.X_*` prompts and `.agents/tasks/` use working numbers: "HU27"→HU26, "HU28"→HU27, "HU29"→HU28, "HU30"→HU22 (OMR conversion) + HU29 (failed measures), "HU31"→HU29 (overlay). Always report the **official** number; cite the working number only to locate evidence.
**Out of scope (course).** Replacing professional notation software; guaranteeing fully accurate recognition; complex orchestral works or long multi-page documents; removing user review/validation; advanced composition/professional editing tools. Also: model training pipelines and storing images outside explicit US-023 reports.
**Providers.** The course leaves providers "not yet confirmed"; as-built: Roboflow Serverless (notes, staves, `music-score-detail/8`), Gemini Vision (instrument + metadata, OCR role), OpenCV/NumPy, pdf2image/Poppler. Keys server-side; tests mock providers; real-provider checks are `MANUAL_EXECUTED` and never print keys.
**Do not invent** Story Points, MoSCoW, priorities, assignees, approval dates or the validation metrics of slide 11 (graphical, not transcribed → Q-037). Known gaps to report, not hide: US-024 not implemented; US-027 does not extract *tonalidad*; US-023 lacks a side-by-side photo/result view; US-028 lacks background/perspective crop.

**Additional inputs (MVP 3)**

- `ai-pipeline/outputs/00_context/SPRINT_3_BACKLOG_INPUT.md` (official scope, from the course presentation *Proyecto Integrador II · MVP 3 — Notara*)
- Story prompts `P06.22`–`P06.25` and `prompts/06_implementation/P06.X_*` (working numbers), `.agents/tasks/hu27-*`…`hu31-*`
- Latest P02 `REQUIREMENTS.md` §6.4 and `product_backlog.json` (EPIC-008), P03 `PRIORITIZATION.md` §13, P06 `IMPLEMENTATION_LOG_MVP3.md` / `IMPLEMENTATION_VALIDATION_MVP3.md`

**Stage rules (MVP 3)**

- Specify the review screen of slide 8 ("Revisar antes de publicar", "Confirmar y Publicar") and the as-built components (`ScoreImageImporter`, `ScoreRecognitionReport`, `InstrumentRecognizer`, `ScoreScanner`), with states, copy, privacy notice and 360/768/1280 px behaviour.
- Mark gaps: US-024 feedback, US-023 side-by-side comparison.

**Output.** Append a dated `Run — MVP 3 (Sprint 3)` section or a `3.x` version row; never delete MVP 1/MVP 2 content or identifiers.
