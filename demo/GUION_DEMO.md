# Guion de demostración — MVP 3 (reconocimiento de partituras)

## Antes de empezar

1. Backend: `http://127.0.0.1:8000` · Frontend: `http://localhost:5173`
2. Usuario demo (base SQLite local): `demo@notara.test` / `DemoNotara2026!`
3. Partituras de ejemplo en `demo/partituras/` (regenerar con `.venv\Scripts\python demo\make_demo_scores.py`):
   - `01_estrellita.png` — limpia, 8 compases (la mejor para HU22)
   - `02_oda_a_la_alegria.png`, `03_escala_do_mayor.png` — alternativas
   - `04_estrellita_foto_torcida.png` — girada y borrosa, simula una foto (HU28/HU29)
4. Comprobación rápida por API: `.venv\Scripts\python demo\probar_hu_mvp3.py demo\partituras\01_estrellita.png`

## Recorrido (≈ 8 min)

Inicia sesión → **Publicar / Nueva partitura** (`/scores/new`).

| # | HU | Qué hacer | Qué mostrar |
|---|---|---|---|
| 1 | **HU22** Partitura desde una foto | **Subir imagen de partitura** → `01_estrellita.png` → vista previa → **Confirmar y procesar** | El campo ABC se llena con un borrador editable. Estrellita sale exacta: `C4 C4 G4 G4 \| A4 A4 G8 \| …` |
| 2 | HU22 (cancelar) | Repite, pero pulsa **Cancelar** en la vista previa | No se envía nada y el formulario queda igual |
| 3 | **HU23** Corregir y reportar | Edita una nota del ABC a mano; luego **Reportar un problema** → escribe "la nota 3 debería ser Sol" → enviar | El reporte queda guardado en `var/score-recognition-reports/` con la imagen y el ABC |
| 4 | **HU26 + HU27** Instrumento y metadatos | En "Identificar instrumento desde partitura" elige `01_estrellita.png` | Mensaje "Datos identificados: …"; el instrumento (Piano) y el título (Estrellita) se rellenan solos |
| 5 | **HU22 (vía OMR)** OMR con Roboflow | **Escanear partitura (OMR)** → `01_estrellita.png` | El ABC se llena y queda marcado como generado por IA; aviso "El ABC generado es una aproximación…" |
| 6 | **HU29** Regiones dudosas | Mismo escaneo (o con `04_estrellita_foto_torcida.png`) | La imagen aparece con recuadros sobre los compases de baja confianza y la lista "Regiones con baja confianza — revisa el ABC en estas secciones" |
| 7 | **HU28** Preprocesado | Explica con `04_…_foto_torcida.png`: antes de enviarla a Roboflow se pasa a grises, se binariza, se endereza y se limpia el ruido | Archivo `backend/scores/preprocessing.py`; tests `tests_preprocessing.py` |
| 8 | Publicar | Completa título/instrumento y **Publicar** | La partitura aparece en el feed y se puede reproducir con el piano / solfeo (MVP 2) |

## Mensajes clave

- El reconocimiento genera un **borrador**: el usuario siempre revisa antes de publicar.
- Las imágenes no se guardan, salvo que el usuario envíe un reporte (HU23).
- Las claves de Roboflow y Gemini viven solo en el backend; nunca llegan al navegador.

## Limitaciones honestas (si preguntan)

- El camino OMR de HU22 (`music-score-detail/8`) es menos preciso que el de dos modelos: en partituras limpias marca varios compases como dudosos — justo lo que HU29 hace visible.
- HU24 (aviso de calidad de foto) y HU25 (publicación desde reconocimiento con flujo propio) tienen prompt, pero no implementación.
- PDF en HU26 requiere Poppler instalado en Windows.
- Sin armaduras, alteraciones ni polifonía; clave de sol, `K:C`.
