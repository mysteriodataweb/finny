"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Menu, X } from "lucide-react";
import { NAV_ITEMS, isActive } from "@/lib/nav";

/** Menu de navigation pour petits écrans (la barre latérale est masquée sous 768 px). */
export function MobileNav() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const close = () => setOpen(false);

  return (
    <div className="md:hidden">
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label="Ouvrir le menu"
        aria-expanded={open}
        className="grid size-10 place-items-center rounded-full bg-surface"
      >
        <Menu className="size-5" />
      </button>

      {open && (
        <div className="fixed inset-0 z-50 flex">
          <button type="button" aria-label="Fermer le menu" className="absolute inset-0 bg-black/40" onClick={close} />
          <nav
            aria-label="Navigation principale"
            className="relative flex w-72 max-w-[85%] flex-col gap-1 overflow-y-auto bg-sidebar p-4 text-white"
          >
            <div className="mb-6 flex items-center justify-between px-2">
              <span className="text-2xl font-bold">
                F<span className="text-deep-red">.</span> <span className="text-base font-semibold">Finny Guard</span>
              </span>
              <button
                type="button"
                onClick={close}
                aria-label="Fermer le menu"
                className="grid size-9 place-items-center rounded-full hover:bg-white/10"
              >
                <X className="size-5" />
              </button>
            </div>
            {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
              const active = isActive(pathname, href);
              return (
                <Link
                  key={href}
                  href={href}
                  onClick={close}
                  aria-current={active ? "page" : undefined}
                  className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm ${
                    active ? "bg-burgundy" : "text-white/70 hover:bg-white/5"
                  }`}
                >
                  <Icon className="size-5" strokeWidth={1.8} aria-hidden />
                  {label}
                </Link>
              );
            })}
          </nav>
        </div>
      )}
    </div>
  );
}
