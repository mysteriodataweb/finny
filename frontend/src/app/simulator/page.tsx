import { FlaskConical, Hourglass, ListChecks } from "lucide-react";
import { ModulePage, type Section } from "@/components/ModulePage";

const SECTIONS: Section[] = [
  { title: "Passer un ordre virtuel", icon: FlaskConical, empty: "Simulateur inactif", text: "Ordres market et limit, stop loss et take profit, avec frais, spread et slippage simulés.", tabs: ["Manuel", "Assisté par l'IA"], wide: true },
  { title: "Ordres en attente", icon: Hourglass, empty: "Aucun ordre en attente", text: "Un ordre limit reste en attente tant que le prix réel observé ne remplit pas la condition." },
  { title: "Historique des exécutions", icon: ListChecks, empty: "Aucune exécution", text: "Chaque opération virtuelle est enregistrée avec son prix et ses frais." },
];

export default function SimulatorPage() {
  return <ModulePage href="/simulator" sections={SECTIONS} />;
}
