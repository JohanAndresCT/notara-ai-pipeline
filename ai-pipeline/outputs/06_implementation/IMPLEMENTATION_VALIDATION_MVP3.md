# Implementation Validation — MVP 3 / Sprint 3

| Field | Value |
|---|---|
| Validator | `P06_code_review.md` v2.0 (as-built evidence review) |
| Date | 2026-12-02 |
| Overall result | `PASS_WITH_WARNINGS` |
| Execution status | `PARTIAL` (US-024 not implemented; no real-photo accuracy corpus) |
| DoD status | `PENDING_REVIEW` |

## 1. Results by story

| Story | AC | Result | Evidence |
|---|---|---|---|
| US-022 | AC-121–AC-125 | PASS_WITH_WARNINGS | `US-022_IMAGE_RECOGNITION_VALIDATION.md`; live run 2026-12-02: `demo/partituras/01_estrellita.png` → 200, ABC identical to the source melody (8/8 measures). |
| US-023 | AC-126–AC-129 | PASS_WITH_WARNINGS | `US-023_RECOGNITION_REPORTS_VALIDATION.md`. |
| US-024 | AC-130 | NOT_RUN | Not implemented (Q-036). |
| US-025 | AC-131–AC-132 | PASS | `tests_publish_recognized.py` (4 tests): recognised → edited → published through US-004; no recognition data attached. |
| US-026 | AC-097–AC-102 | PASS | 28/28 tests in `tests_recognize_instrument.py`; live run → 200 `{"instrument": "Piano", "title": "Estrellita"}` after the Gemini `thinkingLevel` fix. |
| US-027 | AC-103–AC-108 | PASS | `US-028_METADATA_EXTRACTION_VALIDATION.md`; same live run. |
| US-028 | AC-109–AC-113 | PASS | 8/8 tests after BUG-302 fix (OpenCV ≥ 4.5 angle convention; −10° tilts were not corrected). |
| US-022 (OMR path) + US-029 | AC-114–AC-120 | PASS_WITH_WARNINGS | 11/11 tests after BUG-301 fix (grouping per staff system). Live run → 200; accuracy on real photos not measured. |
| US-029 | AC-133–AC-134 | PASS_WITH_WARNINGS | Live run returns `failed_regions` with pixel boxes; review `hu31-review.json` APPROVED. Canvas overlay not exercised in an automated browser test. |

## 2. Test runs (2026-12-02, local, SQLite)

| Suite | Result |
|---|---|
| `manage.py test scores` (before fixes) | 169 tests — 3 failures, 1 skipped |
| `manage.py test scores` (after P07 run, 2026-12-02) | 177 tests — **0 failures**, 1 skipped |
| `manage.py test scores.tests_recognize_instrument` (after Gemini fix) | 28 tests — OK |
| API smoke `demo/probar_hu_mvp3.py` with real Roboflow + Gemini | recognize-image 200 · omr 200 · recognize-instrument 200 |

## 3. Findings

| ID | Severity | Finding | Status |
|---|---|---|---|
| VAL-301 | High | `gemini-3.5-flash-lite` rejected `thinkingBudget: 0` (HTTP 400) → US-026/027 always 503. | Fixed (`thinkingLevel: "minimal"`). |
| VAL-302 | High | `ROBOFLOW_MODEL_ID=music-notation/1` does not exist (HTTP 404) → US-029 always 503. | Fixed (`music-score-detail/8` in `.env.example`). |
| VAL-303 | High | Production image lacked `libgl1`/`libglib2.0-0`; `import cv2` would crash `scores.views` and the whole backend on Railway. | Fixed (commit `4ecb0c8`); not yet deployed. |
| VAL-304 | Medium | 3 failing tests (2 OMR grouping, 1 deskew). | Fixed in P07 (BUG-301, BUG-302). |
| VAL-305 | Medium | OMR accuracy is low: on a clean synthetic score 11/12 measures had confidence < 0.60 (0.42–0.68). HU22 recognised the same score exactly. | Open — accepted as draft-only (BR-037) with HU29 overlay. |
| VAL-306 | Low | No real-photo corpus or device (mobile camera) acceptance for HU22. | Open. |
| VAL-307 | Low | US-025 lacks an end-to-end recognition → publish test. | Fixed at API level (`tests_publish_recognized.py`); browser E2E still open. |
| VAL-308 | High | Merge `9542212` removed `ScoreScanner` from the create/edit forms: the OMR path of US-022 and the US-029 overlay were deployed in the backend but unreachable in the UI (production bundle lacked "Escanear partitura (OMR)"). | Fixed in `c0bbf0c` and redeployed 2026-12-02; production bundle now contains the scanner and overlay strings. |

## 4. Verdict

Of the 8 official stories: 4 implemented (US-022, US-025, US-026, US-029), 3 partial against the course wording (US-023 side-by-side review, US-027 tonality, US-028 background crop) and 1 not implemented (US-024, Q-036). Release requires deploying VAL-303 and recording real-photo acceptance evidence (VAL-304 fixed on 2026-12-02).
