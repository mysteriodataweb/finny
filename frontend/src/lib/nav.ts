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
  { href: "/", label: "Overview", icon: LayoutDashboard, phase: "—", description: "Overview of the markets and your portfolio." },
  { href: "/markets", label: "Global Market Monitor", icon: Globe2, phase: "3", description: "Indices, stocks, sectors, currencies and commodities." },
  { href: "/intelligence", label: "Market Intelligence", icon: Brain, phase: "5", description: "Unusual movements, volatility and AI analyses." },
  { href: "/news", label: "Financial News", icon: Newspaper, phase: "3", description: "Financial news and economic indicators." },
  { href: "/simulator", label: "Investment Simulator", icon: FlaskConical, phase: "6", description: "Virtual market, limit, stop loss and take profit orders." },
  { href: "/portfolio", label: "Virtual Portfolio", icon: Wallet, phase: "6", description: "Positions, gains and losses, comparison with the S&P 500." },
  { href: "/guard", label: "Risk Guard", icon: ShieldCheck, phase: "—", description: "The AI proposes an allocation, the Risk Engine checks it, Solana Devnet verifies and records it." },
  { href: "/backtesting", label: "Historical Backtesting", icon: History, phase: "6", description: "Test a strategy on real historical data." },
  { href: "/learning", label: "Financial Learning", icon: BookOpen, phase: "5", description: "Lessons and questions about stocks, ETFs, bonds…" },
  { href: "/reports", label: "Reports", icon: FileText, phase: "9", description: "Daily financial report at 8 pm (Morocco time)." },
  { href: "/settings", label: "Settings", icon: Settings, phase: "—", description: "Preferences, theme and service status." },
];

export function getNavItem(href: string): NavItem {
  const item = NAV_ITEMS.find((i) => i.href === href);
  if (!item) throw new Error(`Route inconnue dans NAV_ITEMS : ${href}`);
  return item;
}

export function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname.startsWith(href);
}
