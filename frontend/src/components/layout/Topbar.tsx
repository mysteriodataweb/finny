import Link from "next/link";
import { Bell } from "lucide-react";
import { LogoutButton } from "@/components/auth/LogoutButton";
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
        <Link
          href="/intelligence"
          aria-label="Alertes de marché"
          title="Alertes de marché (Market Intelligence)"
          className="grid size-10 place-items-center rounded-full bg-surface hover:bg-accent-soft"
        >
          <Bell className="size-[18px]" />
        </Link>
        <LogoutButton />
      </div>
    </header>
  );
}
