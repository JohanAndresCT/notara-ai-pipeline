# P05 - Software Architecture Validation

**Version:** 3.0
**Stage:** P05 - Architecture
**Type:** Validation Prompt
**Project:** Notara
**Release:** MVP 3 — Sprint 3 (Del papel a la partitura digital: score image recognition, HU22–HU29), incremental over MVP 1 and MVP 2
**Output:** `ai-pipeline/outputs/05_architecture/ARCHITECTURE_VALIDATION.md`

## Change Log

| Version | Change |
|---|---|
| 1.0 | Prompt files were empty when MVP 1 was validated; validation was done directly against P00-P04. |
| 2.0 | Validation prompt for the MVP 2 architecture addendum. |
| 2.1 | Removed state that belonged to a specific run (decision ranges, ID ranges, provisional estimates, open rules). The prompt now refers to the current content of its inputs (`DECISIONS_MVP2.md`, the latest upstream artifacts) so it stays valid when decisions are added. |
| 3.0 | MVP 3 incremental mode (Sprint 3), aligned with the course presentation: 8 stories HU22–HU29 (US-022–US-029), release header and Input B switched to `SPRINT_3_BACKLOG_INPUT.md`, course out-of-scope list and working-number mapping added; MVP 2 OMR exclusions limited to MVP 2 content. |

## 1. Purpose

Validate that the architecture addendum satisfies the MVP 2 requirements, plan and UX handoff with the smallest sound change to the delivered system, keeps security and privacy server-side, and does not overreach scope or invent targets.

## 2. Role

Act as a **Senior Architecture Reviewer**. Do not edit inputs. Findings use `ARCH-VAL-2NN` with evidence and severity. Verify claims about the as-built baseline against the repository.

## 3. Checks

1. Inputs present; P02-P04 results acceptable; upstream warnings carried.
2. As-built baseline accurate (spot-check code, settings, deployment).
3. Coverage: every MVP 2 FR and NFR in the latest requirements has a design response; every MVP 2 story is mapped.
4. P04 handoff needs satisfied or conflict reported; open P04 findings that affect architecture addressed.
5. Every decision in `DECISIONS_MVP2.md` respected; external services limited to decided ones; deviations reported as conflicts; conflicts resolved by later decisions shown as resolved.
6. ADRs give rationale, alternatives, trade-offs, status and revisit triggers.
7. Data model and API: ownership, deletion, quotas, cache, error codes consistent with UX messages.
8. Security and privacy: secrets, upload validation, protected media, retention, logging without personal content.
9. Runtime: workers, timeouts, failure handling; no server errors for expected provider failures.
10. Deployment/CI: environment variables, storage persistence risk, tests independent of paid or online providers.
11. Scope: no new capabilities, no unjustified infrastructure, no invented targets, no people or dates.
12. Traceability and P06 handoff consistent with P03 groups.

## 4. Result

CRITICAL / HIGH / MEDIUM / LOW. Exactly one of `PASS`, `PASS_WITH_WARNINGS`, `FAIL`, `BLOCKED`. P06 readiness: `YES`, `YES_WITH_REVIEW_GATES`, `NO`.

## 5. Report structure

```markdown
# P05 Architecture Validation Report
## 1. Validation Metadata
## 2. Executive Summary
## 3. Input Readiness
## 4. As-Built Baseline Verification
## 5. Requirements and UX Coverage
## 6. Technology and Architecture Decision Review
## 7. Security, Data Integrity, Privacy and Runtime Review
## 8. Scope and Planning Boundary Review
## 9. Findings
## 10. P06 Readiness
## 11. Final Decision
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

- Every slide-9 stage maps to a component; every endpoint maps to an official story; no key reaches the frontend; Dockerfile matches.

**Output.** Append a dated `Run — MVP 3 (Sprint 3)` section or a `3.x` version row; never delete MVP 1/MVP 2 content or identifiers.
