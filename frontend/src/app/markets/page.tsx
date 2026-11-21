import { ArrowUpDown, CandlestickChart, Clock, Coins, PieChart, Star, TrendingUp } from "lucide-react";
import { ModulePage, type Section } from "@/components/ModulePage";

const SECTIONS: Section[] = [
  { title: "Indices boursiers", icon: TrendingUp, empty: "Aucun indice chargé", text: "S&P 500, Nasdaq, Dow Jones et autres indices disponibles selon le plan Twelve Data." },
  { title: "Watchlist", icon: Star, empty: "Watchlist vide", text: "Ajoutez des actions (NVIDIA, Apple…) à suivre dès que la recherche sera active." },
  { title: "Hausses et baisses", icon: ArrowUpDown, empty: "Aucune donnée", text: "Top des hausses et des baisses quand des données fiables sont disponibles.", tabs: ["Hausses", "Baisses"] },
  { title: "Secteurs", icon: PieChart, empty: "Aucune donnée sectorielle", text: "Technologie, énergie, santé, finance, industrie…" },
  { title: "Graphique", icon: CandlestickChart, empty: "Aucun graphique", text: "Graphiques intraday et historiques (lignes ou chandeliers), avec source et horodatage.", tabs: ["Ligne", "Chandeliers"], wide: true },
  { title: "Devises et matières premières", icon: Coins, empty: "Aucune donnée", text: "Selon la disponibilité réelle chez les fournisseurs et le plan d'abonnement." },
  { title: "Statut des marchés", icon: Clock, empty: "Statut inconnu", text: "Ouverture et fermeture des séances lorsque l'information est disponible." },
];

export default function MarketsPage() {
  return <ModulePage href="/markets" sections={SECTIONS} />;
}
