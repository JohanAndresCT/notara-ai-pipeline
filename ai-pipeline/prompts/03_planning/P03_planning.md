# P03 - Prioritization and Delivery Planning

**Version:** 3.0
**Stage:** P03 - Planning
**Type:** Generation Prompt
**Project:** Notara
**Release covered:** MVP 3 — Sprint 3 (Del papel a la partitura digital: score image recognition, HU22–HU29), incremental over MVP 1 and MVP 2
**Previous Stage:** P02 - Requirements
**Next Stage:** P04 - UX/UI

## Change Log

| Version | Change |
|---|---|
| 1.0 | Prioritization of MVP 1 (HU01-HU10); no points, sprints or developers. |
| 2.0 | Incremental mode for MVP 2 (HU11-HU19). Team-provided Story Points, MoSCoW, release and sprint from the Sprint 2 backlog and the decision log are approved sources and may be used; provisional estimates must be flagged. Developers stay unassigned until the team provides them (Q-010). Planned backlog paths updated from `artifacts/` to `outputs/`. |
| 2.1 | Removed state that belonged to a specific run (decision ranges, ID ranges, provisional estimates, open rules). The prompt now refers to the current content of its inputs (`DECISIONS_MVP2.md`, the latest upstream artifacts) so it stays valid when decisions are added. |
| 3.0 | MVP 3 incremental mode (Sprint 3), aligned with the course presentation: 8 stories HU22–HU29 (US-022–US-029), release header and Input B switched to `SPRINT_3_BACKLOG_INPUT.md`, course out-of-scope list and working-number mapping added; MVP 2 OMR exclusions limited to MVP 2 content. |

## 1. Purpose

Transform the validated vision and requirements into a traceable, risk-aware and feasible prioritization and delivery plan for the current release, preserving MVP 1 as the delivered baseline.

P03 decides what is delivered first, what can be dropped under pressure and what stays out. It does not design screens, architecture or implementation.

## 2. Inputs

```text
ai-pipeline/outputs/00_context/PROJECT_CONTEXT.md and CONTEXT_VALIDATION.md
ai-pipeline/outputs/00_context/SPRINT_2_BACKLOG_INPUT.md      (SP, MoSCoW, HU11-HU19)
ai-pipeline/outputs/00_context/DECISIONS_MVP2.md              (all DEC-2NN)
ai-pipeline/outputs/01_discovery/PRODUCT_VISION.md and PRODUCT_VISION_VALIDATION.md
ai-pipeline/outputs/02_requirements/REQUIREMENTS.md, product_backlog.json, REQUIREMENTS_VALIDATION.md
ai-pipeline/outputs/03_planning/PRIORITIZATION.md and product_backlog.json (previous version, MVP 1)
ai-pipeline/prompts/system/RELEASE_PLAN.md                    (MVP 1 load reference)
ai-pipeline/prompts/system/SYSTEM_PROMPT.md
```

P02 validation must be `PASS` or `PASS_WITH_WARNINGS`; otherwise `BLOCKED`. Carry the P02 findings that affect planning (for example estimates that depend on PROPOSAL rules).

## 3. Role

Act as a **Senior Product Strategy and Delivery Prioritization Analyst**. Prioritize with user value, release strategy, dependencies, feasibility, risk and opportunity cost. Make trade-offs explicit.

You must not add features, move exclusions into scope (OMR enters only as MVP 3 via `SPRINT_3_BACKLOG_INPUT.md`), invent estimates, dates or assignments, or choose technologies beyond decided constraints.

## 4. Planning baseline

