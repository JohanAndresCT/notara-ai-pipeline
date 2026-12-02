import { useRef, useState, type FormEvent } from "react";
import AbcFileLoader from "./AbcFileLoader";
import DictationPanel from "./DictationPanel";
import InstrumentRecognizer from "./InstrumentRecognizer";
import ScoreImageImporter from "./ScoreImageImporter";
import ScoreRecognitionReport from "./ScoreRecognitionReport";
import ScoreScanner from "./ScoreScanner";
import {
  convertScoreImage,
  instrumentOptions,
  publishScore,
  type DictationResult,
  type PublishedScore,
  type ScoreRecognitionReportContext,
} from "./lib/api";
import { dictationBlockReason, mergeDictation } from "./lib/dictationMerge";
import Icon from "./Icon";

const emptyErrors: Record<string, string[]> = {};
const MAX_CONTENT = 1000;

export default function ScoreCreatePage() {
  const [format, setFormat] = useState<PublishedScore["format"]>("TEXT");
  const [content, setContent] = useState("");
  const [title, setTitle] = useState("");
  const [instrument, setInstrument] = useState("");
  const [recognizing, setRecognizing] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [aiGenerated, setAiGenerated] = useState(false);
  const [errors, setErrors] = useState(emptyErrors);
  const [formError, setFormError] = useState("");
  const [isPublishing, setIsPublishing] = useState(false);
  const [imageReport, setImageReport] = useState<ScoreRecognitionReportContext | null>(null);
  const contentRef = useRef<HTMLTextAreaElement>(null);

  function insertAbc(text: string) {
    setContent(text);
    setFormat("ABC");
    setAiGenerated(false);
    setErrors((current) => {
      if (!current.content) return current;
      const next = { ...current };
      delete next.content;
      return next;
    });
    window.setTimeout(() => contentRef.current?.focus(), 0);
  }

  // AC-118: only image-recognized content marks the field as AI-generated; typing clears the mark.
  function handleImageLoad(abc: string) {
    insertAbc(abc);
    setAiGenerated(true);
  }

  // HU22 (OMR path) / HU29: the OMR scan has no report context, so drop any earlier image report.
  function handleScanResult(abc: string) {
    handleImageLoad(abc);
    setImageReport(null);
  }

  // BR-025 / DEC-239: empty field → full document; ABC field → append the dictated line.
  function handleDictation(result: DictationResult) {
    const merged = mergeDictation(content, format, result);
    if ("error" in merged) return merged.error;
    insertAbc(merged.content);
    return null;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrors(emptyErrors);
    setFormError("");
    setIsPublishing(true);
    const data = new FormData(event.currentTarget);
    const values = {
      title: String(data.get("title") ?? "").trim(),
      instrument: instrument.trim(),
      description: String(data.get("description") ?? "").trim(),
      format,
      content: String(data.get("content") ?? ""),
    };
    const localErrors: Record<string, string[]> = {};
    if (!values.title) localErrors.title = ["El título es obligatorio."];
    if (!values.instrument) localErrors.instrument = ["El instrumento es obligatorio."];
    if (!values.description) localErrors.description = ["La descripción es obligatoria."];
    if (!values.content.trim()) localErrors.content = ["El contenido de la partitura es obligatorio."];
    else if (values.content.length > 1000) {
      localErrors.content = ["El contenido no puede superar los 1.000 caracteres."];
    }
    if (Object.keys(localErrors).length) {
      setErrors(localErrors);
      setIsPublishing(false);
      return;
    }

    try {
      await publishScore(values);
      window.location.assign("/");
    } catch (error) {
      const requestError = error as Error & { fieldErrors?: Record<string, string[]> };
      setErrors(requestError.fieldErrors ?? emptyErrors);
      setFormError(requestError.message);
    } finally {
      setIsPublishing(false);
    }
  }

  return (
    <>
      <a className="back" href="/"><Icon name="arrowLeft" size={16} /> Volver al inicio</a>
      <header className="page-heading">
        <div><p className="eyebrow"><span className="dot" /> COMPARTE CON TU COMUNIDAD</p><h1 id="score-heading">Crear partitura</h1><p>Convierte una idea musical en algo que otros puedan descubrir.</p></div>
        <span className="step">NUEVA PARTITURA</span>
      </header>
      <form className="editor-grid" onSubmit={handleSubmit} noValidate>
        <section className="form-card" aria-labelledby="score-details-heading">
          <h2 id="score-details-heading">Detalles de la partitura</h2>
          <p className="form-lead">Añade algunos datos para que otros músicos la encuentren.</p>
          <div className="form-row">
            <div className={`field ${errors.title ? "has-error" : ""}`}><label htmlFor="score-title">Título <b>*</b></label><div className="input-wrap"><input id="score-title" name="title" placeholder="p. ej., Mañana en Sol" required value={title} onChange={(event) => setTitle(event.target.value)} aria-invalid={Boolean(errors.title)} /></div>{errors.title?.length ? <FieldError text={errors.title[0]} /> : null}</div>
            <div className={`field ${errors.instrument ? "has-error" : ""}`}><label htmlFor="score-instrument">Instrumento <b>*</b></label><div className="input-wrap"><select id="score-instrument" name="instrument" value={instrument} onChange={(event) => setInstrument(event.target.value)} required aria-invalid={Boolean(errors.instrument)}><option value="" disabled>Selecciona un instrumento</option>{instrumentOptions.map((option) => <option key={option} value={option}>{option}</option>)}</select></div>{errors.instrument?.length ? <FieldError text={errors.instrument[0]} /> : null}</div>
          </div>
          <InstrumentRecognizer
            onInstrument={(detected) => setInstrument(detected)}
            onMetadataChange={(meta) => {
              if (meta.instrument !== null) setInstrument(meta.instrument);
              // Apply title only when the field is currently empty (AC-103, do not overwrite user input).
              if (meta.title !== null && !title.trim()) setTitle(meta.title);
              // composer, time_signature, clef, tempo: no form fields — skipped (Q-033/Q-034).
            }}
            onLoadingChange={setRecognizing}
            disabled={isPublishing}
          />
          <div className={`field ${errors.description ? "has-error" : ""}`}><label htmlFor="score-description">Descripción <b>*</b></label><div className="input-wrap"><input id="score-description" name="description" placeholder="¿Qué inspiró esta partitura?" required aria-invalid={Boolean(errors.description)} /></div>{errors.description?.length ? <FieldError text={errors.description[0]} /> : null}</div>
          <div className="format-picker">
            <label>Formato de partitura <b>*</b></label>
            <div role="group" aria-label="Formato de partitura">
              <button className={format === "TEXT" ? "selected" : ""} type="button" onClick={() => setFormat("TEXT")} aria-pressed={format === "TEXT"}><strong>Texto sin formato</strong><span>Notas musicales libres</span></button>
              <button className={format === "ABC" ? "selected" : ""} type="button" onClick={() => setFormat("ABC")} aria-pressed={format === "ABC"}><strong>Notación ABC</strong><span>Notación musical en texto</span></button>
            </div>
          </div>
          <div className="input-tools" aria-label="Otras formas de crear la partitura" role="group">
            <DictationPanel title={title} disabledReason={dictationBlockReason(content, format)} onResult={handleDictation} />
            <AbcFileLoader hasContent={Boolean(content.trim())} onLoad={insertAbc} />
            <ScoreImageImporter
              hasContent={Boolean(content.trim())}
              onConvert={convertScoreImage}
              onLoad={handleImageLoad}
              onRecognition={(image, result) =>
                setImageReport({
                  image,
                  requestId: result.requestId,
                  modelOutput: result.modelOutput,
                  recognizedAbc: result.abc,
                })
              }
            />
            <ScoreScanner hasContent={Boolean(content.trim())} onResult={handleScanResult} onLoadingChange={setScanning} disabled={isPublishing} />
          </div>
          <div className={`field content-field ${errors.content ? "has-error" : ""} ${aiGenerated ? "ai-generated" : ""}`}>
            <label htmlFor="score-content">Tu partitura <b>*</b></label>
            <textarea ref={contentRef} id="score-content" name="content" maxLength={MAX_CONTENT} required rows={8} value={content} onChange={(event) => { setContent(event.target.value); setAiGenerated(false); }} placeholder={format === "ABC" ? "X:1\nT:Mañana en Sol\nM:4/4\nL:1/8\nK:G\nGABc d2 B2" : "Escribe aquí tu idea musical..."} aria-invalid={Boolean(errors.content)} aria-describedby={errors.content?.length ? "score-content-error" : undefined} data-ai-generated={aiGenerated || undefined} />
            <div className="field-help"><span>Mantenla clara y fácil de leer.</span><strong>{content.length} / 1.000 · Máximo 1.000 caracteres</strong></div>
            {errors.content?.length ? <FieldError id="score-content-error" text={errors.content[0]} /> : null}
          </div>
          {formError ? <p className="form-error" role="alert">{formError}</p> : null}
          <div className="form-actions">
            <a className="button secondary" href="/">Cancelar</a>
            <button className="button primary" type="submit" disabled={isPublishing || recognizing || scanning}>
              {isPublishing ? "Publicando..." : <>Crear partitura <Icon name="arrowRight" size={16} /></>}
            </button>
            <ScoreRecognitionReport
              report={imageReport}
              correctedContent={content}
              correctedFormat={format}
              onSubmitted={() => setImageReport(null)}
            />
          </div>
        </section>
        <aside className="editor-aside">
          <section className="tip-card"><span aria-hidden="true"><Icon name="sparkles" size={20} /></span><div><strong>Una pequeña idea puede llegar lejos.</strong><p>Comparte una melodía, un ejercicio o un boceto. Tu partitura puede inspirar a alguien.</p></div></section>
          <section className="rules"><h3>Antes de publicar</h3><ul><li><Icon name="check" size={14} /> Añade un título y un instrumento.</li><li><Icon name="check" size={14} /> No superes los 1.000 caracteres.</li><li><Icon name="check" size={14} /> Usa saltos de línea para facilitar la lectura.</li></ul></section>
        </aside>
      </form>
    </>
  );
}

function FieldError({ id, text }: { id?: string; text: string }) {
  return <span className="field-error" id={id}>{text}</span>;
}
