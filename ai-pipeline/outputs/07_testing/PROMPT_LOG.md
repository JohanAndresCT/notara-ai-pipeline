# Registro de prompt - P07

## 1. Identidad del prompt

- Prompt del sistema: `ai-pipeline/prompts/system/SYSTEM_PROMPT.md`
- Prompt de generación: `ai-pipeline/prompts/07_testing/P07_test_generation.md`
- Ruta del repositorio abierto: `c:\Users\aleja.DESKTOP-J7B21IN\OneDrive\Desktop\notara-ai-pipeline\notara-ai-pipeline`
- Rama actual confirmada: `Arch-Front-end`
- Etapa: `P07 - Testing`

## 2. Alcance del prompt

El prompt pedía:

- Revisar el sistema y el plan de pruebas ya generado.
- Ejecutar la línea base de pruebas antes de añadir evidencia adicional.
- Ejecutar validación real de navegador contra backend y frontend sin alterar el producto.
- Registrar comandos, resultados y límites de ejecución.
- No crear ramas, commits ni despliegue.
- No modificar dependencias ni código de producto.

## 3. Fuentes consultadas

- `ai-pipeline/prompts/system/SYSTEM_PROMPT.md`
- `ai-pipeline/prompts/07_testing/P07_test_generation.md`
- `ai-pipeline/artifacts/07_testing/TEST_ANALYSIS.md`
- `ai-pipeline/artifacts/07_testing/TEST_PLAN.md`
- `backend/accounts/tests.py`
- `backend/scores/tests.py`
- `frontend/src/RegistrationPage.tsx`
- `frontend/src/LoginPage.tsx`
- `frontend/src/ScoreCreatePage.tsx`
- `frontend/src/lib/api.ts`

## 4. Comandos ejecutados y resultados

### 4.1 Línea base Django en SQLite

```powershell
cd "C:/Users/aleja.DESKTOP-J7B21IN/OneDrive/Desktop/notara-ai-pipeline/notara-ai-pipeline"
$env:DJANGO_DB_ENGINE = "sqlite"
python backend/manage.py test accounts scores
```

Resultado verificado:

- `Found 86 test(s)`
- `Ran 86 tests in 97.558s`
- `OK`

### 4.2 Inicialización del backend real para la UI

```powershell
cd "C:/Users/aleja.DESKTOP-J7B21IN/OneDrive/Desktop/notara-ai-pipeline/notara-ai-pipeline"
$env:DJANGO_DB_ENGINE = "sqlite"
python backend/manage.py migrate
python backend/manage.py runserver 0.0.0.0:8000
```

Resultado verificado:

- Django inició el servidor correctamente en `http://0.0.0.0:8000/`.
- La migración se aplicó con éxito a SQLite local.

### 4.3 Servidor frontend real

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
cd "C:/Users/aleja.DESKTOP-J7B21IN/OneDrive/Desktop/notara-ai-pipeline/notara-ai-pipeline/frontend"
npm install --no-package-lock
npm run dev -- --host 0.0.0.0 --port 5173
```

Resultado verificado:

- Vite quedó disponible en `http://localhost:5173/`.
- La instalación de dependencias del frontend se realizó sin mantener cambios en lockfile del repositorio.

### 4.4 Validación real de navegador

Se ejecutó un flujo real de usuario en el navegador con los servicios activos:

1. Registro del usuario `ana.browser@example.com` en `/register`.
2. Redirección autenticada a `/`.
3. Creación de la partitura `Tema de prueba browser` en `/scores/new`.
4. Verificación en la home de que la partitura aparece en `Mis publicaciones recientes` y en el feed de comunidad.

Resultado verificado:

- La URL final fue `http://localhost:5173/`.
- El frontend mostró el texto `Tema de prueba browser` y el contenido `C D E F G` en la home.
- La publicación apareció en comunidad con 1 publicación.

## 5. Resultado cuantitativo

- Pruebas Django existentes conservadas: `86`
- Estado final de la línea base: `PASS`
- Estado del flujo real: `PASS`
- Entorno PostgreSQL: `NOT_RUN`
- CI y despliegue: `NOT_RUN`

## 6. Criterios de restricción respetados

- No se modificó código fuente del producto.
- No se cambió el archivo de dependencias ni el lockfile del repositorio.
- No se crearon ramas ni commits.
- No se ejecutó despliegue ni infraestructura de CI.
- La validación se hizo sobre base SQLite aislada y frontend real en entorno local.

