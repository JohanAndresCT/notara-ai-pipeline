import { useEffect, useRef, useState } from "react";
import type { ScoreImageRecognitionResult } from "./lib/api";

const MAX_IMAGE_BYTES = 4 * 1024 * 1024;
const ACCEPTED_IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp"];

type Props = {
  hasContent: boolean;
  onConvert: (image: File) => Promise<ScoreImageRecognitionResult>;
  onLoad: (abc: string) => void;
  onRecognition: (image: File, result: ScoreImageRecognitionResult) => void;
};

export default function ScoreImageImporter({
  hasContent,
  onConvert,
  onLoad,
  onRecognition,
}: Props) {
  const uploadRef = useRef<HTMLInputElement>(null);
  const captureRef = useRef<HTMLInputElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [mode, setMode] = useState<"closed" | "camera" | "review">("closed");
  const [image, setImage] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [error, setError] = useState("");
  const [warning, setWarning] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!image) {
      setPreviewUrl("");
      return;
    }
    const url = URL.createObjectURL(image);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [image]);

  useEffect(() => {
    if (mode !== "camera" || !streamRef.current || !videoRef.current) return;
    videoRef.current.srcObject = streamRef.current;
    void videoRef.current.play().catch(() => {
      setError("No se pudo iniciar la vista previa de la cámara.");
    });
  }, [mode]);

  useEffect(
    () => () => {
      streamRef.current?.getTracks().forEach((track) => track.stop());
    },
    [],
  );

  function stopCamera() {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
  }

  function closeDialog() {
    stopCamera();
    setMode("closed");
    setImage(null);
    setError("");
    setWarning("");
    setBusy(false);
  }

  function selectImage(file: File | undefined) {
    setError("");
    setWarning("");
    if (!file) return;
    if (!ACCEPTED_IMAGE_TYPES.includes(file.type)) {
      setError("Elige una imagen JPG, PNG o WebP.");
      return;
    }
    if (file.size === 0 || file.size > MAX_IMAGE_BYTES) {
      setError("La imagen debe tener contenido y no superar los 4 MB.");
      return;
    }
    setImage(file);
    setMode("review");
  }

  async function openCamera() {
    setError("");
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("La cámara no está disponible en este navegador. Puedes usar el selector de fotos.");
      return;
    }
    try {
      streamRef.current = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { facingMode: { ideal: "environment" } },
      });
      setMode("camera");
    } catch {
      setError("No se pudo acceder a la cámara. Revisa los permisos o selecciona una foto.");
    }
  }

  function captureImage() {
    const video = videoRef.current;
    if (!video?.videoWidth || !video.videoHeight) {
      setError("La cámara todavía no está lista. Inténtalo de nuevo.");
      return;
    }
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const context = canvas.getContext("2d");
    if (!context) {
      setError("No se pudo capturar la imagen. Inténtalo de nuevo.");
      return;
    }
    context.drawImage(video, 0, 0);
    canvas.toBlob((blob) => {
      if (!blob) {
        setError("No se pudo capturar la imagen. Inténtalo de nuevo.");
        return;
      }
      if (blob.size > MAX_IMAGE_BYTES) {
        setError("La foto supera los 4 MB permitidos. Aléjate un poco o usa otra imagen.");
        return;
      }
      setImage(new File([blob], "partitura.jpg", { type: "image/jpeg" }));
      stopCamera();
      setMode("review");
      setError("");
    }, "image/jpeg", 0.9);
  }

  async function confirmImage() {
    if (!image || busy) return;
    setBusy(true);
    setError("");
    setWarning("");
    try {
      const result = await onConvert(image);
      if (!result.abc.trim()) throw new Error("No se reconocieron notas en la imagen. Prueba con otra foto más clara.");
      if (result.abc.length > 1000) throw new Error("La conversión supera los 1.000 caracteres. Usa una imagen con menos contenido.");
      onLoad(result.abc);
      onRecognition(image, result);
      setWarning(result.warning ?? "Imagen procesada. Revisa y edita el borrador antes de publicarlo.");
      stopCamera();
      setMode("closed");
      setImage(null);
      setError("");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "No se pudo procesar la imagen.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="input-tool score-image-importer">
      <button className="button secondary small" type="button" onClick={() => { setError(""); uploadRef.current?.click(); }}>
        Subir imagen de partitura
      </button>
      <button className="button secondary small" type="button" onClick={() => { setError(""); void openCamera(); }}>
        Tomar foto
      </button>
      <input
        ref={uploadRef}
        className="sr-only"
        type="file"
        accept="image/jpeg,image/png,image/webp"
        tabIndex={-1}
        aria-hidden="true"
        onChange={(event) => {
          selectImage(event.target.files?.[0]);
          event.target.value = "";
        }}
      />
      <input
        ref={captureRef}
        className="sr-only"
        type="file"
        accept="image/*"
        capture="environment"
        tabIndex={-1}
        aria-hidden="true"
        onChange={(event) => {
          selectImage(event.target.files?.[0]);
          event.target.value = "";
        }}
      />
      {error && mode === "closed" ? (
        <div className="score-image-feedback" role="alert">
          <p className="form-error">{error}</p>
          <button className="button secondary small" type="button" onClick={() => captureRef.current?.click()}>
            Seleccionar o tomar una foto
          </button>
        </div>
      ) : null}
      {warning ? <p className="tool-success" role="status">{warning}</p> : null}
      {mode !== "closed" ? (
        <div className="score-image-backdrop">
          <section className="score-image-dialog" role="dialog" aria-modal="true" aria-labelledby="score-image-title">
            <h2 id="score-image-title">{mode === "camera" ? "Tomar foto de la partitura" : "Revisar imagen"}</h2>
            <p>
              {mode === "camera"
                ? "Coloca la partitura dentro del encuadre y captura la imagen."
                : hasContent
                  ? "Al confirmar, se procesará la imagen y el contenido actual se reemplazará solo cuando termine correctamente."
                  : "Confirma para convertir la imagen en una partitura ABC editable."}
            </p>
            <p className="score-image-privacy">
              Al confirmar, la imagen se enviará a Roboflow para procesarla. Notara no la almacena por la conversión;
              solo se guardará en un reporte privado si después eliges reportar un problema.
            </p>
            {mode === "camera" ? (
              <video ref={videoRef} className="score-image-preview" autoPlay playsInline muted />
            ) : (
              <img
                className="score-image-preview"
                src={previewUrl || undefined}
                alt="Vista previa de la imagen de la partitura"
              />
            )}
            {error ? <p className="form-error" role="alert">{error}</p> : null}
            {busy ? <p role="status">Reconociendo la partitura...</p> : null}
            <div className="score-image-actions">
              <button className="button secondary" type="button" onClick={closeDialog} disabled={busy}>Cancelar</button>
              {mode === "camera" ? (
                <button className="button primary" type="button" onClick={captureImage}>Capturar foto</button>
              ) : (
                <button className="button primary" type="button" onClick={() => void confirmImage()} disabled={busy || !image}>
                  {busy ? "Procesando..." : "Confirmar y procesar"}
                </button>
              )}
            </div>
          </section>
        </div>
      ) : null}
    </div>
  );
}
