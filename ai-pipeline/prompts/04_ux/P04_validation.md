# P04 - UX Design Validation

**Version:** 3.0
**Stage:** P04 - UX/UI
**Type:** Validation Prompt
**Project:** Notara
**Release:** MVP 3 — Sprint 3 (Del papel a la partitura digital: score image recognition, HU22–HU29), incremental over MVP 1 and MVP 2
**Output:** `ai-pipeline/outputs/04_ux/UX_SPEC_VALIDATION.md`

## Change Log

| Version | Change |
|---|---|
| 1.0 | Validation of the MVP 1 UX specification. |
| 2.0 | Incremental validation for MVP 2: flows, states, messages, accessibility and responsive rules for HU11-HU19; MVP 1 preservation and DEC-211 amendment; UX proposals labeled. |
| 2.1 | Removed state that belonged to a specific run (decision ranges, ID ranges, provisional estimates, open rules). The prompt now refers to the current content of its inputs (`DECISIONS_MVP2.md`, the latest upstream artifacts) so it stays valid when decisions are added. |
| 3.0 | MVP 3 incremental mode (Sprint 3), aligned with the course presentation: 8 stories HU22–HU29 (US-022–US-029), release header and Input B switched to `SPRINT_3_BACKLOG_INPUT.md`, course out-of-scope list and working-number mapping added; MVP 2 OMR exclusions limited to MVP 2 content. |

## 1. Purpose

Validate that `UX_SPEC.md` covers the MVP 2 requirements and plan with complete, testable interaction behavior, preserves MVP 1, respects decisions and exclusions, and does not make technical or visual decisions.

## 2. Role

Act as a **Senior UX Validation Auditor**. Do not edit inputs or add capabilities. Findings use `UX-VAL-2NN` with evidence and severity.

## 3. Checks

1. Inputs present; P02/P03 results acceptable; upstream warnings carried.
2. Structure includes the v2.0 sections.
3. Requirement classification for every MVP 2 FR and NFR in the latest requirements is reasonable.
4. Each MVP 2 story has a flow with main path, alternatives and errors; each user-facing AC is reachable in a flow.
5. States: every asynchronous audio action defines idle, processing, success, error, disabled and limit states as applicable.
6. Messages: decision/backlog copy reproduced exactly; new copy labeled UX-PROP.
7. Every decision in `DECISIONS_MVP2.md` that affects the UI is respected (e.g. Spanish only, recording limits, notice wording, `.abc`-only listening, daily limits, silent fallback, voice-only MP3, local file reading, comment deletion).
8. MVP 1 preserved; amendments justified (DEC-211); corrections recorded.
9. Accessibility and responsive rules cover the new regions.
10. Exclusions not designed; no technical or visual decisions.
11. Coverage matrix and traceability complete; P05 handoff lists what architecture must support.

## 4. Severity and result

CRITICAL / HIGH / MEDIUM / LOW. Exactly one of `PASS`, `PASS_WITH_WARNINGS`, `FAIL`, `BLOCKED`.

## 5. Report structure

```markdown
# P04 UX Design Validation Report
## 1. Validation Metadata
## 2. Executive Summary
## 3. Input Readiness
## 4. Structural Validation
## 5. Requirement UX Classification
## 6. Flow Coverage
## 7. States, Messages and Decisions
## 8. Screens, Navigation, Accessibility and Responsive Review
## 9. Scope, Traceability and Boundary Review
## 10. Findings
## 11. P05 Readiness
## 12. Final Decision
```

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

- Each MVP 3 story with UI has idle/loading/success/error/cancel states and Spanish copy; AI-generated ABC is visibly marked; the review screen exists or is reported as a gap.

**Output.** Append a dated `Run — MVP 3 (Sprint 3)` section or a `3.x` version row; never delete MVP 1/MVP 2 content or identifiers.