## 7. Observaciones

- La suite existente ya cubría la lógica principal de autenticación y scores.
- La validación de navegador real añadió evidencia de integración con UI real.
- La diferencia entre SQLite y PostgreSQL queda documentada como entorno no ejecutado en esta etapa.

## 8. Ampliación: suite Playwright persistente

La comprobación de navegador descrita en 4.4 fue puntual; no existía una suite E2E persistida en el proyecto. Para satisfacer la petición explícita de automatización reutilizable, se añadieron `frontend/e2e/notara-e2e.spec.ts`, `frontend/playwright.config.ts`, el script `test:e2e` y `@playwright/test`. El lockfile canónico `frontend/pnpm-lock.yaml` se actualizó con pnpm 12.11.2. No se modificó código de producto.

Comandos y resultados nuevos:

```powershell
cd "C:/Users/aleja.DESKTOP-J7B21IN/OneDrive/Desktop/notara-ai-pipeline/notara-ai-pipeline/frontend"
npx playwright install chromium
npm run test:e2e -- --reporter=line
npm run build
```

- Playwright descubrió 5 casos en Chromium real; 4 PASS y 1 FAIL (`E2E-UI-04`, borrado de score). Django y Vite reales fueron levantados por Playwright. La base es SQLite temporal dedicada en `%TEMP%/notara-playwright-e2e.sqlite3`; esto no sustituye PostgreSQL.
- El fallo quedó probado por `DELETE /api/v1/scores/7/` con respuesta `204 2` y error de parseo del proxy Vite. Causa observada en `backend/scores/views.py`, `score_detail_view`: `JsonResponse({}, status=204)` incluye cuerpo. No se corrigió en generación de pruebas. Evidencia: `ai-pipeline/artifacts/07_testing/BUG_FIX_REPORT.md` y adjuntos bajo `frontend/test-results/`.
- `npm run build`: completó con código 0; Lightning CSS emitió advertencias de reglas Tailwind `@theme` y `@tailwind` durante minificación.
- Typecheck estricto de `playwright.config.ts` y `e2e/notara-e2e.spec.ts`: código 0, sin errores.
- La línea base ejecutada en esta continuación encontró 86 tests y terminó `Ran 86 tests in 102.260s`, `OK` (SQLite, código 0).
- No se ejecutaron PostgreSQL, CI ni despliegue. No se crearon ramas, commits ni publicaciones.

## 9. Continuación P07_bug_fix tras restaurar checkpoint

- Estado revisado antes de editar: rama `Arch-Front-end`, base fuente `fdb1f6b`; los prompts P07/P08 ya aparecían modificados y se conservaron sin cambios. No se encontraron marcadores de merge en los archivos Python/TypeScript revisados.
- `frontend/package.json` declara `@playwright/test` y `test:e2e`; `frontend/pnpm-lock.yaml` resuelve Playwright a `1.64.0`. Se mantuvo pnpm como gestor, con Node `24.21.0` y pnpm `12.11.2`.
- La corrección no estaba presente: `score_detail_view` devolvía `JsonResponse({}, status=204)`. La respuesta directa y el log HTTP demostraron 2 bytes; la aserción de `Client` sola no detectaba esto porque Django normaliza la respuesta 204.
- Se corrigieron `score_detail_view` y `score_comment_detail_view` a `HttpResponse(status=204)`. Se añadieron dos regresiones directas de vista para verificar cuerpo vacío. El E2E de logout se sincronizó con la redirección observable para evitar una carrera del test.

Comandos y resultados posteriores al fix:

```powershell
$env:DJANGO_DB_ENGINE = "sqlite"
$env:SQLITE_DB_PATH = Join-Path $env:TEMP ("notara-p07-backend-<guid>.sqlite3")
python backend/manage.py test accounts scores --verbosity 1
```

