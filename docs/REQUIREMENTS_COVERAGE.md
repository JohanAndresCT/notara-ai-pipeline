# Cobertura de requisitos

Estado de los requisitos según el código actual y la evidencia disponible. MVP 1 se conserva como baseline; el backlog canónico vigente contiene 21 historias (`US-001`–`US-021`), con US-020/US-021 aprobadas para alcance pero todavía sin plan P03. Las fuentes actuales viven en `ai-pipeline/outputs/`, no en `ai-pipeline/artifacts/`.

Estados: `IMPLEMENTED`, `PARTIAL` (implementado con diferencias que requieren decisión), `NOT_IMPLEMENTED`, `UNKNOWN`.

## Historias MVP

| ID | Historia | Estado | Evidencia | Observaciones |
|---|---|---|---|---|
| MVP-001 | Registro (FR-001) | IMPLEMENTED | `register_view`, `RegistrationPage.tsx`, tests de `accounts`, E2E 1 | Nombre, correo y contraseña ≥8 |
| MVP-002 | Login y logout (FR-002, FR-017) | IMPLEMENTED | `login_view`, `logout_view`, `AppShell.tsx`, E2E 1 | |
| MVP-003 | Perfil y contraseña (FR-003, FR-004) | PARTIAL | `current_user_view`, `change_password_view`, `ProfilePage.tsx` | Nombre, usuario, descripción, instrumento y contraseña funcionan. La API además admite foto, aunque la interfaz no la ofrece y `OOS-003` excluye imágenes (`P09-DISC-003`) |
| MVP-004 | Publicar (FR-005..009) | IMPLEMENTED | `scores_view`, `ScoreCreatePage.tsx`, tests de `scores`, E2E 2 | ABC y texto; validación ABC y límite 1000 |
| MVP-005 | Editar (FR-010) | IMPLEMENTED | `score_detail_view` (PATCH), `ScoreEditPage.tsx`, validación US-005 | La UI actual permite editar contenido y formato; el E2E histórico cubre edición de título, y P06 reporta browser check de contenido. `P09-DISC-004` está resuelto. |
| MVP-006 | Eliminar (FR-011) | IMPLEMENTED | `score_detail_view` (DELETE), E2E 4, `BUG-P07-204-01` | Solo propietario |
| MVP-007 | Panel y filtro (FR-012, FR-013) | IMPLEMENTED | `HomePage.tsx`, parámetros `mine` e `instrument`, tests de feed | 10 por página, más reciente primero. Sin registro individual en P06 |
| MVP-008 | Feed y detalle (FR-014, NFR-001) | IMPLEMENTED | `ScoreDetailPage.tsx`, `ScoreCard` | Contenido en `<pre>`; distingue ABC y texto. Sin registro individual en P06 |
| MVP-009 | Reacciones (FR-015) | PARTIAL | `score_reaction_view`, test `test_author_can_react_to_own_score` | Se puede reaccionar a la propia partitura, mientras que FR-015 dice "otro usuario" (`P09-DISC-006`, ver KNOWN_LIMITATIONS). Conviven `Reaction` y `Like` |
| MVP-010 | Comentarios (FR-016) | PARTIAL | `score_comments_view`, `ScoreDetailPage.tsx`, `DEC-211` | El comentario de texto propio no está bloqueado. El endpoint de comentario de voz sí rechaza la partitura propia. Borrar comentario propio queda ratificado por DEC-211, que supersede el AC-028 previo. |

## Requisitos no funcionales

| ID | Estado | Evidencia |
|---|---|---|
| NFR-001 Legibilidad | IMPLEMENTED | Líneas conservadas en `<pre>` y formato visible |
| NFR-002 Responsive 360/768/1280 | UNKNOWN | P06 reporta comprobaciones manuales de US-003 a 360 y 1280 px; no hay validación automática ni registro para Edge/Firefox |
| NFR-003 Seguridad | PARTIAL | Autenticación exigida, propiedad verificada y CSRF validado por el middleware global (`P09-DISC-007` resuelto). Los endpoints comprueban longitud mínima; aunque Django tiene validadores configurados en `settings.py`, las vistas de registro/cambio de contraseña no llaman al validador completo. No se encontró límite de intentos de login. |

## Trazabilidad con pruebas

La evidencia histórica P09 de MVP 1 registraba 88 pruebas backend; P07 Run 2 (2026-11-11) ejecutó 175 pruebas backend en SQLite (2 PostgreSQL-only omitidas) y 175/175 en PostgreSQL; E2E 9/9. Ver [TESTING.md](./TESTING.md).

## Validación de historias de P06

Los registros actuales contienen implementación y validación individual para `US-001`–`US-019`. US-020 y US-021 tienen ahora registro y validación P06 (`US-020_INSTRUMENTS_VALIDATION.md`, `US-021_TUTOR_CHAT_VALIDATION.md`, `PASS_WITH_WARNINGS`); AC-082 de CR-006 sigue pendiente de medir. La existencia de informes no significa aceptación manual, de rendimiento o de despliegue. P06 clasifica la ejecución global como `PASS_WITH_WARNINGS` / `PARTIAL`: 165 pruebas backend (164 pasaron y una prueba de concurrencia PostgreSQL fue omitida), Django `check` y migraciones pasaron; el typecheck frontend quedó bloqueado y el build actual no se reejecutó. Véanse `ai-pipeline/outputs/06_implementation/IMPLEMENTATION_VALIDATION_MVP2.md` y `ai-pipeline/outputs/07_testing/TEST_VALIDATION.md`.

## Historias canónicas de MVP 2 (US-011–US-021)

