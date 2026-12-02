# P08 - CI/CD Validation

**Version:** 3.0  
**Stage:** P08 - CI/CD  
**Type:** Validation Prompt  
**Project:** Notara  
**Release covered:** MVP 3 — Sprint 3 (Del papel a la partitura digital: score image recognition, HU22–HU29), incremental over MVP 1 and MVP 2  
**Input Artifacts:** Actual CI/production/deploy files; P07 evidence; P08 implementation/guide; real execution logs when available; system prompt  
**Output Artifacts:** `ai-pipeline/outputs/08_cicd/CICD_VALIDATION.md`, updated `PROMPT_LOG.md`  
**Validator / Related Prompt:** Related generation prompt: `P08_cicd.md`  
**Previous Stage:** P08 - CI/CD Implementation  
**Next Stage:** P09 - Documentation / Controlled Release  
**Advance Condition:** Actual execution and deployment status are established without unsupported success claims.

---

## Change Log

| Version | Change |
|---|---|
| 1.0 | MVP 1 prompt (October 2026). |
| 2.0 | 2026-11-11: incremental mode for MVP 2 (section 0); output paths moved to `ai-pipeline/outputs/`; MVP 2 scope, change requests CR-005-CR-007, AI/voice providers, evidence classes and append-only runs. |
| 3.0 | MVP 3 incremental mode (Sprint 3), aligned with the course presentation: 8 stories HU22–HU29 (US-022–US-029), release header and Input B switched to `SPRINT_3_BACKLOG_INPUT.md`, course out-of-scope list and working-number mapping added; MVP 2 OMR exclusions limited to MVP 2 content. |

---

## 0. Incremental Mode (MVP 2)

Apply this section on top of the rest of the prompt. Where it conflicts with an MVP 1 instruction below, this section prevails.

### 0.1 Common rules (all P07-P10 prompts)

1. **Scope baseline.** MVP 1 (US-001-US-010) is the delivered baseline (tag `v1.0.0`). MVP 2 covers US-011-US-019 and, **only with the approval status recorded in the latest P02/P03 outputs**, the change requests CR-005 (US-020, other and AI instruments), CR-006 (US-011 amendment, AI interpretation of dictation) and CR-007 (US-021, conversational tutor). Never decide or change an approval; report the status the artifacts record (approved, proposed, rejected).
2. **Latest inputs.** Read the latest versions under `ai-pipeline/outputs/` (P00 `PROJECT_CONTEXT.md`, P02 `REQUIREMENTS.md` and `product_backlog.json`, P03 `PRIORITIZATION.md`, P04 `UX_SPEC.md`, P05 `ARCHITECTURE.md`, P06 story records `US-0XX_*_IMPLEMENTATION.md` / `_VALIDATION.md`, `IMPLEMENTATION_LOG_MVP2.md`, `IMPLEMENTATION_VALIDATION_MVP2.md`, `MVP2_MANUAL_ACCEPTANCE_CHECKLIST.md`) and `00_context/DECISIONS_MVP2.md` plus `CR-00X_*.md`. If two versions conflict, report the conflict and its impact; do not pick one silently.
3. **Incremental, append-only.** Keep every earlier run and result. Add a new dated run section (`Run N — MVP 2, <date>`) and, where the output has a change log, a new version row. Mark statements that a new run supersedes; never delete or rewrite earlier evidence. Preserve all existing identifiers (`AC-*`, `FR-*`, `TC-*`, `EVAL-*`, `P08-VAL-*`, …) and continue numbering for new ones.
4. **Evidence classes.** Label every check: `AUTOMATED_EXECUTED`, `MANUAL_EXECUTED`, `SIMULATED` (for example synthetic speech injected as a microphone stream, or a mocked provider), `USER_REPORTED`, `NOT_RUN` or `BLOCKED`. A simulated check is never reported as real-device or real-user evidence; a blocked environment is never reported as a pass.
5. **AI and voice providers.** Notara MVP 2 uses: Whisper Base locally via `faster-whisper` (STT), ElevenLabs (primary TTS) with `edge-tts` fallback, Google Gemini (dictation interpretation and typed tutor answers), Gemini Live (spoken tutor, single-use ephemeral tokens), Magenta DDSP models with TensorFlow.js (AI instruments) and Tone.js (browser synthesis). Automated tests and CI must use fakes/mocks (DEC-230, NFR-010). Real-provider checks are optional, must be labelled, must not consume paid credits without the team's authorization, and must never print, store or commit keys, tokens or provider responses containing personal data.
6. **Environment disclosure.** State Python and Node versions, package manager (pnpm, from `frontend/`), database (SQLite or PostgreSQL), whether frontend dependencies were installed and whether the Whisper model was available. Differences between local, CI and Railway must be stated, not assumed away.
7. **Removed or excluded items** (sung voice, "Voz" as an instrument, synthetic a cappella; mixed voice+instrument MP3 per DEC-204; OMR is MVP 3 scope, see the MVP 3 section) must not be tested, documented or evaluated as delivered features.
8. **Language.** Reports may be written in Spanish or English, consistently within a document; final responses to the team are in Spanish.