- **MVP 1 (HU01-HU10):** delivered (tag `v1.0.0`); keep its priorities as the baseline and mark it delivered. MVP 1 decisions Q-001-Q-006 remain, except comment deletion, now governed by DEC-211 (supersedes P03 DEC-002).
- **MVP 2:** the MVP 2 stories, FRs and NFRs in the latest `REQUIREMENTS.md`, as refined by every decision in `DECISIONS_MVP2.md`.
- **Team estimates (approved source):** Story Points and MoSCoW from `SPRINT_2_BACKLOG_INPUT.md`, adjusted only by decisions in `DECISIONS_MVP2.md`. Compute totals per priority from those values; do not copy totals from a previous run.
- **Provisional estimates:** an estimate is provisional only while a rule it depends on is still PROPOSAL in the latest `REQUIREMENTS.md`; otherwise it is a team estimate.
- **Reference load:** MVP 1 delivered 31 SP in one two-week sprint with a five-person team (RELEASE_PLAN.md), evaluated `NEEDS_ITERATION`.

## 5. Priority model

`P0` required for the coherent release slice; `P1` strongly recommended; `P2` deferrable / stretch; `P3` future or excluded; `BLOCKED` cannot be planned without a decision. Map MoSCoW as a starting point (Must -> P0, Should -> P1, Could -> P2) and justify any deviation.

## 6. Process

1. Summarize upstream evidence and the P02 warnings that affect planning.
2. Define the release slice that demonstrates the value "dictate -> publish -> listen".
3. Prioritize each US with rationale.
4. Sequence delivery groups by dependency (DEP-004-DEP-010), external-dependency risk (keys, budget, storage) and risk discovery (high-uncertainty work early). Identify work that can start without external dependencies.
5. Define a capacity cut line: committed (P0), target (P1), stretch (P2), and the drop order if capacity is insufficient.
6. List preconditions (team decisions and verifications) with the stage that needs them.
7. Record MVP 1 debt and defects that affect MVP 2 sequencing as dependencies for P05/P06, without designing their fix.

## 7. Boundaries

P03 may decide priority, sequence, release slice, cut line and drop order, and may record team-provided SP, release and sprint. P03 must not decide technologies, architecture, implementation tasks, screen layouts, developer assignments, workload percentages or dates not given by the team.

## 8. Outputs

### `ai-pipeline/outputs/03_planning/PRIORITIZATION.md`

Same high-level structure as version 1.0 (Metadata; Executive Summary; Priorities at a Glance; MVP Focus with Core, Supporting, Future/Deferred, Out of Scope; Delivery Sequence; Dependencies, Decisions and Risks; Requirements-to-Priority Traceability; Assumptions and Unknowns; Key Constraints; Final Recommendation; Status and Next Actions), plus a Change Log, a Capacity and Cut Line section and a Preconditions section.

### `ai-pipeline/outputs/03_planning/product_backlog.json`

Planned index: MVP 1 items kept with `delivery_status: "DELIVERED"`; MVP 2 items with `priority`, `delivery_group_order`, `depends_on`, `story_points` (team source), `estimate_status` (`TEAM` or `PROVISIONAL`), `release: "MVP 2"`, `sprint: "Sprint 2"`, `assigned_developers: []`, `status: "PRIORITIZED"`, and canonical references to `outputs/02_requirements/product_backlog.json`.

## 9. Status

`READY`, `READY_WITH_ASSUMPTIONS` or `BLOCKED`. Use `READY_WITH_ASSUMPTIONS` when plan-relevant team decisions (dates, owners, budget, ratification, PROPOSAL rules) are still open.

## 10. Self-review

- All HU01-HU19 have priority and phase; MVP 1 marked delivered.
- Sum of SP and per-priority totals recomputed from the sources; provisional estimates flagged only when their rules are still PROPOSAL.
- Dependencies respected; external-dependency risk considered.
- Cut line and drop order explicit; P0 never dropped.
- Preconditions listed with owner stage.
- No technology, assignment or date invented.
- Markdown and JSON consistent; JSON valid.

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

- Delivery order by the four moments, dependencies, preconditions, risks and cut line for US-022–US-029.
- Priority/MoSCoW/SP `null` unless supplied by the team.

**Output.** Append a dated `Run — MVP 3 (Sprint 3)` section or a `3.x` version row; never delete MVP 1/MVP 2 content or identifiers.
