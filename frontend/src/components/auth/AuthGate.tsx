"use client";

import { Lock } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { AUTH_EVENT, ApiError, apiGet, apiPost, setToken } from "@/lib/api";

type Status = { auth_required: boolean; configured: boolean; authenticated: boolean };

/**
 * Écran de connexion (Phase 9). Si l'API exige une connexion et que le jeton est absent ou expiré, le contenu
 * est masqué (ses requêtes reçoivent 401, rien n'est affiché). Si l'API est injoignable, le contenu s'affiche quand même : chaque carte montre son erreur.
 */
export function AuthGate({ children }: { children: React.ReactNode }) {
  const [status, setStatus] = useState<Status | null>(null);
  const [checked, setChecked] = useState(false);
  const [generation, setGeneration] = useState(0); // remonte la page après connexion : données rechargées

  const check = useCallback(async () => {
    try {
      setStatus(await apiGet<Status>("/api/auth/status"));
    } catch {
      setStatus(null);
    } finally {
      setChecked(true);
    }
  }, []);

  useEffect(() => {
    const run = async () => {
      await check();
    };
    run();
    window.addEventListener(AUTH_EVENT, run);
    return () => window.removeEventListener(AUTH_EVENT, run);
  }, [check]);

  const locked = Boolean(status && status.auth_required && !status.authenticated);
  // La page reste rendue (masquée) : Next.js exige que le segment soit toujours rendu.
  return (
    <>
      {locked && status && (
        <LoginScreen
          configured={status.configured}
          onLogged={async () => {
            await check();
            setGeneration((g) => g + 1);
          }}
        />
      )}
      <div key={generation} hidden={!checked || locked}>
        {children}
      </div>
    </>
  );
}

function LoginScreen({ configured, onLogged }: { configured: boolean; onLogged: () => void }) {
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await apiPost<{ token: string }>("/api/auth/login", { password });
      setToken(res.token);
      setPassword("");
      onLogged();
    } catch (e) {
      setError(e instanceof ApiError ? (e.status === 429 ? "Trop d'essais : patientez une minute." : e.message) : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-[60vh] place-items-center">
      <form onSubmit={submit} className="w-full max-w-sm rounded-2xl border border-border bg-card p-6">
        <div className="mb-4 flex items-center gap-3">
          <div className="grid size-10 place-items-center rounded-xl bg-burgundy text-white">
            <Lock className="size-5" aria-hidden />
          </div>
          <div>
            <h1 className="text-lg font-semibold">Connexion à Finny Guard</h1>
            <p className="text-xs text-muted">Accès privé à votre assistant.</p>
          </div>
        </div>
        {configured ? (
          <>
            <label className="flex flex-col gap-1 text-xs text-muted">
              Mot de passe
              <input
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground"
                required
              />
            </label>
            <button type="submit" disabled={busy} className="mt-4 w-full rounded-xl bg-burgundy px-4 py-2 text-sm font-medium text-white hover:bg-deep-red disabled:opacity-60">
              {busy ? "Connexion…" : "Se connecter"}
            </button>
          </>
        ) : (
          <p className="text-sm text-negative">Le serveur n&apos;a pas de mot de passe configuré (FINNY_ACCESS_PASSWORD) : accès fermé par sécurité.</p>
        )}
        {error && <p className="mt-3 text-xs text-negative">{error}</p>}
      </form>
    </div>
  );
}
