import { Bell, UserRound } from "lucide-react";
import { SearchBox } from "@/components/markets/SearchBox";
import { MobileNav } from "./MobileNav";
import { ThemeToggle } from "./ThemeToggle";

/** Barre du haut : recherche, thème, notifications, profil. */
export function Topbar() {
  return (
    <header className="flex items-center gap-3">
      <MobileNav />

      <SearchBox />

      <div className="ml-auto flex shrink-0 items-center gap-2">
        <ThemeToggle />
        <button
          type="button"
          aria-label="Notifications : aucune"
          title="Alertes : page Market Intelligence"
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
