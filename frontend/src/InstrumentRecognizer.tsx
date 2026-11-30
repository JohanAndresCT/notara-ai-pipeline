import { useRef, useState } from "react";
import { recognizeInstrument } from "./lib/api";

const ALLOWED_TYPES = new Set(["image/jpeg", "image/png", "image/webp", "application/pdf"]);
const MAX_BYTES = 10 * 1024 * 1024;

type Props = {
  onInstrument: (instrument: string) => void;
  onLoadingChange?: (loading: boolean) => void;
  disabled?: boolean;
};

export default function InstrumentRecognizer({ onInstrument, onLoadingChange, disabled }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [loading, setLoading] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");

  function setLoadingState(value: boolean) {
    setLoading(value);
    onLoadingChange?.(value);
  }

  async function handleChange(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;

    setStatusMsg("");

    if (!ALLOWED_TYPES.has(file.type)) {
      setStatusMsg("Tipo de archivo no permitido. Usa JPG, PNG, WEBP o PDF.");
      if (inputRef.current) inputRef.current.value = "";
      return;
    }

    if (file.size > MAX_BYTES) {
      setStatusMsg("El archivo supera los 10 MB.");
      if (inputRef.current) inputRef.current.value = "";
      return;
    }

    setLoadingState(true);
    try {
      const { instrument } = await recognizeInstrument(file);
      if (instrument !== null) {
        onInstrument(instrument);
        setStatusMsg("Instrumento identificado: " + instrument);
      } else {
        setStatusMsg("No se pudo identificar el instrumento. Por favor selecciónalo manualmente");
      }
    } catch {
      setStatusMsg("El análisis no está disponible en este momento. Selecciona el instrumento manualmente");
    } finally {
      setLoadingState(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  return (
    <div className="field mt-2">
      <p className="form-lead" style={{ marginBottom: "0.5rem" }}>
        Identificar instrumento desde partitura
      </p>
      <p className="text-sm" style={{ color: "var(--muted)", marginBottom: "0.5rem", fontSize: "0.8rem" }}>
        Esta imagen o PDF puede ser procesada por un proveedor de inteligencia artificial externo
        para identificar el instrumento. El archivo no es almacenado por Notara.
      </p>
      <input
        ref={inputRef}
        type="file"
        accept=".jpg,.jpeg,.png,.webp,.pdf"
        disabled={loading || disabled}
        onChange={handleChange}
        style={{ fontSize: "0.875rem" }}
      />
      {loading && (
        <p className="text-sm mt-2" style={{ color: "var(--muted)", fontSize: "0.85rem" }}>
          Analizando...
        </p>
      )}
      {statusMsg && !loading && (
        <p className="text-sm mt-2" style={{ fontSize: "0.85rem", color: statusMsg.startsWith("Instrumento") ? "var(--brand)" : "var(--red)" }}>
          {statusMsg}
        </p>
      )}
    </div>
  );
}
