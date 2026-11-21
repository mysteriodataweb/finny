import { CalendarDays, Landmark, Newspaper } from "lucide-react";
import { ModulePage, type Section } from "@/components/ModulePage";

const SECTIONS: Section[] = [
  { title: "Actualités financières", icon: Newspaper, empty: "Aucune actualité", text: "Actualités Finnhub, avec source, date de publication et entreprises concernées.", tabs: ["Toutes", "Entreprises", "Marché"], wide: true },
  { title: "Indicateurs économiques", icon: Landmark, empty: "Aucun indicateur", text: "Inflation, taux d'intérêt, PIB, chômage et rendements obligataires (FRED)." },
  { title: "Calendrier économique", icon: CalendarDays, empty: "Aucun événement", text: "Publications économiques et résultats d'entreprises à venir." },
];

export default function NewsPage() {
  return <ModulePage href="/news" sections={SECTIONS} />;
}
