"use client";

import { useCallback, useEffect, useState } from "react";

const KEY = "finny.learning.done";
const EVENT = "finny:learning-progress";

function read(): string[] {
  try {
    const raw = localStorage.getItem(KEY);
    const list = raw ? JSON.parse(raw) : [];
    return Array.isArray(list) ? list.filter((s) => typeof s === "string") : [];
  } catch {
    return [];
  }
}

/**
 * Chapitres terminés, mémorisés dans CE navigateur (simple confort, aucune donnée envoyée au serveur).
 * Navigation privée ou données effacées : la progression repart de zéro, sans autre conséquence.
 */
export function useProgress() {
  const [done, setDone] = useState<string[]>([]);

  useEffect(() => {
    const sync = () => setDone(read());
    const t = setTimeout(sync, 0);
    window.addEventListener(EVENT, sync);
    return () => {
      clearTimeout(t);
      window.removeEventListener(EVENT, sync);
    };
  }, []);

  const toggle = useCallback((slug: string, value: boolean) => {
    const next = new Set(read());
    if (value) next.add(slug);
    else next.delete(slug);
    try {
      localStorage.setItem(KEY, JSON.stringify([...next]));
    } catch {
      /* stockage indisponible */
    }
    window.dispatchEvent(new Event(EVENT));
  }, []);

  return { done, toggle };
}