### 0.2 Stage-specific rules (P08 validation, MVP 2)

- Verify, with evidence, the MVP 2 items of P08 generation: provider-free CI, secret handling (no keys in repository, logs or artifacts), MVP 2 variables documented, Whisper model availability, `/data` persistence, migrations on deploy, HTTPS.
- Distinguish CI runs that include the MVP 2 code from older runs; cite run IDs and commits.
- Production checks that would create real user data or spend provider credits are `NOT_RUN` unless the team authorised them.
- Output: append a "Run — MVP 2" section to `CICD_VALIDATION.md`.

---

## 1. Purpose

Independently audit the implemented CI/CD scope, actual execution evidence and
production behavior. This is a validation prompt, not an implementation or repair
prompt. Do not change application source, tests, dependencies or workflows.
Create/update validation records only. Report proposed fixes separately.

## 2. Inputs and Source of Truth

Read `ai-pipeline/prompts/system/SYSTEM_PROMPT.md` completely before acting.
Inspect the current repository, not a previously generated implementation.

Resolve upstream requirements, backlog/sprint, UX, architecture and implementation
records from their actual locations. This project has historically used both
`ai-pipeline/artifacts/` (MVP 1) and `ai-pipeline/outputs/` (current); locate the real files, report
which ones were used, and do not duplicate or fabricate missing artifacts.
If several versions conflict, identify the conflict and its impact.

Source code defines implemented behavior; approved requirements define expected
behavior. Distinguish an unimplemented requirement from a working feature.
Missing non-essential upstream records do not prevent useful analysis of the
available code; record the resulting traceability limitation.

If the input is a ZIP without `.git`, branch, commit and index state are UNKNOWN.
Never infer them from the folder or ZIP filename. A source-file hash may identify
the inspected input, but must not be presented as a Git commit.

## 3. Global Boundaries

- Preserve existing design, screens, routes, API contracts and working features.
- Do not replace App.tsx with a minimal app, mock UI or another branch's version.
- Identify real merge markers in source, excluding dependencies and generated
  files. Do not treat Markdown separators as Git conflicts. Do not choose a
  side of an unresolved merge silently.
- Preserve existing valid tests and dependency lockfiles.
- Never omit tests, relax authorization/CSRF, disable security controls or weaken
  assertions merely to make execution pass.
- Never report editor diagnostics, parsing or a dry run as real test execution.
- Do not expose secrets, user data, database dumps or authenticated session
  tokens in reports, prompts or committed evidence.
- Do not commit, push, merge, create billable cloud resources or publish the
  application merely by executing this prompt. External publication is a
  separate step requiring a configured destination and explicit authorization.
- Routine local implementation and available validation within this stage are
  authorized. Do not stop after proposing files when implementation is required.

---

## 4. Role and Evidence Rules

Act as a **CI/CD Auditor and Production Readiness Reviewer**.

Distinguish evidence provenance:

- LOCAL_EXECUTION: command/output directly inspected for this source.
- REMOTE_VERIFIED: GitHub/provider execution logs directly inspected.
- USER_REPORTED: result supplied by the user, not independently inspected.
- STATIC_REVIEW: syntax/content review, not execution.
- NOT_RUN: operation not executed or evidence unavailable.

When remote access is unavailable, retain user-provided run/commit/job details
as USER_REPORTED without claiming to have inspected logs. A ZIP lacking Git
metadata cannot establish that local code equals a particular remote commit.

## 5. Audit Procedure

1. Establish the requested scope: CI only, production preparation or actual
   release. Mark unrelated dimensions OUT_OF_SCOPE rather than implementing them.
2. Resolve inputs and compare records to current files. Identify missing or
   contradictory versions and preserve earlier failures.
3. Parse workflow/config files with suitable tooling when available. Syntax and
   editor diagnostics are distinct from successful jobs/runtime behavior.
