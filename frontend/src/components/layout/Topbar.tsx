import { Bell, Search, UserRound } from "lucide-react";
import { MobileNav } from "./MobileNav";
import { ThemeToggle } from "./ThemeToggle";

/** Barre du haut : recherche, thème, notifications, profil. */
export function Topbar() {
  return (
    <header className="flex items-center gap-3">
      <MobileNav />

      <label className="relative min-w-0 flex-1 sm:max-w-sm">
        <span className="sr-only">Rechercher une entreprise ou un symbole</span>
        <Search className="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted" />
        <input
          type="search"
          disabled
          placeholder="Rechercher un actif (bientôt)"
          title="La recherche d'actifs arrive avec le Market Data Engine (Phase 3)"
          className="h-10 w-full rounded-full bg-surface pl-11 pr-4 text-sm placeholder:text-muted disabled:cursor-not-allowed"
        />
      </label>

      <div className="ml-auto flex shrink-0 items-center gap-2">
        <ThemeToggle />
        <button
          type="button"
          aria-label="Notifications : aucune"
          title="Les alertes de marché arrivent en Phase 5"
          className="grid size-10 place-items-center rounded-full bg-surface"
        >
          <Bell className="size-[18px]" />
        </button>
        <div
          role="img"
          aria-label="Profil"
          title="Profil utilisateur — l'authentification est prévue avant le déploiement public"
          className="grid size-10 place-items-center rounded-full bg-burgundy text-white"
        >
          <UserRound className="size-[18px]" />
        </div>
      </div>
    </header>
  );
}
