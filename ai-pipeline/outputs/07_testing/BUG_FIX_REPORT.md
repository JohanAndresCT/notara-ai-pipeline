# Informe de corrección de defecto - P07

> **Release vigente:** MVP 3 — Sprint 3 (*Del papel a la partitura digital*, HU22–HU29, fuente: presentación del curso). Las secciones `Run — MVP 3` / `Addendum — MVP 3` son la versión actual; el contenido anterior es historial preservado del MVP 1 y MVP 2.

## 1. Metadatos

- Proyecto: Notara
- Bug ID: `BUG-P07-204-01`
- Clasificación: `PRODUCT`
- Estado: `FIXED_AND_VERIFIED`
- Rama: `Arch-Front-end`; base fuente inspeccionada `fdb1f6b` (no representa un commit de estos cambios).
- Requisito: `FR-011`, `US-006`, `AC-015` en `ai-pipeline/artifacts/02_requirements/REQUIREMENTS.md`.
- Entorno: SQLite temporal por ejecución; no equivale a evidencia PostgreSQL.

## 2. Comando y fallo original

- Test: `E2E-UI-04`, eliminación de score del propietario.
- Comando original: desde `frontend/`, `npm run test:e2e -- --reporter=line`.
- Runtime: Chromium 156, Playwright 1.64.0, Vite y Django reales.
- Evidencia: Django registró `DELETE /api/v1/scores/7/` como `204 2`; Vite falló con `Parse Error: Expected HTTP/, RTSP/ or ICE/`; la página permaneció en `/scores/7` y mostró error de eliminación.
- La prueba directa de vista reprodujo `response.content == b'{}'` con status 204. El Django Test Client normaliza el cuerpo en la respuesta HTTP; por eso la regresión inspecciona la respuesta directa de la vista.
- Evidencia original transcrita en este informe; las ejecuciones posteriores reemplazaron los resultados transitorios de Playwright, por lo que el trace binario del fallo ya no está en `frontend/test-results/`.

## 3. Comportamiento esperado

`FR-011 / US-006 / AC-015` requieren que el propietario pueda eliminar su publicación y que deje de estar disponible en las vistas del producto. El contrato HTTP 204 requiere cuerpo vacío; después del éxito, la UI regresa al feed.

## 4. Causa raíz

En `backend/scores/views.py`, `score_detail_view` eliminaba el score y devolvía `JsonResponse({}, status=204)`, serializando dos bytes de JSON. El mismo patrón existía en `score_comment_detail_view`. El cuerpo indebido rompía el parseo del proxy Vite y la interacción de navegador.

## 5. Corrección aplicada

- Los dos endpoints DELETE usan ahora `HttpResponse(status=204)`, sin cuerpo.
- `backend/scores/tests.py` añade pruebas directas `test_delete_204_response_has_no_body` para score y comentario. Se mantienen las comprobaciones preexistentes de autorización, status y persistencia.
- El test E2E de logout espera ahora la redirección observable antes de navegar a una ruta protegida, evitando una carrera de navegación del propio test.
- `frontend/playwright.config.ts` asigna puertos dedicados y SQLite temporal por proceso; no reutiliza servidores existentes.
- No se modificó el contrato de rutas, la autorización ni la lógica de ownership.

## 6. Evidencia antes/después

Antes:

- Regresión directa nueva: 1 test falló, `b'{}' != b''`.
- E2E previo: 4/5 pasaron; el flujo DELETE falló y el proxy reportó error de parseo.

Después:

- Dos regresiones directas (DELETE score/comentario): `2/2 PASS`, `Found 2 test(s)`, `OK`, SQLite temporal.
- Caso E2E de eliminación aislado: `1/1 PASS`; Django registró `204 0` y el navegador regresó al feed.
- Suite backend completa: `python backend/manage.py test accounts scores --verbosity 1`, SQLite temporal, `88/88 PASS`, exit code 0 (`Ran 88 tests in 80.266s`). Las 86 pruebas previas siguen presentes y pasan; se añadieron dos regresiones.
- Suite E2E completa: desde `frontend/`, `corepack.cmd pnpm test:e2e -- --reporter=line`, Chromium 156, Django/Vite reales, SQLite temporal y puertos dedicados, `5/5 PASS`, exit code 0 (`22.9s`).

