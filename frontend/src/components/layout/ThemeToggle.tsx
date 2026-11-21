"use client";

import { useSyncExternalStore } from "react";
import { Moon, Sun } from "lucide-react";

// Le thème est porté par la classe .dark sur <html> (posée avant l'affichage par le script de layout.tsx).
function subscribe(callback: () => void) {
  const observer = new MutationObserver(callback);
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
  return () => observer.disconnect();
}
const isDark = () => document.documentElement.classList.contains("dark");

export function ThemeToggle() {
  const dark = useSyncExternalStore(subscribe, isDark, () => false);

  function toggle() {
    const next = !dark;
    document.documentElement.classList.toggle("dark", next);
    try {
      localStorage.setItem("finny-theme", next ? "dark" : "light");
    } catch {
      /* stockage indisponible : le thème reste valable pour la session */
    }
  }

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={dark ? "Passer en mode clair" : "Passer en mode sombre"}
      className="grid size-10 place-items-center rounded-full bg-surface text-foreground transition-colors hover:bg-border"
    >
      {dark ? <Sun className="size-[18px]" /> : <Moon className="size-[18px]" />}
    </button>
  );
}
