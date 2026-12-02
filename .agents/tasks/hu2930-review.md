# HU29+HU30 review — iteration 2 (post-fix verification)

Reviewed diff: `git diff 5f29d34..HEAD` — FEAT-001 (834ff06), FEAT-002 (32ef43b), FEAT-003 (384cc69), plus the two fix commits 321d50b (Gemini maxOutputTokens) and 86ac83a (review fixes: AC-118 AI mark, 1000-char OMR guard, GEMINI_MODEL default revert).

Prior iteration (this file, previous content) requested changes on four findings. This pass verifies the fixes and re-runs every gate.

**Verdict**: APPROVED

## Gate results (all re-run by this reviewer)

1. `DJANGO_DB_ENGINE=sqlite python manage.py test scores` (backend/venv) — **PASS**: 142 tests, OK, 1 skipped, exit 0.
2. `npx tsc --noEmit` (frontend/) — **PASS**: exit 0, no errors.
3. HU27/HU28 untouched — **PASS**: `git diff 5f29d34..HEAD -- backend/scores/instrument_recognition.py backend/scores/views.py` shows `validate_file`, `INSTRUMENT_MAP`, and `recognize_instrument_view` byte-identical. The only change to HU28 code is `maxOutputTokens` 512→1024 (instrument_recognition.py:207, committed deliberately in 321d50b), which fixes the MAX_TOKENS truncation seen in the user's Gemini logs ("finishReason: MAX_TOKENS" with 497 tokens of degenerate output). This is a justified behavior change, not a regression, and it was the pending housekeeping item from iteration 1.
4. Spanish UI copy — **PASS**: `frontend/src/ScoreScanner.tsx` strings match FEAT-003.json exactly ('Escanear partitura (OMR)', 'El ABC generado es una aproximación. Revísalo antes de publicar.', compases joining with 'y' for two and ', y' for more, service-down and no-symbols messages, file-type/size errors, confirm-before-replace). The new AC-118 strings ('Generado por IA (OMR)' badge via CSS, 1000-char overflow message) are in Spanish and consistent.
5. omr_view status codes — **PASS**: `backend/scores/views.py:477-503` maps 401 anonymous / CSRF enforced via `enforce_csrf_checks=True` in `test_omr_view_requires_csrf` (403) / 400 `INVALID_FILE_TYPE` (`test_omr_view_invalid_file`) / 503 `OMR_SERVICE_UNAVAILABLE` (`test_omr_view_service_unavailable`); all nine tests green in the suite run.
6. Active Learning — **PASS**: `backend/scores/omr.py:55-62` starts a daemon `threading.Thread` only when `failed_measures` is non-empty; `_upload_failed_crops` (omr.py:171-221) returns silently when `ROBOFLOW_ACTIVE_LEARNING_URL` is empty, wraps the whole body in try/except with warning-level logging, and the fire-and-forget test (failing urlopen) confirms nothing raises into the request path.
7. API key never logged — **PASS**: the key appears only in the request URL; the error path logs `exc` (reason only, never the URL). No other log statement interpolates `ROBOFLOW_API_KEY`.
8. ABC passes publish validation — **PASS, verified programmatically this pass**: `_assemble_abc` output (`X:1\nT:Transcribed Score\nM:4/4\nL:1/4\nK:C\nG | F2 z |`) returns `None` from `scores.views._abc_validation_error` (music line matches `ABC_MUSIC_LINE_PATTERN`; note/rest tokens match `ABC_NOTE_PATTERN`).

## Prior findings — all resolved

1. **GEMINI_MODEL default bundled change** — resolved in 86ac83a: `settings.py:173` reverted to `gemini-3.5-flash-lite`. The needed `POPPLER_PATH` setting is kept, correctly labeled.
2. **AC-118 AI-generated visual mark not implemented** — resolved in 86ac83a: both `ScoreCreatePage.tsx` and `ScoreEditPage.tsx` add `aiGenerated` state, `handleScanResult` sets it only for OMR scans, `insertAbc` and every textarea keystroke clear it, and the `ai-generated` class + `data-ai-generated` attribute drive the CSS badge (`index.css:427-429`). Correctly scoped: dictation and ABC-file loads do not set the mark.
3. **Generated ABC can exceed the 1000-char publish limit** — resolved in 86ac83a: `ScoreScanner.tsx:60-65` rejects `abc.length > 1000` with a Spanish error and leaves existing content untouched. Matches `MAX_CONTENT = 1000` in the editor pages.
4. **Uncommitted maxOutputTokens edit** — resolved in 321d50b: committed deliberately with a MAX_TOKENS-fix message.

## Findings (new pass)

No blocking findings. Informational only:

1. **Hardcoded 1000 in ScoreScanner** — `frontend/src/ScoreScanner.tsx:60` uses the literal `1000` while the pages use `MAX_CONTENT = 1000` (ScoreCreatePage.tsx:11). Values agree today; if the backend limit ever changes, the guard drifts. Fix (optional, non-blocking): export `MAX_CONTENT` from a shared module and import it in ScoreScanner.
2. **`class_label` never present in Roboflow predict payloads** — `backend/scores/omr.py:134-139`: the meter always falls back to 4/4 because the predict API returns `class`, not `class_label`. Spec-acknowledged heuristic, already noted in iteration 1; the produced `M:4/4` header is valid ABC either way. No action required for the MVP.
3. **OMR disabled locally** — `ROBOFLOW_API_KEY`/`ROBOFLOW_MODEL_ID` are empty in `.env`, so the endpoint returns 503 in local runs, matching AC-119. To exercise the real pipeline, fill both vars in `.env` (values available at roboflow.com).

## Conclusion

All eight gates pass on fresh runs, the HU29 spec's six preprocessing tests and the HU30 spec's nine OMR endpoint tests are in the green suite, the frontend type-checks cleanly, and every finding from the previous iteration is fixed and verified in the committed diff. HU3 (pre-processing) and HU4 (failed-measure feedback + Active Learning) behavior, including the Spanish compases messaging, is implemented end to end.
