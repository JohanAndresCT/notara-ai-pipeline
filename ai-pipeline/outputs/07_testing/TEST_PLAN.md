# Plan de pruebas - P07

> **Release vigente:** MVP 3 — Sprint 3 (*Del papel a la partitura digital*, HU22–HU29, fuente: presentación del curso). Las secciones `Run — MVP 3` / `Addendum — MVP 3` son la versión actual; el contenido anterior es historial preservado del MVP 1 y MVP 2.

## 1. Metadatos

- Proyecto: Notara
- Ruta del repositorio: `c:\Users\aleja.DESKTOP-J7B21IN\OneDrive\Desktop\notara-ai-pipeline\notara-ai-pipeline`
- Rama actual: `Arch-Front-end`
- Estado del plan: `READY_WITH_WARNINGS`
- Base de análisis: `backend/accounts/tests.py`, `backend/scores/tests.py`

## 2. Matriz de ejecución

| Test ID | Source requirement | Scenario | Preconditions | Action | Expected observable result | Layer | Priority |
|---|---|---|---|---|---|---|---|
| TEST-ACC-01 | Registro de cuenta | Registro exitoso con email único | Usuario anónimo, CSRF válido | POST `/api/v1/auth/register/` con payload válido | 201, usuario creado con password hasheado y sesión autenticada | Backend | Alta |
| TEST-ACC-02 | Registro de cuenta | Email duplicado en mayúsculas/minúsculas | Usuario existente con correo `ada@example.com` | POST registro con `ADA@EXAMPLE.COM` | 400 con error de email duplicado y sin crear usuario extra | Backend | Alta |
| TEST-ACC-03 | Login / logout | Login correcto y sesión persistente | Usuario existente con password válido | POST `/api/v1/auth/login/` | 200, sesión creada y acceso a `/api/v1/me/` | Backend | Alta |
| TEST-ACC-04 | Login / logout | Credenciales inválidas con respuesta genérica | Usuario existente | POST login con password incorrecto y correo desconocido | 400 y mismo error genérico para ambos casos | Backend | Alta |
| TEST-ACC-05 | Perfil y seguridad | Cambiar nombre y username con validación | Usuario autenticado | PATCH `/api/v1/me/` con username limpio y nombre nuevo | 200, persistencia correcta y sanitización de username | Backend | Alta |
| TEST-ACC-06 | Perfil y foto | Carga de foto válida | Usuario autenticado, directorio temporal de media | PATCH con imagen JPEG/PNG | 200, foto guardada, URL de retorno y `Content-Type` correcto en endpoint de foto | Backend | Alta |
| TEST-ACC-07 | Perfil y foto | Rechazo de archivos no válidos o sobre tamaño | Usuario autenticado | PATCH con `*.gif` o foto > límite configurado | 400, sin guardar cambios de perfil ni foto | Backend | Alta |
| TEST-ACC-08 | Contraseña | Cambio válido con confirmación de sesión | Usuario autenticado, contraseñas válidas | POST `/api/v1/me/password/` con contraseña actual correcta | 200, hash actualizado y sesión continúa funcional | Backend | Alta |
| TEST-SCO-01 | Publicación | Publicación de score en texto | Usuario autenticado | POST `/api/v1/scores/` con payload `TEXT` | 201, score persistido y visible en feed | Backend | Alta |
| TEST-SCO-02 | Publicación | Publicación de score ABC con validaciones mínimas | Usuario autenticado | POST con payload formato `ABC` | 201, score guardado con formato correcto | Backend | Media |
| TEST-SCO-03 | Validación | Rechazo de campos vacíos y formatos no soportados | Usuario autenticado | POST con título/instrumento/descripcion/contenido vacío o formato `PDF` | 400 con errores específicos | Backend | Alta |
| TEST-SCO-04 | Feed y paginación | Filtros por instrumento y paginación | Usuario autenticado con 11 scores de piano | GET `/api/v1/scores/?instrument=piano&page=1` y `page=2` | 200, total y slices esperados, `has_next` / `has_previous` correctos | Backend | Alta |
| TEST-SCO-05 | Feed y ownership | Filtro `mine=1` | Dos usuarios con scores diferentes | GET `/api/v1/scores/?mine=1` | Solo devuelve scores del usuario autenticado | Backend | Alta |
| TEST-SCO-06 | Edición | Actualización parcial de score por autor | Autor autenticado y score existente | PATCH `/api/v1/scores/{id}/` con un campo | 200 y únicamente se modifica el valor enviado | Backend | Alta |
| TEST-SCO-07 | Seguridad | Edición por no-autor | Otro usuario autenticado | PATCH sobre score ajeno | 403 y score sin cambios | Backend | Alta |
| TEST-SCO-08 | Eliminación | Borrado por autor | Autor autenticado y score existente | DELETE `/api/v1/scores/{id}/` | 204 y registro eliminado | Backend | Alta |
| TEST-SCO-09 | Reacción | Toggle de reacción | Usuario autenticado y score ajeno | POST `/api/v1/scores/{id}/reactions/` dos veces | 201/200 y conteo final correcto | Backend | Alta |
| TEST-SCO-10 | Comentarios | Crear comentario válido y listarlo | Usuario autenticado | POST comentario con texto válido | 201 y comentario visible en detalle | Backend | Alta |
| TEST-SCO-11 | Seguridad | CSRF requerido en mutaciones críticas | Cliente sin token CSRF | POST/PATCH/DELETE a endpoints protegidos | 403 | Backend | Alta |
| TEST-SCO-12 | Seguridad | Acceso anónimo a endpoints protegidos | Usuario no autenticado | GET/POST/PATCH/DELETE a endpoints sensibles | 401 | Backend | Alta |
| TEST-UI-01 | Integración frontend | Navegación y flujo de usuario | Frontend/backend reales, Chromium y SQLite E2E temporal | Registro → login/logout → publicación → detalle/reacción | Estado visible y persistido, sesión creada/destruida | Playwright E2E | Alta |
| TEST-UI-02 | Scores | Edición por propietario | Usuario registrado y score propio | Cambiar título y guardar | Título actualizado en detalle | Playwright E2E | Alta |
| TEST-UI-03 | Scores | Eliminación por propietario | Usuario registrado y score propio | Eliminar y confirmar diálogo | Respuesta 204 vacía, redirección a home y score ausente | Playwright E2E | Alta |
| TEST-UI-04 | Seguridad | Acceso anónimo a ruta protegida | Sesión cerrada | Abrir `/profile` y `/scores/new` | La aplicación solicita autenticación | Playwright E2E | Alta |

