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
        <Card title="Appearance">
          <div className="flex items-center justify-between gap-4 rounded-xl bg-surface p-4">
            <div>
              <p className="text-sm font-medium">Light / dark theme</p>
              <p className="text-xs text-muted">Your choice is saved in this browser.</p>
            </div>
            <ThemeToggle />
          </div>
        </Card>

        <ApiStatus />

        <Card title="Profile and preferences">
          <EmptyState
            icon={UserRound}
            title="Profile not available yet"
            text="Risk tolerance, followed assets and preferences will be stored in the database."
            phase="2c"
          />
        </Card>

        <Card title="Language">
          <EmptyState
            icon={Languages}
            title="Automatic detection"
            text="Finny replies in English or French, depending on the language you use."
            phase="5"
          />
        </Card>

        <Card title="Security" className="lg:col-span-2">
          <EmptyState
            icon={ShieldCheck}
            title="Optional authentication"
            text="Password login is available and can be enabled on the server."
            phase="9"
          />
        </Card>
      </div>
    </>
  );
}
