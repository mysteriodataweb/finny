import { BarChart3, SlidersHorizontal } from "lucide-react";
import { ModulePage, type Section } from "@/components/ModulePage";

const SECTIONS: Section[] = [
  { title: "Configurer un test", icon: SlidersHorizontal, empty: "Aucun test configuré", text: "Choisir un actif, une période et une stratégie." },
  { title: "Résultats", icon: BarChart3, empty: "Aucun résultat", text: "Rendement, pertes, drawdown, comparaison au S&P 500 — sans biais d'anticipation." },
];

export default function BacktestingPage() {
  return <ModulePage href="/backtesting" sections={SECTIONS} />;
}
