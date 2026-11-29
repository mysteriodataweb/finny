import {
  BookOpen,
  Brain,
  FileText,
  FlaskConical,
  Globe2,
  History,
  LayoutDashboard,
  Newspaper,
  Settings,
  ShieldCheck,
  Wallet,
  type LucideIcon,
} from "lucide-react";

export type NavItem = {
  href: string;
  label: string;
  icon: LucideIcon;
  /** Phase du plan (docs/01_audit_et_plan.md) où le module reçoit ses données. */
  phase: string;
  description: string;
};

/** Navigation définie par prompt_claude/docs/13_Design_requirement.md §3. */
export const NAV_ITEMS: NavItem[] = [
  { href: "/", label: "Overview", icon: LayoutDashboard, phase: "—", description: "Vue d'ensemble des marchés et du portefeuille." },
  { href: "/markets", label: "Global Market Monitor", icon: Globe2, phase: "3", description: "Indices, actions, secteurs, devises et matières premières." },
  { href: "/intelligence", label: "Market Intelligence", icon: Brain, phase: "5", description: "Mouvements inhabituels, volatilité et analyses de l'IA." },
  { href: "/news", label: "Financial News", icon: Newspaper, phase: "3", description: "Actualités financières et indicateurs économiques." },
  { href: "/simulator", label: "Investment Simulator", icon: FlaskConical, phase: "6", description: "Ordres virtuels market, limit, stop loss et take profit." },
  { href: "/portfolio", label: "Virtual Portfolio", icon: Wallet, phase: "6", description: "Positions, gains et pertes, comparaison au S&P 500." },
  { href: "/guard", label: "Risk Guard", icon: ShieldCheck, phase: "—", description: "L'IA propose une allocation, le Risk Engine la contrôle, Solana Devnet la vérifie et l'enregistre." },
  { href: "/backtesting", label: "Historical Backtesting", icon: History, phase: "6", description: "Tester une stratégie sur des données historiques réelles." },
  { href: "/learning", label: "Financial Learning", icon: BookOpen, phase: "5", description: "Questions sur la bourse, les ETF, les obligations…" },
  { href: "/reports", label: "Reports", icon: FileText, phase: "9", description: "Rapport financier quotidien de 20 h (heure du Maroc)." },
  { href: "/settings", label: "Settings", icon: Settings, phase: "—", description: "Préférences, thème et état des services." },
];

export function getNavItem(href: string): NavItem {
  const item = NAV_ITEMS.find((i) => i.href === href);
  if (!item) throw new Error(`Route inconnue dans NAV_ITEMS : ${href}`);
  return item;
}

export function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname.startsWith(href);
}
