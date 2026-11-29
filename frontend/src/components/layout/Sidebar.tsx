"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { NAV_ITEMS, isActive } from "@/lib/nav";

/** Barre latérale sombre « flottante » (tablette : icônes seules ; grand écran : icônes + libellés). */
export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="sticky top-4 hidden h-[calc(100dvh-2rem)] w-[76px] shrink-0 flex-col rounded-3xl bg-sidebar py-6 text-white md:flex xl:w-60">
      <Link href="/" className="mb-8 flex items-center gap-2 px-6 text-2xl font-bold tracking-tight">
        <span>
          F<span className="text-deep-red">.</span>
        </span>
        <span className="hidden text-base font-semibold xl:inline">Finny Guard</span>
      </Link>

      <nav aria-label="Navigation principale" className="flex flex-1 flex-col gap-1 overflow-y-auto px-3">
        {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
          const active = isActive(pathname, href);
          return (
            <Link
              key={href}
              href={href}
              title={label}
              aria-current={active ? "page" : undefined}
              className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition-colors ${
                active ? "bg-burgundy text-white" : "text-white/60 hover:bg-white/5 hover:text-white"
              }`}
            >
              <Icon className="size-5 shrink-0" strokeWidth={1.8} aria-hidden />
              <span className="hidden truncate xl:inline">{label}</span>
            </Link>
          );
        })}
      </nav>
    </aside>
  );
}