## 3. Preparación y limpieza de datos

- Los tests de Django usan `TestCase` y `TransactionTestCase` con base de datos aislada por caso.
- Las pruebas de foto usan `TemporaryDirectory()` para evitar contaminación de archivos de media.
- La suite Playwright usa `%TEMP%/notara-playwright-e2e.sqlite3`, contextos independientes y valores únicos; no accede a la base local de desarrollo o PostgreSQL.

## 4. Orden recomendado de ejecución

1. `accounts` (`RegistrationTests`, `AuthenticationTests`, `ProfileManagementTests`)
2. `scores` (`ScorePublicationTests`, `ScoreEditTests`, `ScoreDeleteTests`)
3. `scores` (`ScoreReactionTests`, comentarios/likes)
4. Validación de integración frontend (manual o E2E si se habilita en un entorno real)

## 5. Requerimientos de servicios y evidencia

- Servicio de base de datos compatible con Django (PostgreSQL o SQLite configurado explícitamente).
- Variables de entorno para `DJANGO_SECRET_KEY`, `DJANGO_DB_ENGINE` y configuración de media.
- Para evidencia de ejecución, conservar salida de tests, capturas de errores, y comprobación de rutas de archivos temporales y sesiones a nivel API.

## 6. Observaciones del plan

- La suite existente es sólida para backend y seguridad.
- La principal brecha del plan es la ausencia de pruebas de interfaz real y ausencia de trazabilidad formal a requisitos con IDs globales.

## 7. Casos añadidos para el alcance aprobado (P02 v5.6)

Los siguientes casos son requisitos de prueba; no son resultados ejecutados.
Las pruebas automatizadas deben usar proveedores falsos/mocks y no consumir
servicios de pago. La prueba de aceptación que exige proveedor real o
micrófono físico se mantiene como pendiente y no se ejecuta en esta
reconciliación documental.

