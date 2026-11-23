"use client";

import { useRef, useState } from "react";
import { Loader2, Mic, Square } from "lucide-react";
import type { Transcript } from "@/lib/api";
import { ApiError, apiUpload } from "@/lib/api";

const MAX_SECONDS = 120;

/** Extension de fichier selon le format produit par le navigateur (Chrome/Firefox : webm ; Safari : mp4). */
function extensionFor(mime: string): string {
  if (mime.includes("webm")) return "webm";
  if (mime.includes("ogg")) return "ogg";
  if (mime.includes("mp4") || mime.includes("aac")) return "m4a";
  if (mime.includes("wav")) return "wav";
  return "webm";
}

/**
 * Enregistre un message vocal, le fait transcrire par Groq Whisper (backend) et renvoie le texte.
 * Le texte n'est PAS envoyé automatiquement : l'utilisateur le relit (la transcription peut se tromper).
 */
export function VoiceButton({ onText, disabled }: { onText: (text: string) => void; disabled?: boolean }) {
  const [state, setState] = useState<"idle" | "recording" | "transcribing">("idle");
  const [error, setError] = useState<string | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  async function start() {
    setError(null);
    if (typeof window === "undefined" || !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setError("Enregistrement audio non pris en charge par ce navigateur.");
      return;
    }
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      setError("Accès au micro refusé : autorisez-le dans les réglages du navigateur.");
      return;
    }
    const rec = new MediaRecorder(stream);
    const chunks: Blob[] = [];
    rec.ondataavailable = (e) => {
      if (e.data.size > 0) chunks.push(e.data);
    };
    rec.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      if (timer.current) clearTimeout(timer.current);
      const mime = rec.mimeType || "audio/webm";
      const blob = new Blob(chunks, { type: mime });
      if (blob.size === 0) {
        setState("idle");
        setError("Enregistrement vide.");
        return;
      }
      setState("transcribing");
      try {
        const t = await apiUpload<Transcript>("/api/speech/transcribe", "audio", blob, `message.${extensionFor(mime)}`);
        onText(t.text);
      } catch (e) {
        const err = e instanceof ApiError ? e : new ApiError(String(e), 0);
        setError(err.status === 429 ? `Quota atteint : réessayez dans ${err.retryAfter ?? 60} s.` : err.message);
      } finally {
        setState("idle");
      }
    };
    recorder.current = rec;
    rec.start();
    setState("recording");
    timer.current = setTimeout(() => {
      if (rec.state === "recording") rec.stop();
    }, MAX_SECONDS * 1000);
  }

  function stop() {
    if (recorder.current?.state === "recording") recorder.current.stop();
  }

  const label =
    state === "recording" ? "Arrêter l'enregistrement" : state === "transcribing" ? "Transcription…" : "Dicter un message";

  return (
    <div className="relative">
      <button
        type="button"
        onClick={state === "recording" ? stop : start}
        disabled={disabled || state === "transcribing"}
        aria-label={label}
        title={label}
        className={`grid size-11 shrink-0 place-items-center rounded-full transition-colors disabled:opacity-40 ${
          state === "recording" ? "animate-pulse bg-negative text-white" : "bg-surface text-foreground hover:bg-border"
        }`}
      >
        {state === "recording" ? (
          <Square className="size-4" />
        ) : state === "transcribing" ? (
          <Loader2 className="size-4 animate-spin" />
        ) : (
          <Mic className="size-4" />
        )}
      </button>
      {error && (
        <p role="alert" className="absolute bottom-full right-0 mb-2 w-56 rounded-xl bg-negative/10 p-2 text-[11px] text-negative">
          {error}
        </p>
      )}
    </div>
  );
}
