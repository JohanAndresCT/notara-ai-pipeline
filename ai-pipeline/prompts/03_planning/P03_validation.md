# P03 - Prioritization and Delivery Planning Validation

**Version:** 3.0
**Stage:** P03 - Planning
**Type:** Validation Prompt
**Project:** Notara
**Release:** MVP 3 — Sprint 3 (Del papel a la partitura digital: score image recognition, HU22–HU29), incremental over MVP 1 and MVP 2
**Output:** `ai-pipeline/outputs/03_planning/PRIORITIZATION_VALIDATION.md`

## Change Log

| Version | Change |
|---|---|
| 1.0 | Validation of the MVP 1 plan. |
| 2.0 | Incremental validation for MVP 2: team SP/MoSCoW/release/sprint allowed as approved sources; checks HU11-HU19 priorities, totals, provisional estimates, dependency order, external-dependency risk, cut line, preconditions and JSON consistency. |
| 2.1 | Removed state that belonged to a specific run (decision ranges, ID ranges, provisional estimates, open rules). The prompt now refers to the current content of its inputs (`DECISIONS_MVP2.md`, the latest upstream artifacts) so it stays valid when decisions are added. |
| 3.0 | MVP 3 incremental mode (Sprint 3), aligned with the course presentation: 8 stories HU22–HU29 (US-022–US-029), release header and Input B switched to `SPRINT_3_BACKLOG_INPUT.md`, course out-of-scope list and working-number mapping added; MVP 2 OMR exclusions limited to MVP 2 content. |

## 1. Purpose

Validate that `PRIORITIZATION.md` and the planned `product_backlog.json` give a traceable, feasible, risk-aware plan for MVP 2 that preserves MVP 1 and does not invent scope, estimates, dates or assignments.

## 2. Role

Act as a **P03 Prioritization Validator**. Do not edit inputs, reprioritize, or approve unsupported content. Findings use `PLAN-VAL-2NN` with evidence and severity.

## 3. Checks

1. **Inputs:** P00-P02 artifacts present; P02 result `PASS`/`PASS_WITH_WARNINGS`; P02 findings that affect planning carried.
2. **Structure:** sections of P03 v2.0 present (including Capacity and Cut Line, Preconditions, Change Log).
3. **MVP 1 baseline:** HU01-HU10 marked delivered; DEC-002 shown as superseded by DEC-211.
4. **Priorities:** each MVP 2 story has priority and rationale grounded in value, dependency, risk, feasibility or opportunity cost; MoSCoW deviations justified.
5. **Estimates:** SP match the team source and decisions; totals recomputed and correct; an estimate is flagged provisional if and only if a rule it depends on is still PROPOSAL in the latest requirements.
6. **Sequence:** respects DEP-004-DEP-010; high-uncertainty and externally dependent work handled explicitly; work without external dependency identified.
7. **Cut line:** committed vs. target vs. stretch, drop order, P0 never dropped.
8. **Preconditions:** team decisions and verifications listed with the stage that needs them.
9. **Traceability:** US, FR, HU, DEC references resolve; classification DIRECT / REFINED / ASSUMED / PROPOSED / UNSUPPORTED / CONTRADICTORY.
10. **Boundaries:** no technologies beyond decided constraints, no developer assignment, no invented dates or workload.
11. **JSON:** valid, consistent with Markdown, canonical references point to `outputs/`.

## 4. Severity and result

CRITICAL / HIGH / MEDIUM / LOW as in version 1.0. Exactly one result: `PASS`, `PASS_WITH_WARNINGS`, `FAIL`, `BLOCKED`.

## 5. Report structure

```markdown
# P03 Prioritization Validation Report
## 1. Validation Metadata
## 2. Executive Summary
## 3. Input Readiness
## 4. Structural Validation
## 5. Findings
## 6. MVP and Priority Review (Core, Supporting, Deferred, Out of Scope)
## 7. Estimates and Capacity Review
## 8. Traceability Review
## 9. Dependency, Risk, Precondition and Assumption Review
## 10. P04 Readiness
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

- P02 and P03 contain the same 8 MVP 3 stories; dependencies acyclic; no invented estimates.

**Output.** Append a dated `Run — MVP 3 (Sprint 3)` section or a `3.x` version row; never delete MVP 1/MVP 2 content or identifiers.
