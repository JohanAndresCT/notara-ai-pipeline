# Product Backlog - Sprint 3 (MVP 3): Del papel a la partitura digital

**Proyecto:** Notara - Comunidad web y gestor de partituras  
**Asignatura:** Proyecto Integrador II  
**Equipo:** Johan Andrés Ceballos · Emanuel Rivas · David Urrego · Alejandro Rodríguez · Alejandro Zamorano  
**Épica:** EPIC-008 — Captura, reconocimiento, revisión y publicación de partituras desde imagen  
**Total de Historias de Usuario:** 8 (HU22–HU29)  
**Total Story Points (SP):** PENDIENTE — la presentación del curso no asigna SP ni MoSCoW  
**Fuente oficial:** presentación del curso *"Proyecto Integrador II · MVP 3 — Notara"* (12 diapositivas: contexto, problema, experiencia, alcance funcional, interfaz, arquitectura, planificación, validación, alcance). Compilado el 2026-12-02.

> Este documento es la entrada del Sprint 3 para P00 (equivalente a `SPRINT_2_BACKLOG_INPUT.md`). La numeración HU22–HU29 es la **oficial del curso** y prevalece sobre la numeración de trabajo usada en commits y notas de agentes (ver §4).

---

## 1. Contexto y problema (diapositivas 3–4)

- **Evolución:** MVP 1 *Compartir* (registro, perfil, publicación ABC, comunidad) → MVP 2 *Escuchar* (dictado por voz, solfeo, instrumentos, tutores con IA) → **MVP 3 *Reconocer*** (captura de partituras, reconocimiento, revisión y publicación asistida).
- **Problema:** "Una foto no es todavía una partitura digital". Tres causas: tiempo de transcripción (copiar notas y símbolos a ABC exige esfuerzo y conocimientos), capturas imperfectas (desenfoque, sombras, recortes, inclinación) y errores difíciles de ubicar (el resultado automático necesita revisión).
- **Objetivo:** reducir el trabajo manual sin perder el control sobre la partitura.

## 2. Experiencia (diapositiva 5) — cuatro momentos

| Momento | Descripción |
|---|---|
| Capturar | Subir foto y recibir avisos de calidad. |
| Reconocer | Preparar imagen y generar ABC o texto. |
| Revisar | Comparar, corregir y confirmar los datos. |
| Publicar | Compartir como partitura de Notara. |

## 3. Historias de usuario (diapositivas 6, 7 y 12)

| HU | Código | Historia | Descripción (curso) | Etapa | SP | MoSCoW |
|---|---|---|---|---|:---:|:---:|
| **HU22** | US-022 | Foto → borrador | Convertir una partitura impresa o manuscrita a ABC o texto editable. | Reconocimiento | PENDIENTE | PENDIENTE |
| **HU23** | US-023 | Revisión y corrección | Comparar la foto original con el resultado y corregir errores. | Revisión | PENDIENTE | PENDIENTE |
| **HU24** | US-024 | Calidad de captura | Advertir desenfoque, mala iluminación, recorte o varias páginas. | Captura y preparación | PENDIENTE | PENDIENTE |
| **HU25** | US-025 | Publicación | Publicar el resultado corregido con título, instrumento y descripción. | Publicación | PENDIENTE | PENDIENTE |
| **HU26** | US-026 | Sugerir instrumento | Inferirlo mediante clave, rango y disposición de la partitura. | Reconocimiento | PENDIENTE | PENDIENTE |
| **HU27** | US-027 | Extraer metadatos | Rellenar título, compositor y tonalidad a partir de la imagen. | Reconocimiento | PENDIENTE | PENDIENTE |
| **HU28** | US-028 | Preparar la imagen | Detectar bordes, recortar el fondo y enderezar la fotografía. | Captura y preparación | PENDIENTE | PENDIENTE |
| **HU29** | US-029 | Localizar incertidumbre | Resaltar compases o regiones con dudas de reconocimiento. | Revisión | PENDIENTE | PENDIENTE |

**Arquitectura conceptual (diapositiva 9):** Procesamiento (calidad, bordes, recorte, enderezado) → OMR + OCR (símbolos musicales y texto de la página) → Interpretación (ABC, metadatos y regiones de incertidumbre). Base del MVP 2: React + TypeScript · Django/DRF · PostgreSQL · Railway. *"Proveedores y modelos aún no confirmados"* en la presentación; el código usa Roboflow, Gemini Vision y OpenCV (as-built, §4).

**Planificación (diapositiva 10):** continuidad del pipeline de 11 etapas (P00–P10).

**Validación (diapositiva 11):** "¿Cómo sabemos si reconoce bien? Métricas propuestas para evaluar el desempeño con imágenes reales." El contenido de las métricas es gráfico y no se pudo extraer como texto → **UNKNOWN**, pendiente de que el equipo lo transcriba (Q-037).

### Fuera del alcance (diapositiva 12)

- Sustituir software profesional de notación musical.
- Garantizar un reconocimiento completamente preciso.
- Digitalizar obras orquestales complejas o documentos extensos de múltiples páginas.
- Eliminar la intervención y validación del usuario.
- Incorporar herramientas avanzadas de composición y edición profesional.

## 4. Equivalencia con la numeración de trabajo del repositorio

Durante el desarrollo, commits, prompts `P06.X_*` y notas `.agents/tasks/` usaron otra numeración. Equivalencia:

| HU oficial | Numeración de trabajo (código, commits, `.agents/tasks`) | Implementación as-built |
|---|---|---|
| HU22 | HU22 + "HU30" (conversión OMR a ABC) | `image_recognition.py` (2 modelos Roboflow + OpenCV); alternativa `omr.py` (`music-score-detail/8`) |
| HU23 | HU23 | `recognition_reports.py`, `ScoreRecognitionReport.tsx` (reporte privado). Comparación foto/resultado: parcial |
| HU24 | HU24 | No implementada |
| HU25 | HU25 | Flujo de publicación existente (US-004) |
| HU26 | "HU27" | `instrument_recognition.py` (Gemini Vision), `InstrumentRecognizer.tsx` |
| HU27 | "HU28" | Misma llamada Gemini; extrae título, compositor, compás, clave y tempo. **Tonalidad: no extraída** |
| HU28 | "HU29" | `preprocessing.py` (grises, binarizado, enderezado, ruido, recorte de bordes). Recorte de fondo/perspectiva: no |
| HU29 | "HU30" (compases fallidos) + "HU31" (overlay) | `omr.py` (`failed_measures`, `failed_regions`), `ScoreScanner.tsx` (canvas) |

Los archivos existentes con la numeración de trabajo (por ejemplo `US-028_METADATA_EXTRACTION_*.md`, que corresponde a la HU27 oficial) se conservan con su nombre y se referencian con esta tabla.
