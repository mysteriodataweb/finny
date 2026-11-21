import { GraduationCap, MessageCircle } from "lucide-react";
import { ModulePage, type Section } from "@/components/ModulePage";

const SECTIONS: Section[] = [
  { title: "Poser une question", icon: MessageCircle, empty: "Assistant pas encore connecté", text: "Bourse, actions, ETF, obligations, dividendes, analyse fondamentale et technique, gestion des risques.", wide: true },
  { title: "Thèmes", icon: GraduationCap, empty: "Contenu à venir", text: "Explications adaptées à un niveau débutant, en français ou en anglais.", tabs: ["Débutant", "Intermédiaire"], wide: true },
];

export default function LearningPage() {
  return <ModulePage href="/learning" sections={SECTIONS} />;
}
