import { Languages, ShieldCheck, UserRound } from "lucide-react";
import { ApiStatus } from "@/components/ApiStatus";
import { ThemeToggle } from "@/components/layout/ThemeToggle";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageHeader } from "@/components/ui/PageHeader";
import { getNavItem } from "@/lib/nav";

export default function SettingsPage() {
  return (
    <>
      <PageHeader item={getNavItem("/settings")} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Apparence">
          <div className="flex items-center justify-between gap-4 rounded-xl bg-surface p-4">
            <div>
              <p className="text-sm font-medium">Thème clair / sombre</p>
              <p className="text-xs text-muted">Votre choix est mémorisé dans ce navigateur.</p>
            </div>
            <ThemeToggle />
          </div>
        </Card>

        <ApiStatus />

        <Card title="Profil et préférences">
          <EmptyState
            icon={UserRound}
            title="Profil pas encore disponible"
            text="Tolérance au risque, actifs suivis et préférences seront enregistrés en base de données."
            phase="2c"
          />
        </Card>

        <Card title="Langue">
          <EmptyState
            icon={Languages}
            title="Détection automatique"
            text="Finny répondra en français ou en anglais selon la langue utilisée."
            phase="5"
          />
        </Card>

        <Card title="Sécurité" className="lg:col-span-2">
          <EmptyState
            icon={ShieldCheck}
            title="Authentification à venir"
            text="Une connexion sécurisée sera ajoutée avant tout déploiement public avec des données personnelles."
            phase="9"
          />
        </Card>
      </div>
    </>
  );
}
