# Notara

Comunidad web responsive y gestor básico de partituras para estudiantes de música y músicos aficionados. Permite crear, publicar, explorar, comentar y reaccionar a partituras breves en notación ABC o texto libre, y convertir una foto de una partitura impresa en un borrador ABC editable.

## Versiones

| Versión | Estado | Contenido |
|---|---|---|
| **MVP 1** (`v1.0.0`) | Entregado | Registro e inicio de sesión, perfil, publicación ABC o texto (máx. 1.000 caracteres), feed con filtro por instrumento, reacciones y comentarios. |
| **MVP 2** (`v2.0.0`, Sprint 2, 28 oct – 11 nov 2026) | Entregado; aceptación manual pendiente | HU11–HU21: dictado por voz con interpretación por IA, comentarios de voz, solfeo y tutor hablados, caché y voz de respaldo, reproducción con piano, guitarra e instrumentos generados por IA, descarga MP3, carga de `.abc` y tutor conversacional por voz. |

| **MVP 3** (Sprint 3, hasta el 2 dic 2026) | Desplegado; precisión con fotos reales pendiente | HU22–HU29 *Del papel a la partitura digital*: foto → borrador ABC, revisión y reporte de errores, avisos de calidad (pendiente), publicación, sugerencia de instrumento, metadatos, preparación de la imagen y resaltado de compases dudosos. |

## Flujo del MVP 3

**Capturar → reconocer → revisar → publicar.** El usuario sube o toma una foto de la partitura; Notara la prepara y la convierte en un borrador ABC, sugiere instrumento y título y resalta los compases dudosos; el usuario corrige (o reporta el error) y publica como cualquier partitura.

## Flujo del MVP 2

**Dictar → publicar → escuchar → preguntar.** El usuario dicta la melodía y Notara la convierte en ABC; la revisa y la publica; la escucha (solfeo, instrumentos, MP3); y le pregunta al tutor.

## Inteligencia artificial y voz

| Tipo | Uso en Notara | Tecnología |
|---|---|---|
| STT (voz → texto) | Dictado (HU11) y comentarios de voz (HU12) | Whisper Base local (`faster-whisper`); Google Gemini reinterpreta transcripciones dudosas sin añadir notas |
| TTS (texto → voz) | Solfeo (HU13), tutor auditivo (HU14), MP3 (HU18) | ElevenLabs como voz principal; `edge-tts` de respaldo (HU17) |
| STS (voz → voz) | Tutor conversacional (HU21) | Gemini Live con tokens temporales de un solo uso |
| Audio de instrumentos | Violín, flauta, trompeta y saxofón (HU20) | Magenta DDSP con TensorFlow.js; respaldo Tone.js |
| Visión: detección de símbolos (OMR) | Foto → borrador (HU22) y compases dudosos (HU29) | Roboflow Serverless (`sheet-music-player/13`, `sheet-music-9gkme/3`, `music-score-detail/8`) + análisis con OpenCV |
| Visión + texto | Sugerir instrumento (HU26) y metadatos (HU27) | Google Gemini Vision (una sola llamada con esquema JSON) |
| Visión clásica (no IA) | Preparar la imagen (HU28) | OpenCV: grises, binarizado, enderezado y limpieza |

Las claves de los proveedores solo existen en el servidor; las pruebas automáticas usan sustitutos (*fakes*) y no necesitan claves.

## Estado de verificación

- Pruebas: 253 de backend (78 nuevas del MVP 3; 2 omitidas en SQLite por ser solo de PostgreSQL), `tsc` y build sin errores (ver [Pruebas](TESTING.md)).
- Evaluación P10 (Run 3, MVP 3): `NEEDS_ITERATION`; 4 historias completas, 3 parciales (tonalidad, vista lado a lado, recorte de fondo) y HU24 pendiente; falta medir la precisión con fotos reales (ver [Limitaciones conocidas](KNOWN_LIMITATIONS.md)).
- Aplicación desplegada (MVP 3): <https://notara-production-5708f232.up.railway.app> (verificada el 2026-12-02: salud, endpoints del MVP 3 y reconocimiento real con Roboflow y Gemini).

## Contenido

- [Instalación y configuración](SETUP.md)
- [Arquitectura](ARCHITECTURE.md)
- [API](API.md) y [contrato de dictado STT (HU11)](API_STT_HU11.md)
- [Reportes de reconocimiento (HU23)](SCORE_RECOGNITION_REPORTS.md)
- [Modelo de datos](DATA_MODEL.md)
- [Guía de usuario](USER_GUIDE.md)
- [Pruebas](TESTING.md)
- [Cobertura de requisitos](REQUIREMENTS_COVERAGE.md)
- [Limitaciones conocidas](KNOWN_LIMITATIONS.md)

## Repositorio y pipeline

- Código: <https://github.com/JohanAndresCT/notara-ai-pipeline>
- Registros del pipeline P00–P10: [`ai-pipeline/outputs/`](https://github.com/JohanAndresCT/notara-ai-pipeline/tree/main/ai-pipeline/outputs)
- Reporte de documentación P09: [DOCUMENTATION_REPORT.md](https://github.com/JohanAndresCT/notara-ai-pipeline/blob/main/ai-pipeline/outputs/09_documentation/DOCUMENTATION_REPORT.md)
- Evaluación P10: [MVP_EVALUATION.md](https://github.com/JohanAndresCT/notara-ai-pipeline/blob/main/ai-pipeline/outputs/10_evaluation/MVP_EVALUATION.md)
