import { Layers, LineChart, Scale, Wallet } from "lucide-react";
import { ModulePage, type Section } from "@/components/ModulePage";

const SECTIONS: Section[] = [
  { title: "Valeur du portefeuille", icon: Wallet, empty: "Portefeuille non initialisé", text: "Capital initial : 100 USD virtuels. Valorisation continue avec des cours réels.", wide: true },
  { title: "Positions", icon: Layers, empty: "Aucune position", text: "Actifs détenus, quantité, prix moyen, valeur actuelle." },
  { title: "Gains et pertes", icon: Scale, empty: "Aucun résultat", text: "Gains et pertes réalisés et non réalisés.", tabs: ["Réalisés", "Non réalisés"] },
  { title: "Performance vs S&P 500", icon: LineChart, empty: "Pas encore de performance", text: "Comparaison avec l'indice de référence.", wide: true },
];

export default function PortfolioPage() {
  return <ModulePage href="/portfolio" sections={SECTIONS} />;
}