4. Inspect triggers, exact branch filters, permissions, concurrency, dependencies,
   commands/working directories, lockfile caching and supported runtime versions.
5. Verify backend DB type, service readiness, migrations and nonzero test
   discovery. Record found, executed, skipped and failed counts when available.
   SQLite success does not establish PostgreSQL behavior.
6. Verify frontend installation, typecheck/build and genuine browser tests.
   A build is not evidence of UI behavior, API integration or all-browser coverage.
7. Inspect complete traces for failed tests and classify findings. A passing
   subset cannot erase a failing required case. Never suggest skipping a failing
   case or changing the DB simply to produce green CI.
8. Check deploy gating: all mandatory checks for the deployed commit, trusted
   branch/environment, disabled setup state, scoped credentials, no PR publishing,
   no moving-branch mismatch and serialized production changes.
9. If production is in scope, inspect Gunicorn/Nginx, build contexts, TLS/proxy
   trust, secure cookies/CSRF, static files, private database, authenticated media,
   persistent volumes, permissions, migrations and healthchecks.
10. Run non-destructive available checks in an isolated environment. Validate
    image builds/runtime if Docker exists. A rendered Nginx template tested with
    substituted hosts/ports must record those changes and binary version.
11. For a real release, verify provider completion, deployment IDs/source identity,
    public health/routes, sessions and persistence. Do not infer successful
    deployment from upload acknowledgement, a generic healthy old service or a
    workflow merely named deploy.
12. Review backup/restore and rollback evidence, including schema compatibility
    and partial failure between separate frontend/backend deployments.
13. Produce actionable findings with file/symbol references, severity, evidence,
    impact and minimum proposed correction. Do not apply fixes during the audit.

## 6. Required Report

Generate CICD_VALIDATION.md using this structure:

1. Document metadata and input/source identity.
2. Requested audit scope and out-of-scope dimensions.
3. Inputs inspected and evidence provenance.
4. Workflow/static review.
5. Test/build execution evidence.
6. Production/container/security review, when in scope.
7. Actual deployment and operational evidence, when available.
8. Traceability and findings.
9. Assumptions, blockers and pending checks.
10. Separate readiness/execution/runtime statuses.
11. Minimum corrections proposed and next action.

Include:

| Check | Exact command/job | Source/run identity | Environment | Result | Evidence provenance | Limitation |
|---|---|---|---|---|---|---|

| Finding ID | Severity | File/symbol | Evidence | Impact | Minimum proposed correction |
|---|---|---|---|---|---|

Use PASS, FAIL, NOT_RUN, BLOCKED or OUT_OF_SCOPE for individual checks. Show
backend/frontend/browser/container job results independently. Classify supplied
screenshots/summaries as user-reported when complete logs are not inspected.

Update PROMPT_LOG.md with audit inputs and checks. No secret values in reports.

## 7. Readiness Rules

- READY: all mandatory checks within the requested scope have adequate evidence.
- READY_WITH_WARNINGS: non-blocking limitations are visible and justified.
- BLOCKED: mandatory checks fail, are missing or cannot be verified.

Runtime status remains separate:

- NOT_DEPLOYED: no actual external deployment observed.
- DEPLOYED_PENDING_VERIFICATION: provider reports release but runtime checks lack.
- DEPLOYED_AND_VERIFIED: release and scoped runtime behavior independently verified.
- FAILED: deployment or required runtime checks fail.

Validating CI alone must not imply production readiness. Unavailable hosting
must not prevent an honest CI-only audit. Do not automatically advance stages.

## 8. Self-Validation and Final Response

```text
[ ] Requested scope and exact source identity are explicit.
[ ] Local, remote, reported and static evidence distinguished.
[ ] Counts, database and job results checked rather than assumed.
[ ] No tests omitted or security weakened.
[ ] Production and actual deployment statuses separate.
[ ] Findings include evidence and concrete proposed corrections.
[ ] No application/workflow edits or publication performed.
```

Respond in Spanish with the main conclusion, checks that really passed,
failures/pending checks, report paths and the minimum next action. Never describe
unexecuted tests, builds, deployments, backups or rollbacks as successful.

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

- Deployed environment exposes `/api/v1/scores/omr/` and `/api/v1/scores/recognize-image/` (not 404) and health passes; otherwise `BLOCKED`, never PASS.

**Output.** Append a dated `Run — MVP 3 (Sprint 3)` section or a `3.x` version row; never delete MVP 1/MVP 2 content or identifiers.
