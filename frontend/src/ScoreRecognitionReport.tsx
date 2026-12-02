import { useEffect, useRef, useState } from "react";
import {
  submitScoreRecognitionReport,
  type PublishedScore,
  type ScoreRecognitionReportContext,
} from "./lib/api";

type Props = {
  report: ScoreRecognitionReportContext | null;
  correctedContent: string;
  correctedFormat: PublishedScore["format"];
  onSubmitted: () => void;
};

export default function ScoreRecognitionReport({
  report,
  correctedContent,
  correctedFormat,
  onSubmitted,
}: Props) {
  const [isOpen, setIsOpen] = useState(false);
  const [comment, setComment] = useState("");
  const [error, setError] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [savedReportId, setSavedReportId] = useState("");
  const buttonRef = useRef<HTMLButtonElement>(null);
  const commentRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (!report) return;
    setComment("");
    setError("");
    setSavedReportId("");
  }, [report]);

  useEffect(() => {
    if (!isOpen) return;
    commentRef.current?.focus();
    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape" && !isSaving) setIsOpen(false);
    }
    window.addEventListener("keydown", handleEscape);
    return () => {
      window.removeEventListener("keydown", handleEscape);
      buttonRef.current?.focus();
    };
  }, [isOpen, isSaving]);

  async function saveReport() {
    if (!report || isSaving) return;
    setIsSaving(true);
    setError("");
    try {
      const reportId = await submitScoreRecognitionReport({
        context: report,
        correctedContent,
        correctedFormat,
        comment: comment.trim(),
      });
      setSavedReportId(reportId);
      setIsOpen(false);
      onSubmitted();
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "No se pudo guardar el reporte. Inténtalo de nuevo.",
      );
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <div className="score-report-control">
      {report && !savedReportId ? (
        <button
          ref={buttonRef}
          className="button report-problem"
          type="button"
          onClick={() => {
            setError("");
            setIsOpen(true);
          }}
        >
          <span className="report-problem-icon" aria-hidden="true">!</span>
          Reportar un problema
        </button>
      ) : null}
      {savedReportId ? (
        <p className="score-report-success" role="status">
          Reporte guardado localmente para revisión. No se envió a ningún modelo.
        </p>
      ) : null}
      {isOpen && report ? (
        <div className="score-report-backdrop">
          <section
            className="score-report-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="score-report-title"
            onKeyDown={(event) => {
              if (event.key !== "Tab") return;
              const focusable = event.currentTarget.querySelectorAll<HTMLElement>(
                "button:not(:disabled), textarea:not(:disabled)",
              );
              const first = focusable.item(0);
              const last = focusable.item(focusable.length - 1);
              if (event.shiftKey && document.activeElement === first) {
                event.preventDefault();
                last?.focus();
              } else if (!event.shiftKey && document.activeElement === last) {
                event.preventDefault();
                first?.focus();
              }
            }}
          >
            <h2 id="score-report-title">Reportar un problema</h2>
            <p>
              Se guardarán la imagen, las salidas JSON, el ABC reconocido, el contenido actual y tu
              comentario en el almacenamiento privado de esta instalación para revisión futura.
              No se enviarán a Roboflow ni a otro modelo.
            </p>
            <div className="field">
              <label htmlFor="score-report-comment">¿Qué error detectaste? (opcional)</label>
              <textarea
                ref={commentRef}
                id="score-report-comment"
                rows={4}
                maxLength={1000}
                value={comment}
                onChange={(event) => setComment(event.target.value)}
                placeholder="Por ejemplo: la segunda nota debería ser Re, no Mi."
              />
              <div className="field-help">
                <span>El contenido se conservará para revisión manual antes de cualquier uso en entrenamiento.</span>
                <strong>{comment.length} / 1.000</strong>
              </div>
            </div>
            {error ? <p className="form-error" role="alert">{error}</p> : null}
            <div className="score-report-actions">
              <button
                className="button secondary"
                type="button"
                onClick={() => setIsOpen(false)}
                disabled={isSaving}
              >
                Cancelar
              </button>
              <button
                className="button report-problem"
                type="button"
                onClick={() => void saveReport()}
                disabled={isSaving}
              >
                {isSaving ? "Guardando..." : "Guardar reporte"}
              </button>
            </div>
          </section>
        </div>
      ) : null}
    </div>
  );
}
