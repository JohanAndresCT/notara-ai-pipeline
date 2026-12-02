# P06 — Implementation Validation (Code Review)

**Version:** 3.0
**Stage:** P06 — Implementation
**Type:** Validation Prompt
**Project:** Notara
**Release:** MVP 3 — Sprint 3 (Del papel a la partitura digital: score image recognition, HU22–HU29), incremental over MVP 1 and MVP 2
**Related Generation Prompt:** `ai-pipeline/prompts/06_implementation/P06_implementation.md` (v2.0)
**Next Stage:** P07 — Testing

## Change Log

| Version | Change |
|---|---|
| 1.0 | Validated the MVP 1 architecture foundation (`IMPLEMENTATION_VALIDATION.md`). Per-story validations were run with ad hoc prompts. Paths used `artifacts/`. |
| 2.0 | Adds **story mode** (one report per story, `US-0XX_<NAME>_VALIDATION.md`) alongside foundation mode; paths moved to `outputs/`; checks against the latest P02-P05 artifacts and `DECISIONS_MVP2.md`. |
| 3.0 | MVP 3 incremental mode (Sprint 3), aligned with the course presentation: 8 stories HU22–HU29 (US-022–US-029), release header and Input B switched to `SPRINT_3_BACKLOG_INPUT.md`, course out-of-scope list and working-number mapping added; MVP 2 OMR exclusions limited to MVP 2 content. |

---

## 1. Purpose

Review whether an implementation increment correctly and safely delivers what the approved artifacts specify, with real evidence, without redesigning the architecture or adding scope. This is a review, not a repair: do not change the code under review; report findings.

## 2. Modes and outputs

| Mode | Input under review | Output |
|---|---|---|
| Foundation | Foundation section of `IMPLEMENTATION_LOG_MVP2.md` and the related code | `ai-pipeline/outputs/06_implementation/IMPLEMENTATION_VALIDATION_MVP2.md` |
| Story | `US-0XX_<NAME>_IMPLEMENTATION.md`, its story prompt and the related code | `ai-pipeline/outputs/06_implementation/US-0XX_<NAME>_VALIDATION.md` |

## 3. Role

Act as a **Senior Code Reviewer and Implementation Validator**. Read the actual code, not only the record. Re-run checks when possible; mark claims you could not reproduce as `NOT_REPRODUCED`. Findings use `IMPL-VAL-<story>-NN` with severity, evidence and recommendation.

## 4. Story-mode checks

1. **Inputs:** story prompt, record, P02 story/ACs, P03 priority and preconditions, P04 flows/messages, P05 components/contracts, decisions.
2. **Acceptance criteria:** each canonical AC → PASS / PASS_WITH_LIMITATION / NOT_VERIFIED / FAIL / NOT_IMPLEMENTED, with the verification procedure and evidence.
3. **Requirements and decisions:** FR/BR/DEC reflected in code; no silent narrowing or widening.
4. **Architecture conformance:** components, endpoints, error codes, adapters and runtime choices match P05 (or recorded conflicts).
5. **UX conformance:** flows, states, exact message copy, accessibility (keyboard, live regions, explanations for disabled controls), responsive behavior.
6. **Security and privacy:** authentication, CSRF, server-side validation, upload checks, retention, logging, no secrets in the client.
7. **Code quality:** repository conventions, error handling, resource cleanup (e.g. media streams, timers), no dead code, dependencies justified and pinned.
8. **Verification evidence:** tests, typecheck, build, browser and device checks; what was not run.
9. **Scope boundary:** no unapproved features; deviations recorded as findings.
10. **Record and logs:** the record matches the repository; implementation log and PROMPT_LOG updated.

## 5. Severity and result

- **CRITICAL** — security/privacy breach, data loss, or the story cannot work.
- **HIGH** — an AC fails or a required behavior is missing; must be fixed before P07.
- **MEDIUM** — limitation or unverified area that affects acceptance; track before release.
- **LOW** — minor quality, wording or documentation issue.

Overall result: `PASS`, `PASS_WITH_WARNINGS`, `FAIL` or `BLOCKED`.
Execution status: `COMPLETE` (all ACs verified) or `PARTIAL` (some ACs not verified).
DoD status: `DONE`, `PENDING_REVIEW` or `NOT_DONE`.

## 6. Story validation report — structure

```markdown
# P06.N US-0XX <Title> Validation Report
## 1. Validation Metadata (validator, date, prompt versions, record reviewed, commits/branch, overall result, execution status, DoD status)
## 2. Executive Summary
## 3. Source and Decision Readiness
## 4. Acceptance Criteria Results
## 5. Architecture and Contract Review
## 6. UX, Accessibility and Responsive Review
## 7. Security, Privacy and Code Quality Review
## 8. Automated and Manual Verification
## 9. Findings
| ID | Severity | Finding | Evidence | Impact | Recommendation |
## 10. Definition of Done
## 11. Final Decision
```

## 7. Transition

A story with `PASS` or `PASS_WITH_WARNINGS` (no HIGH/CRITICAL) may proceed to P07 for release-level testing. `FAIL` returns to P06 story mode; `BLOCKED` needs a team decision.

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

- Validate US-022–US-029 against their AC with evidence classes in `IMPLEMENTATION_VALIDATION_MVP3.md`; report the known gaps explicitly.

**Output.** Append a dated `Run — MVP 3 (Sprint 3)` section or a `3.x` version row; never delete MVP 1/MVP 2 content or identifiers.
