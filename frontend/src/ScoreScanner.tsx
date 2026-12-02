import { useRef, useState, type ChangeEvent } from "react";
import { scanScore, OmrServiceError, type OmrResult } from "./lib/api";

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

export default function ScoreScanner({ hasContent, onResult, onLoadingChange, disabled }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [loading, setLoading] = useState(false);
  const [feedback, setFeedback] = useState<{ kind: "error" | "success"; text: string } | null>(null);

  function setLoadingState(value: boolean) {
    setLoading(value);
    onLoadingChange?.(value);
  }

  async function handleChange(event: ChangeEvent<HTMLInputElement>) {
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

    setLoadingState(true);
    try {
      const result: OmrResult = await scanScore(file);
      if (result.abc === null) {
        setFeedback({
          kind: "error",
          text: "No se pudieron reconocer los símbolos musicales. Intenta con una imagen más clara.",
        });
        return;
      }
      if (result.abc.length > 1000) {
        setFeedback({
          kind: "error",
          text: "El ABC generado supera los 1.000 caracteres. Usa una imagen con menos compases o recorta la partitura.",
        });
        return;
      }
      onResult(result.abc);
      let text = "El ABC generado es una aproximación. Revísalo antes de publicar.";
      if (result.failed_measures.length > 0) {
        text += ` ${formatMeasures(result.failed_measures)} no se reconocieron bien. Puedes fotografiarlos de nuevo para mejorar el modelo.`;
      }
      setFeedback({ kind: "success", text });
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
    </div>
  );
}
