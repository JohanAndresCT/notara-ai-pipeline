# P02 - Requirements Validation

**Version:** 3.0
**Stage:** P02 - Requirements Engineering
**Type:** Validation Prompt
**Project:** Notara
**Release:** MVP 3 — Sprint 3 (Del papel a la partitura digital: score image recognition, HU22–HU29), incremental over MVP 1 and MVP 2
**Output:** `ai-pipeline/outputs/02_requirements/REQUIREMENTS_VALIDATION.md`

## Change Log

| Version | Change |
|---|---|
| 1.0 | Validation of the MVP 1 requirements. |
| 2.0 | Incremental validation for MVP 2: coverage of HU11-HU19, reflection of DEC-201-DEC-218, preservation and superseding of MVP 1 IDs, conflict reporting, `team_backlog` source data allowed while planning fields stay null. |
| 2.1 | Removed state that belonged to a specific run (decision ranges, ID ranges, provisional estimates, open rules). The prompt now refers to the current content of its inputs (`DECISIONS_MVP2.md`, the latest upstream artifacts) so it stays valid when decisions are added. |
| 3.0 | MVP 3 incremental mode (Sprint 3), aligned with the course presentation: 8 stories HU22–HU29 (US-022–US-029), release header and Input B switched to `SPRINT_3_BACKLOG_INPUT.md`, course out-of-scope list and working-number mapping added; MVP 2 OMR exclusions limited to MVP 2 content. |

## 1. Purpose

Validate that `REQUIREMENTS.md` and `product_backlog.json` faithfully, completely and consistently transform the validated P01 vision, the Sprint 2 backlog and the MVP 2 decisions into testable, traceable, planning-ready requirements, preserving MVP 1.

## 2. Inputs

`REQUIREMENTS.md`, `product_backlog.json` (under validation); `PRODUCT_VISION.md`, `PRODUCT_VISION_VALIDATION.md`; `PROJECT_CONTEXT.md`; `SPRINT_2_BACKLOG_INPUT.md`; `DECISIONS_MVP2.md`; previous requirements (Git); `SYSTEM_PROMPT.md`. Missing input or unparsable JSON -> `BLOCKED`.

## 3. Role and integrity

Act as a **Senior Requirements Validation Auditor**. Do not edit inputs, add requirements, resolve conflicts or approve unsupported claims. Every finding has evidence, severity and a stable ID `REQ-VAL-2NN`.

## 4. Decision

Exactly one of `PASS`, `PASS_WITH_WARNINGS`, `FAIL`, `BLOCKED`.
Severity: `CRITICAL` (blocks planning or contradicts the approved product), `HIGH` (correction required before planning), `MEDIUM` (non-blocking, should be tracked), `LOW` (minor).

## 5. Checks

1. **Structure:** required Markdown sections, change log, superseded-items table; JSON shape and validity.
2. **MVP 1 preservation:** all MVP 1 IDs present; superseded items marked with the replacing ID and decision; MVP 1 content rules unchanged.
3. **Coverage:** each MVP 2 story (HU11 onward) has FR(s), one US (US-0NN = HU ID), Given/When/Then ACs covering happy path, validation, failure, limits and authorization where relevant.
4. **Fidelity:** each backlog AC is covered or its change is justified by a decision; no story narrowed or widened without a source.
5. **Decisions:** each decision in `DECISIONS_MVP2.md` with behavioral effect appears in an FR, NFR or BR; decision text not distorted; decisions added after a previous run are applied and the change is logged.
6. **Delegated definitions:** rules P02 had to define (difficulty, vocabulary) are concrete, labeled PROPOSAL and linked to an open question.
7. **Conflicts:** conflicts between backlog ACs, decisions, MVP 1 rules and existing capabilities are reported, not resolved silently.
8. **NFRs:** supported by sources; no invented targets; unspecified targets marked REQUIRES_DECISION.
9. **Exclusions:** (MVP 2 only: OMR, image uploads; in scope for MVP 3) roles, sung solfege, mixed MP3, server-side synthesis, file storage, other languages are not active requirements.
10. **Traceability:** HU -> FR -> US -> AC and P01 NEED/JTBD/IND; all references resolve.
11. **Cross-artifact consistency:** Markdown and JSON have the same stories, ACs, rules and links.
12. **Technical boundary:** no frameworks, endpoints, schemas, storage layout or infrastructure designed (citing a decided provider as a constraint is allowed).
13. **Planning boundary:** `priority`, `story_points`, `release`, `sprint` null and `assigned_developers` empty; `traceability.team_backlog` may record source MoSCoW/SP.

## 6. Report structure

```markdown
# P02 Requirements Validation Report
## 1. Validation Metadata
## 2. Executive Summary
## 3. Structural Validation (3.1 REQUIREMENTS.md, 3.2 product_backlog.json)
## 4. MVP 1 Preservation
## 5. MVP 2 Coverage and Fidelity (per HU)
## 6. Decision Reflection (all DEC-2NN)
## 7. Acceptance Criteria Audit
## 8. Business Rules, Edge Cases and Dependencies
## 9. Scope and Exclusions
## 10. Assumptions, Open Questions and Conflicts
## 11. Traceability and Cross-Artifact Consistency
## 12. Technical and Planning Boundary
## 13. Findings Matrix
| Finding ID | Severity | Category | Description | Evidence | Recommended Correction |
## 14. Readiness for P03
## 15. Final Decision
## 16. Auditor Integrity Statement
```

## 7. Transition

`PASS` or `PASS_WITH_WARNINGS` -> P03 Planning. `FAIL` or `BLOCKED` -> correct and re-validate.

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

- Exactly 8 MVP 3 stories (US-022–US-029), each with ≥1 AC, EPIC-008, release `MVP 3` and HU traceability.
- Every referenced ID defined in `REQUIREMENTS.md`; no duplicate AC IDs; superseded IDs listed.

**Output.** Append a dated `Run — MVP 3 (Sprint 3)` section or a `3.x` version row; never delete MVP 1/MVP 2 content or identifiers.