| ID / HU | Capacidad | Estado en el código | Evidencia actual | Límite de verificación |
|---|---|---|---|---|
| US-011 / HU11 | Dictado de voz a ABC, con Gemini opcional tras fallo del parser | Implementado con STT local, normalizador opcional y parser determinista | `backend/voice/views.py`, `dictation.py`, `normalizer.py`, `frontend/src/lib/api.ts`; validación US-011 | Calidad/corpus, AC-082, micrófono real, p95 y memoria pendientes |
| US-012 / HU12 | Comentario de voz transcrito con audio | Implementado | `scores` comment endpoint, `backend/voice/transcription.py`, `VoiceCommentComposer.tsx` | Verificación de micrófono y aceptación humana no completa |
| US-013 / HU13 | Solfeo hablado | Implementado para ABC compatible | `backend/voice/speech_views.py`, síntesis TTS, `ListeningPanel.tsx` | Calidad/latencia de proveedor no medidas en esta revalidación |
| US-014 / HU14 | Resumen hablado de la partitura | Implementado para ABC compatible | `speech_views.py`, lector ABC y TTS | Calidad/latencia no medidas |
| US-015 / HU15 | Reproducción instrumental | Implementado en navegador para el subconjunto ABC soportado | `scores/abc_reader.py`, `ListeningPanel.tsx` | La aceptación auditiva manual no se repitió |
| US-016 / HU16 | Caché de síntesis | Implementado | `backend/voice/synthesis.py`, `SynthesizedAudio` | Persistencia de archivos en producción no verificada |
| US-017 / HU17 | Voz de fallback | Implementado mediante cadena TTS configurada | `backend/voice/tts.py`, `synthesis.py` | Fallo/disponibilidad del proveedor externo no se probó en esta revalidación |
| US-018 / HU18 | Descarga MP3 de solfeo | Implementado en el cliente | `frontend/src/ListeningPanel.tsx`, `frontend/src/lib/renderInstrument.ts` | No se reejecutó el flujo de navegador |
| US-019 / HU19 | Cargar archivo `.abc` | Implementado en el editor, lectura local | `frontend/src/ScoreCreatePage.tsx` y validación US-019 | El typecheck y E2E actual no se pudieron completar |
| US-020 / HU20 | Elegir instrumento y reproducir/descargar audio instrumental | Código presente; aprobación de alcance reportada | `frontend/src/lib/instruments.ts`, `ddsp.ts`, `ListeningPanel.tsx`, `renderInstrument.ts` | Sin prioridad ni SP P03; falta validación P06 de AC-090–AC-096 y E2E actual |
| US-021 / HU21 | Tutor conversacional de voz/texto | Código y registro de implementación presentes; aprobación de alcance reportada | `backend/voice/tutor.py`, `tutor_views.py`, `frontend/src/lib/liveTutor.ts`, `TutorChat.tsx` | Sin prioridad ni SP P03; sin validación P06 por criterio; micrófono real pendiente |

### Estado de aprobación y planificación

| Cambio | Estado del alcance | Evidencia |
|---|---|---|
| CR-005 / HU20 / US-020 | Equipo aprobó según confirmación del responsable; fecha/acta formal pendiente de documentación; no planificada | `DECISIONS_MVP2.md`, `CR-005_INSTRUMENTS.md`; código en frontend |
| CR-006 / enmienda US-011 | Equipo aprobó según confirmación del responsable; fecha/acta formal pendiente de documentación | Normalizador Gemini procesa texto transcrito, no audio; AC-078–AC-082 canónicas |
| CR-007 / HU21 / US-021 | Equipo aprobó según confirmación del responsable; fecha/acta formal pendiente de documentación; no planificada | Endpoints y servicio tutor; aceptación sigue separada de implementación |

La fecha indicada para la recepción de la confirmación (2026-11-11) no se presenta como fecha de aprobación. P02 v5.6 contiene 21 historias. P03 v4.6 mantiene la carga conocida de 31 SP para US-001–US-019; no asigna prioridad ni estimación a US-020/US-021. La aprobación de alcance y el código no equivalen a aceptación.

## Resultados de prueba vigentes

Backend: 175 pruebas en SQLite (173 pasaron, 2 omitidas por ser exclusivas de PostgreSQL) y 175/175 en PostgreSQL 16, Python 3.13.14; `tsc` y `vite build` pasan; Playwright 9/9 (6 MVP 1 + 3 MVP 2). Ejecución P07 Run 2 del 2026-11-11. Más detalle en [TESTING.md](./TESTING.md).

## Historias del MVP 3 (US-022–US-029, EPIC-008)

Fuente del alcance: presentación del curso *Proyecto Integrador II · MVP 3* (8 historias).

| HU | Historia | Estado | Evidencia |
|---|---|---|---|
| HU22 | Foto → borrador | Implementada | `tests_image_recognition.py`, `tests_omr.py`; prueba real en producción |
| HU23 | Revisión y corrección | Parcial (falta vista foto/resultado lado a lado, AC-137) | reportes en `tests_image_recognition.py` |
| HU24 | Calidad de captura | Pendiente (Q-036) | — |
| HU25 | Publicación | Implementada | `tests_publish_recognized.py` |
| HU26 | Sugerir instrumento | Implementada | `tests_recognize_instrument.py` |
| HU27 | Extraer metadatos | Parcial (falta tonalidad, AC-135) | `tests_recognize_instrument.py` |
| HU28 | Preparar la imagen | Parcial (falta detección de página / recorte de fondo, AC-136) | `tests_preprocessing.py` |
| HU29 | Localizar incertidumbre | Implementada | `tests_omr.py` |

Durante el desarrollo se usó una numeración de trabajo («HU27»–«HU31»); la equivalencia está en `ai-pipeline/outputs/00_context/SPRINT_3_BACKLOG_INPUT.md` §4.

