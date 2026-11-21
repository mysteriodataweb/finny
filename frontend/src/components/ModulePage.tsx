import type { LucideIcon } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageHeader } from "@/components/ui/PageHeader";
import { Tabs } from "@/components/ui/Tabs";
import { getNavItem } from "@/lib/nav";

export type Section = {
  title: string;
  icon: LucideIcon;
  empty: string;
  text: string;
  tabs?: string[];
  /** Occupe toute la largeur de la grille. */
  wide?: boolean;
  /** Phase spécifique si différente de celle du module. */
  phase?: string;
};

/** Page d'un module pas encore connecté : en-tête + sections vides (aucune donnée inventée). */
export function ModulePage({ href, sections }: { href: string; sections: Section[] }) {
  const item = getNavItem(href);
  return (
    <>
      <PageHeader item={item} />
      <div className="grid gap-6 lg:grid-cols-2">
        {sections.map((s) => (
          <Card
            key={s.title}
            title={s.title}
            action={s.tabs ? <Tabs items={s.tabs} /> : undefined}
            className={s.wide ? "lg:col-span-2" : ""}
          >
            <EmptyState icon={s.icon} title={s.empty} text={s.text} phase={s.phase ?? item.phase} />
          </Card>
        ))}
      </div>
    </>
  );
}
