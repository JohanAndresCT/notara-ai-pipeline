# Arquitectura

Descripción de Notara tal como está construido (verificado en el código). Es un monolito desplegable en un solo contenedor: SPA de React servida por Nginx y API de Django con sesiones.

## Vista general

```text
Navegador ──HTTPS──► Nginx (:$PORT)
                       ├─ /            → SPA (index.html, fallback)
                       ├─ /static/     → staticfiles de Django
                       └─ /api/        → Gunicorn/Django (127.0.0.1:8000)
                                             └─► PostgreSQL (servicio separado)
Fotos de perfil: disco (MEDIA_ROOT=/data/media), solo vía GET /api/v1/me/photo/
Voz: Django `voice` comparte STT/TTS y límites; el navegador gestiona grabación,
reproducción instrumental y composición/descarga MP3.
```

En desarrollo, Vite sirve la SPA y hace proxy de `/api` al servidor de Django.

## Estructura del repositorio

| Ruta | Contenido |
|---|---|
| `backend/notara_backend/` | Configuración (`settings.py`) y rutas (`urls.py`) |
| `backend/accounts/` | Modelo `User` personalizado, registro, login, perfil, foto, contraseña |
| `backend/scores/` | Partituras, comentarios, reacciones y likes |
| `backend/voice/` | Validación de audio, STT local, cuotas, síntesis TTS y endpoints de voz |
| `frontend/src/` | SPA React 19 + TypeScript + Tailwind 4 |
| `frontend/e2e/` | Pruebas Playwright |
| `Dockerfile`, `deploy/entrypoint.sh`, `docker/nginx.conf.template` | Imagen de producción |
| `docker-compose.yml` | Entorno local con PostgreSQL |
| `.github/workflows/ci.yml` | CI y despliegue a Railway |
| `ai-pipeline/` | Prompts y artefactos del pipeline de IA (P00–P10) |

## Backend

- Django 5.2.18 y Django REST Framework 3.15.2 en `INSTALLED_APPS`. Las vistas de `accounts` y `scores` devuelven `JsonResponse`.
- Autenticación por sesión y CSRF de Django. Cookies `SameSite=Lax`.
- Base de datos seleccionada con `DJANGO_DB_ENGINE` (`sqlite` o PostgreSQL).
- Rutas duplicadas bajo `/api/` y `/api/v1/` (ver [API.md](./API.md) y `P09-DISC-001`).
- Idioma `en-us`, zona horaria UTC. El idioma y el formato de los errores dependen del endpoint; algunas respuestas de voz incluyen mensajes en español.

## Frontend

- Sin librería de enrutado: `App.tsx` resuelve rutas por `window.location`: `/`, `/login`, `/register`, `/profile`, `/scores/new`, `/scores/<id>`, `/scores/<id>/edit`.
- Las rutas protegidas muestran el login a usuarios anónimos.
- `src/lib/api.ts` centraliza las llamadas a la API y usa mayormente `/api/v1/*`.
- Configuración de Vite con plugins de Figma Make (`vite.config.ts`) además de React y Tailwind.
- HU11/HU12 envían grabaciones al backend; STT usa un modelo faster-whisper local previamente provisionado. El alcance aprobado CR-006 permite normalización Gemini opcional del texto transcrito tras un fallo del parser determinista; el audio no se envía a Gemini.
- HU13/HU14 generan audio mediante la cadena TTS configurada, con caché/cuota. HU21/CR-007 usa Gemini Live con credenciales temporales emitidas por el servidor; aceptación de seguridad y de historia sigue pendiente.
- HU20/CR-005 genera reproducción instrumental/MP3 en el navegador; los instrumentos DDSP obtienen sus modelos del host documentado y cuentan con fallback Tone.js.
- La reproducción instrumental, el uso del modelo de instrumento, la composición de solfeo MP3 y la lectura del archivo `.abc` ocurren en el navegador.

## Reconocimiento de partituras (MVP 3)

Sigue el pipeline conceptual del curso: **Procesamiento → OMR + OCR → Interpretación**.

| Etapa | Componente | Historias |
|---|---|---|
| Procesamiento | `scores/preprocessing.py` (OpenCV: grises, binarizado, enderezado, ruido, recorte de bordes) | HU28 |
| OMR | `scores/image_recognition.py` + `note_analysis.py` (Roboflow notas y pentagramas; OpenCV para altura y duración); alternativa `scores/omr.py` (`music-score-detail/8`) | HU22, HU29 |
| OCR / visión + texto | `scores/instrument_recognition.py` (Gemini Vision: instrumento, título, compositor, compás, clave, tempo) | HU26, HU27 |
| Interpretación | `abc_builder.py` (ABC), `failed_measures` y `failed_regions` (incertidumbre) | HU22, HU29 |
| Reportes | `scores/recognition_reports.py` (guardado privado solo si el usuario reporta) | HU23 |

En el frontend: `ScoreImageImporter`, `InstrumentRecognizer`, `ScoreScanner` (recuadros en canvas) y `ScoreRecognitionReport`. Las claves de Roboflow y Gemini solo existen en el servidor y las imágenes se procesan en memoria. La imagen Docker incluye `libgl1`, `libglib2.0-0` y `poppler-utils` para OpenCV y PDF.

## Decisiones visibles en el código

- Mismo origen para SPA y API, sin CORS (Nginx unifica ambos).
- Foto de perfil servida solo con sesión y `Cache-Control: private, no-store`; Nginx no expone `/media/`.
- Seguridad en producción (`DEBUG=false`): cookies seguras, redirección SSL y HSTS de 31 536 000 s.

## No verificado

- Persistencia real del volumen `/data` en Railway.
- Comportamiento bajo carga o concurrencia (no hay pruebas de rendimiento).
- Precisión, p95, uso máximo de memoria, compatibilidad de grabación por navegador y calidad auditiva no tienen aceptación manual/operativa completa.
- Disponibilidad actual del despliegue o correspondencia del código desplegado con este árbol.
