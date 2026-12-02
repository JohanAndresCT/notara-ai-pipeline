import { useRef, useState, useEffect, type ChangeEvent } from "react";
import { scanScore, OmrServiceError, type OmrResult, type FailedRegion } from "./lib/api";

// HU30 / US-030 — scan a score image or PDF into ABC notation via the OMR endpoint.
const ALLOWED_EXTENSIONS = new Set(["jpg", "jpeg", "png", "webp", "pdf"]);
const ALLOWED_TYPES = new Set(["image/jpeg", "image/png", "image/webp", "application/pdf"]);
const MAX_BYTES = 10 * 1024 * 1024;

type Props = {
  hasContent: boolean;
  onResult: (abc: string) => void;
  onLoadingChange?: (loading: boolean) => void;
  disabled?: boolean;
};

function formatMeasures(measures: number[]): string {
  if (measures.length === 1) return `Los compases ${measures[0]}`;
  if (measures.length === 2) return `Los compases ${measures[0]} y ${measures[1]}`;
  const head = measures.slice(0, -1).join(", ");
  return `Los compases ${head} y ${measures[measures.length - 1]}`;
}

// HU31 — draw low-confidence measure bounding boxes over the score image.
function drawFailedRegions(img: HTMLImageElement, canvas: HTMLCanvasElement, regions: FailedRegion[]): void {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const scaleX = img.clientWidth / img.naturalWidth;
  const scaleY = img.clientHeight / img.naturalHeight;
  canvas.width = img.clientWidth;
  canvas.height = img.clientHeight;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  regions.forEach((r) => {
    const x = r.x * scaleX;
    const y = r.y * scaleY;
    const w = r.width * scaleX;
    const h = r.height * scaleY;
    ctx.fillStyle = "rgba(220, 38, 38, 0.25)";
    ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = "rgb(220, 38, 38)";
    ctx.lineWidth = 2;
    ctx.strokeRect(x, y, w, h);
    ctx.fillStyle = "rgb(220, 38, 38)";
    ctx.fillRect(x, Math.max(0, y - 20), 70, 20);
    ctx.fillStyle = "white";
    ctx.font = "bold 12px sans-serif";
    ctx.fillText(`Compás ${r.measure}`, x + 4, Math.max(14, y - 5));
  });
}

export default function ScoreScanner({ hasContent, onResult, onLoadingChange, disabled }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [loading, setLoading] = useState(false);
  const [feedback, setFeedback] = useState<{ kind: "error" | "success"; text: string } | null>(null);
  const [scannedImageUrl, setScannedImageUrl] = useState<string | null>(null);
  const [failedRegions, setFailedRegions] = useState<FailedRegion[]>([]);
  const imgRef = useRef<HTMLImageElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);

  function setLoadingState(value: boolean) {
    setLoading(value);
    onLoadingChange?.(value);
  }

  async function handleChange(event: ChangeEvent<HTMLInputElement>) {
    if (scannedImageUrl) URL.revokeObjectURL(scannedImageUrl);
    setScannedImageUrl(null);
    setFailedRegions([]);

    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setFeedback(null);

    const extension = file.name.toLowerCase().split(".").pop() ?? "";
    if (!ALLOWED_TYPES.has(file.type) && !ALLOWED_EXTENSIONS.has(extension)) {
      setFeedback({ kind: "error", text: "Tipo de archivo no permitido. Usa JPG, PNG, WEBP o PDF." });
      return;
    }
    if (file.size > MAX_BYTES) {
      setFeedback({ kind: "error", text: "El archivo supera los 10 MB." });
      return;
    }
    if (hasContent && !window.confirm("¿Reemplazar el contenido actual por el escaneado?")) return;

    const imageUrl = URL.createObjectURL(file);
    setScannedImageUrl(imageUrl);

    setLoadingState(true);
    try {
      const result: OmrResult = await scanScore(file);
      if (result.abc === null) {
        setScannedImageUrl((url) => { if (url) URL.revokeObjectURL(url); return null; });
        setFeedback({
          kind: "error",
          text: "No se pudieron reconocer los símbolos musicales. Intenta con una imagen más clara.",
        });
        return;
      }
      if (result.abc.length > 1000) {
        setScannedImageUrl((url) => { if (url) URL.revokeObjectURL(url); return null; });
        setFeedback({
          kind: "error",
          text: "El ABC generado supera los 1.000 caracteres. Usa una imagen con menos compases o recorta la partitura.",
        });
        return;
      }
      onResult(result.abc);
      let text = "El ABC generado es una aproximación. Revísalo antes de publicar.";
      if (result.failed_measures.length > 0) {
        text += ` ${formatMeasures(result.failed_measures)} tuvieron baja confianza — revisa esas secciones en el ABC generado.`;
      }
      setFeedback({ kind: "success", text });
      setFailedRegions(result.failed_regions);
    } catch (error) {
      if (error instanceof OmrServiceError) {
        setFeedback({ kind: "error", text: error.message });
      } else {
        setFeedback({ kind: "error", text: "El reconocimiento no está disponible en este momento." });
      }
    } finally {
      setLoadingState(false);
    }
  }

  useEffect(() => {
    const img = imgRef.current;
    const canvas = canvasRef.current;
    if (!img || !canvas || failedRegions.length === 0) {
      if (canvas) {
        const ctx = canvas.getContext("2d");
        ctx?.clearRect(0, 0, canvas.width, canvas.height);
      }
      return;
    }
    const handleLoad = () => drawFailedRegions(img, canvas, failedRegions);
    img.addEventListener("load", handleLoad);
    if (img.complete && img.naturalWidth > 0) {
      drawFailedRegions(img, canvas, failedRegions);
    }
    return () => img.removeEventListener("load", handleLoad);
  }, [scannedImageUrl, failedRegions]);

  return (
    <div className="input-tool">
      <button
        className="button secondary small"
        type="button"
        disabled={loading || disabled}
        onClick={() => inputRef.current?.click()}
      >
        {loading ? "Escaneando..." : "Escanear partitura (OMR)"}
      </button>
      <input
        ref={inputRef}
        className="sr-only"
        type="file"
        accept="image/jpeg,image/png,image/webp,application/pdf,.jpg,.jpeg,.png,.webp,.pdf"
        tabIndex={-1}
        aria-hidden="true"
        onChange={handleChange}
      />
      {feedback && !loading ? (
        <p
          className={feedback.kind === "error" ? "form-error" : "tool-success"}
          role={feedback.kind === "error" ? "alert" : "status"}
        >
          {feedback.text}
        </p>
      ) : null}
      {scannedImageUrl && failedRegions.length > 0 && (
        <div className="mt-4">
          <p className="text-sm font-medium text-red-600 mb-2">Regiones con baja confianza — revisa el ABC en estas secciones:</p>
          <div className="relative inline-block w-full">
            <img
              ref={imgRef}
              src={scannedImageUrl}
              alt="Partitura escaneada"
              className="max-w-full h-auto block"
            />
            <canvas
              ref={canvasRef}
              className="absolute inset-0 pointer-events-none"
            />
          </div>
        </div>
      )}
    </div>
  );
}