## 7. Riesgos y pendientes

- PostgreSQL: `NOT_RUN`; el resultado SQLite no acredita PostgreSQL.
- La implementación contiene un endpoint de borrado de comentarios aunque los requisitos/arquitectura lo excluyen del MVP (`AC-028` y regla de API de comentarios append-only). La corrección solo asegura una respuesta HTTP válida para la ruta existente; decidir/remediar esa discrepancia queda fuera de este defecto.
- CI/despliegue no se ejecutaron ni forman parte de esta tarea.

## 8. Estado y siguiente acción

`FIXED_AND_VERIFIED` para el defecto HTTP 204. No crear rama ni commit. Mantener P07 como verificado localmente con SQLite y dejar PostgreSQL como validación pendiente; no avanzar a CI/despliegue por esta solicitud.


---

## Run 2 — MVP 2 (prompts P07 v2.0, 2026-11-11)

- Estado: `NO_CONFIRMED_BUG`.
- Suites ejecutadas: backend 175 (SQLite y PostgreSQL), `tsc`, `vite build`, Playwright 9/9 — sin fallos.
- Incidencias de entorno observadas (no defectos de producto): el `.env` local apunta a PostgreSQL en el puerto 5433 (no levantado); se resolvió por variables de entorno de la corrida (`DJANGO_DB_ENGINE`), clasificación `ENVIRONMENT`, sin cambios de código.
- Defectos previos (`BUG-P07-204-01`) se mantienen `FIXED_AND_VERIFIED`; la regresión MVP 1 sigue pasando.
- Riesgos de proveedor ya mitigados en P06 (modelo Gemini 2.5 retirado para claves nuevas → `gemini-3.5-flash-lite`; voz de biblioteca ElevenLabs 402 → voz prefabricada) se registran como `PROVIDER` resueltos por configuración, sin debilitar fallbacks, cuotas, autenticación ni CSRF.

## Run — MVP 3 (Sprint 3), 2026-12-02 — P07_bug_fix v3.0

| ID | Síntoma | Causa raíz | Corrección | Verificación |
|---|---|---|---|---|
| BUG-301 | `test_run_omr_happy_path` y `test_run_omr_failed_measures` fallaban: 2 compases salían como 1. | `b74ffc9` exigía ≥ 2 barras para dividir por barras; con una sola barra caía al reparto por columnas. El objetivo del cambio (varios pentagramas) era legítimo: las barras se aplicaban solo por x y mezclaban sistemas. | `_group_into_measures` agrupa primero por pentagrama (y) y divide cada uno por sus propias barras (≥ 1); sin barras usa columnas. `SYSTEM_BARLINE_MARGIN = 60`. | Tests originales pasan sin cambiar aserciones + 2 tests nuevos (multi-pentagrama, sin barras). |
| BUG-302 | `test_deskew_small_angle` fallaba (residual 89,8°). | OpenCV ≥ 4.5 devuelve `minAreaRect` en [0, 90); el código asumía [−90, 0). En producción, una inclinación de −10° se leía como 80° y **no se enderezaba**; el helper del test leía una imagen recta como 89,8°. | `_normalize_rect_angle` lleva ambas convenciones a (−45, 45] en `preprocessing.py` y en el helper del test. | Test original pasa + test −10° + test de normalización. |
| BUG-303 | HU26/27 respondían siempre 503. | `gemini-3.5-flash-lite` rechaza `thinkingBudget: 0` (HTTP 400). | `thinkingLevel: "minimal"`. | 28/28 tests + llamada real 200. |
| BUG-304 | HU29 respondían siempre 503. | `ROBOFLOW_MODEL_ID=music-notation/1` no existe (HTTP 404). | `.env.example` → `music-score-detail/8`. | Llamada real 200. |

Ninguna aserción se debilitó.