| Test ID | Source requirement | Scenario / expected result | Layer | Estado en esta actualización |
|---|---|---|---|---|
| TEST-HU11-AI-01 | US-011 AC-078–AC-081; BR-032 | Parse-first; texto normalizado solo tras fallo; mismo parser genera ABC; falla/no musical/provider timeout conserva M-01; no audio enviado; etiqueta/notificación visibles. | Backend mocked + UI | No se re-ejecutó; evidencia histórica no equivale a aprobación de AC |
| TEST-HU11-AI-02 | US-011 AC-082 | Reportar exactamente resultados del corpus aprobado con y sin normalización Gemini. | Métrica de corpus | Pendiente; no invocar Gemini real |
| TEST-HU20-01 | US-020 AC-090–AC-094 | Instrumentos soportados, un audio a la vez, instrumento inicial resaltado, estado disabled, DDSP y fallback/aviso. | Frontend/unit + browser | Sin reporte P06/P07 específico; no validado en esta actualización |
| TEST-HU20-02 | US-020 AC-095–AC-096 | Descargar MP3 del instrumento seleccionado conservando el download de solfeo; respetar reduced motion. | Frontend/browser | Sin reporte P06/P07 específico; no validado en esta actualización |
| TEST-HU21-01 | US-021 AC-083–AC-089 | Token breve sin clave en browser; texto/voz y contexto, 2 minutos, límite de cinco usos, release del micrófono, errores/fallback y texto plano. | Backend mocked + browser | No se re-ejecutó; el reporte de implementación no es aceptación |

La prioridad, el Story Point, el orden y el esfuerzo de US-020/US-021 siguen
sin asignación en P03. Estos casos no cambian el total de pruebas históricas.


---

## Run 2 — MVP 2 (prompts P07 v2.0, 2026-11-11)

Complementa §7 (casos de P02 v5.6); no reemplaza el plan MVP 1.

| Test ID | Fuente | Capa | Ejecución | Estado en Run 2 |
|---|---|---|---|---|
| TP-MVP2-01 | Regresión backend completa | Django tests, SQLite | `python manage.py test` | Ejecutado |
| TP-MVP2-02 | Regresión backend + migraciones | Django tests, PostgreSQL 16 | `DJANGO_DB_ENGINE=postgresql … manage.py test --noinput` | Ejecutado |
| TP-MVP2-03 | Tipos y build frontend | `tsc --noEmit`, `vite build` | `frontend/` | Ejecutado |
| TP-MVP2-04 | E2E MVP 1 + MVP 2 | Playwright (Chromium) | `pnpm exec playwright test` | Ejecutado |
| TEST-HU11-AI-01 | AC-078–AC-081, BR-032 | Backend mock | `DictationAiTests`, `GeminiNormalizerParsingTests` | Ejecutado |
| TEST-HU11-AI-02 | AC-082 | Corpus | Manual | NOT_RUN |
| TEST-HU20-01 | AC-090–AC-094 | E2E (UI) + navegador | E2E MVP 2 test 1; DDSP en P06.20 | UI ejecutado; DDSP SIMULATED (P06) |
| TEST-HU20-02 | AC-095–AC-096 | Navegador | P06.20 | MP3 SIMULATED (P06); reduced motion NOT_RUN |
| TEST-HU21-01 | AC-083–AC-089 | Backend mock + E2E (aviso) | `tests_tutor.py`, E2E MVP 2 test 1 | Ejecutado (mock); Live SIMULATED (P06.21) |
| MAN-MVP2-01..06 | Checklist manual | Manual | Ver TEST_ANALYSIS R2.5 | NOT_RUN |

Orden: TP-MVP2-03 → TP-MVP2-01 → TP-MVP2-02 → TP-MVP2-04. Ninguna prueba consume créditos de ElevenLabs/Gemini.

## Addendum — MVP 3 — Sprint 3 (2026-12-02)

| Suite | HU | Tests | Resultado 2026-12-02 |
|---|---|---|---|
| `scores/tests_image_recognition.py` | HU22, HU23 | reconocimiento, conversión ABC, reportes (mocks de Roboflow) | OK |
| `scores/tests_recognize_instrument.py` | HU26, HU27 | 28 (validación de archivo, PDF, Gemini, timeouts, CSRF, auth) | 28/28 OK |
| `scores/tests_preprocessing.py` | HU28 | 8 | 8/8 (tras BUG-302; antes 5/6) |
| `scores/tests_omr.py` | HU29 | 11 | 11/11 (tras BUG-301; antes 7/9) |
| `scores/tests_publish_recognized.py` | HU25 | 4 | 4/4 (nuevo en P07) |
| `frontend/e2e/notara-e2e.spec.ts` | HU22 | carga, cancelar, confirmar (endpoint mockeado) | según `US-022_IMAGE_RECOGNITION_VALIDATION.md` |
| Smoke real `demo/probar_hu_mvp3.py` | HU22, HU26/27, HU29 | 3 llamadas con Roboflow y Gemini reales | 200 / 200 / 200 |

Total `manage.py test scores`: 177 pruebas, 0 fallos, 1 omitida (antes de P07: 169 pruebas, 3 fallos).

Pendiente: corpus de fotos reales para medir precisión (HU22, incl. the OMR path), prueba E2E reconocimiento → publicación (HU25), overlay de HU29 en navegador, cámara en móvil.
