"use client";

import { Loader2, Square, Volume2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { ApiError, apiPostBlob } from "@/lib/api";

/** Lit une réponse avec la voix Gemini (POST /api/speech/synthesize). Extrait limité côté backend. */
export function ListenButton({ text, language }: { text: string; language: string | null }) {
  const [state, setState] = useState<"idle" | "loading" | "playing">("idle");
  const [error, setError] = useState<string | null>(null);
  const audio = useRef<HTMLAudioElement | null>(null);
  const url = useRef<string | null>(null);

  useEffect(
    () => () => {
      audio.current?.pause();
      if (url.current) URL.revokeObjectURL(url.current);
    },
    [],
  );

  async function toggle() {
    if (state === "playing") {
      audio.current?.pause();
      setState("idle");
      return;
    }
    setError(null);
    try {
      if (!url.current) {
        setState("loading");
        const blob = await apiPostBlob("/api/speech/synthesize", { text, language: language === "en" ? "en" : language === "fr" ? "fr" : null });
        url.current = URL.createObjectURL(blob);
      }
      audio.current = new Audio(url.current);
      audio.current.onended = () => setState("idle");
      await audio.current.play();
      setState("playing");
    } catch (e) {
      setState("idle");
      setError(e instanceof ApiError ? e.message : "Lecture impossible.");
    }
  }

  return (
    <span className="inline-flex items-center gap-2">
      <button
        type="button"
        onClick={toggle}
        disabled={state === "loading"}
        className="inline-flex items-center gap-1 rounded-full bg-card px-2 py-0.5 text-[11px] text-muted hover:text-foreground disabled:opacity-60"
        aria-label={state === "playing" ? "Arrêter la lecture" : "Écouter la réponse"}
      >
        {state === "loading" ? <Loader2 className="size-3 animate-spin" aria-hidden /> : state === "playing" ? <Square className="size-3" aria-hidden /> : <Volume2 className="size-3" aria-hidden />}
        {state === "playing" ? "Arrêter" : "Écouter"}
      </button>
      {error && <span className="text-[11px] text-negative">{error}</span>}
    </span>
  );
}