- `Found 88 test(s)`; `Ran 88 tests in 80.266s`; `OK`; exit code 0. Son 86 existentes + 2 regresiones.
- Regresiones directas score/comentario: `2/2 PASS`, SQLite temporal.
- E2E por pnpm: `corepack.cmd pnpm test:e2e -- --reporter=line`; 5 casos, `5 passed (22.9s)`, exit code 0. Playwright levantó backend y Vite reales en puertos 18237/15173 y SQLite temporal por proceso. El log de Django mostró DELETE score `204 0`.
- Typecheck estricto: `corepack.cmd pnpm exec tsc --noEmit --strict --skipLibCheck --moduleResolution bundler --module esnext --target es2020 --types node playwright.config.ts e2e/notara-e2e.spec.ts`; exit code 0.
- Se actualizaron `BUG_FIX_REPORT.md`, `TEST_VALIDATION.md` y este log, preservando el error original. La corrección se informa `FIXED_AND_VERIFIED`; PostgreSQL queda `NOT_RUN`.
- Discrepancia pendiente: la eliminación de comentarios sigue siendo una ruta implementada aunque `AC-028`/arquitectura excluyen borrar comentarios del MVP; solo se corrigió la respuesta HTTP, sin cambiar el alcance de la API.
- Playwright regeneró `frontend/test-results/` durante los reruns finales; el trace binario inicial no se conservó allí. Su fallo y evidencia textual permanecen descritos en `BUG_FIX_REPORT.md` y en la fila histórica de `TEST_VALIDATION.md`.

Sin commits, ramas, CI ni despliegue.

## Revalidación incremental del estado actual (2026-11-11)

- Se consultaron las rutas reales `ai-pipeline/outputs/07_testing/`; no se creó una copia en `artifacts/`.
- Sin cambios a pruebas, aplicación, manifiestos o lockfiles. Los proveedores externos de voz/tutor están sustituidos por fakes/mocks en sus pruebas.
- Suite backend actual: 165 descubiertas/ejecutadas, 164 pasaron y 1 PostgreSQL-only se omitió; Django `check` y `makemigrations --check --dry-run` pasaron con SQLite temporal.
- Typecheck frontend intentado desde `frontend/`; no pudo resolverse por tres paquetes declarados pero ausentes del `node_modules` local. E2E/build actuales no se ejecutaron; se preservó el `dist/` existente y se conservaron las ejecuciones históricas como evidencia histórica.
- P07 queda `PASS_WITH_WARNINGS`, no como validación completa de release: PostgreSQL y la verificación frontend/E2E actual siguen pendientes. No hubo CI, deploy, servicios de pago, commit ni push.



## Run 2 — MVP 2 (prompts P07 v2.0, 2026-11-11)

| Prompt | Versión | Salida |
|---|---|---|
| `prompts/07_testing/P07_test_analysis.md` | 2.0 | `TEST_ANALYSIS.md` y `TEST_PLAN.md` — sección «Run 2 — MVP 2» |
| `prompts/07_testing/P07_test_generation.md` | 2.0 | +3 pruebas backend, +3 E2E; `TEST_IMPLEMENTATION.md` y `TEST_VALIDATION.md` — Run 2 |
| `prompts/07_testing/P07_bug_fix.md` | 2.0 | `BUG_FIX_REPORT.md` — Run 2 `NO_CONFIRMED_BUG` |

Resultado de la etapa: `PASS_WITH_WARNINGS` (pendientes manuales MAN-MVP2-01..06). Ningún proveedor real invocado; ninguna clave impresa ni almacenada.

## Ejecución del pipeline v3.0 — MVP 3 (2026-12-02)

- P07 v3.0 (análisis, generación, bug fix): BUG-301 (agrupación de compases por pentagrama), BUG-302 (convención de ángulo de OpenCV ≥ 4.5; −10° no se enderezaba), 8 tests nuevos (incluye `tests_publish_recognized.py`). `manage.py test scores`: 177 OK.
- Prompts expandidos a v3.0 (`MVP 3 incremental mode`); `SYSTEM_PROMPT.md` regla 9.

## Alineación con la presentación del curso — MVP 3 (2026-12-02)

- Fuente oficial: presentación *Proyecto Integrador II · MVP 3 — Notara* → `00_context/SPRINT_3_BACKLOG_INPUT.md` (8 HU, HU22–HU29).
- Encabezados de prompts y outputs pasan de *Release: MVP 2* a *MVP 3 — Sprint 3*; Input B de P00 = `SPRINT_3_BACKLOG_INPUT.md`.
- Renumeración: "HU27"→HU26 (instrumento), "HU28"→HU27 (metadatos), "HU29"→HU28 (preparar imagen), "HU30"+"HU31"→HU29 (incertidumbre; la conversión OMR pasa a HU22). IDs de AC/FR preservados.
- Brechas registradas frente al curso: tonalidad (AC-135), recorte de fondo (AC-136), vista lado a lado (AC-137), métricas de la diapositiva 11 (Q-037).
