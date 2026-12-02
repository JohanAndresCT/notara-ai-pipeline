
## Run 2 — MVP 2 (prompts P10 v2.0, 2026-11-11)

- `prompts/10_evaluation/P10_evaluation.md` v2.0 → `MVP_EVALUATION.md` Run 2, `eval_metrics.json` v2.0 (`mvp2`, `history`). Verdict `NEEDS_ITERATION`.
- `prompts/10_evaluation/P10_validation.md` v2.0 → `P10_VALIDATION.md` Run 2: PASS.

## MVP 3 — Reconciliación del Sprint 3 (2026-12-02)

- Pipeline reconciliado con el código del MVP 3 (OMR / reconocimiento de imágenes), resolviendo el *pipeline gate* registrado en P06.22–P06.25.
- Run 3 en `MVP_EVALUATION.md` y clave `mvp3_run` en `eval_metrics.json`: `NEEDS_ITERATION`, (corregido: 4 implementadas, 3 parciales y 1 sin implementar de 8 HU oficiales), 3 tests fallando, sin despliegue.
- No se inventaron prioridades, Story Points ni aprobaciones formales; (Corregido 2026-12-02 con la presentación del curso: HU26 = *Sugerir instrumento*; el MVP 3 son 8 HU, HU22–HU29.)

## Ejecución del pipeline v3.0 — MVP 3 (2026-12-02)

- P10_validation v3.0: Run 3 consistente con P06/P07 (177 tests, 0 fallos). `PASS_WITH_WARNINGS`.
- Prompts expandidos a v3.0 (`MVP 3 incremental mode`); `SYSTEM_PROMPT.md` regla 9.

## Alineación con la presentación del curso — MVP 3 (2026-12-02)

- Fuente oficial: presentación *Proyecto Integrador II · MVP 3 — Notara* → `00_context/SPRINT_3_BACKLOG_INPUT.md` (8 HU, HU22–HU29).
- Encabezados de prompts y outputs pasan de *Release: MVP 2* a *MVP 3 — Sprint 3*; Input B de P00 = `SPRINT_3_BACKLOG_INPUT.md`.
- Renumeración: "HU27"→HU26 (instrumento), "HU28"→HU27 (metadatos), "HU29"→HU28 (preparar imagen), "HU30"+"HU31"→HU29 (incertidumbre; la conversión OMR pasa a HU22). IDs de AC/FR preservados.
- Brechas registradas frente al curso: tonalidad (AC-135), recorte de fondo (AC-136), vista lado a lado (AC-137), métricas de la diapositiva 11 (Q-037).
