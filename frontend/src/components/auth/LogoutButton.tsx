"use client";

import { LogOut, UserRound } from "lucide-react";
import { useEffect, useState } from "react";
import { AUTH_CHANGED, AUTH_EVENT, getToken, setToken } from "@/lib/api";

/** Profil : bouton de déconnexion quand une session est ouverte (le jeton est simplement oublié). */
export function LogoutButton() {
  const [logged, setLogged] = useState(false);
  useEffect(() => {
    const sync = () => setLogged(Boolean(getToken()));
    const t = setTimeout(sync, 0);
    window.addEventListener(AUTH_CHANGED, sync);
    return () => {
      clearTimeout(t);
      window.removeEventListener(AUTH_CHANGED, sync);
    };
  }, []);

  if (!logged) {
    return (
      <div role="img" aria-label="Profil" className="grid size-10 place-items-center rounded-full bg-burgundy text-white">
        <UserRound className="size-[18px]" />
      </div>
    );
  }
  return (
    <button
      type="button"
      onClick={() => {
        setToken(null);
        window.dispatchEvent(new Event(AUTH_EVENT));
      }}
      aria-label="Se déconnecter"
      title="Se déconnecter"
      className="grid size-10 place-items-center rounded-full bg-burgundy text-white hover:bg-deep-red"
    >
      <LogOut className="size-[18px]" />
    </button>
  );
}
