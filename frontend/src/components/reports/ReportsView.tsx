"use client";

import { RefreshCw } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Card } from "@/components/ui/Card";
import { ApiError, apiGet, apiPost, formatDate, formatDateTime } from "@/lib/api";

type Summary = { report_date: string; status: "draft" | "published" | "sent" | "failed"; generated_at: string | null; sent_at: string | null };
type Report = Summary & { content: string };

const STATUS: Record<Summary["status"], string> = {
  draft: "Brouillon",
  published: "Publié",
  sent: "Publié et envoyé sur Telegram",
  failed: "Publié (envoi Telegram en échec)",
};

/** Page Reports : rapport de 20 h (heure du Maroc), archives, génération à la demande. */
export function ReportsView() {
  const [list, setList] = useState<Summary[] | null>(null);
  const [current, setCurrent] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const poll = useRef<ReturnType<typeof setInterval> | null>(null);

  const open = useCallback(async (day: string) => {
    try {
      setCurrent(await apiGet<Report>(`/api/reports/${day}`));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    }
  }, []);

  const load = useCallback(async () => {
    try {
      const reports = await apiGet<Summary[]>("/api/reports");
      setList(reports);
      setError(null);
      return reports;
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
      return null;
    }
  }, []);

  useEffect(() => {
    const run = async () => {
      const reports = await load();
      if (reports?.[0]) await open(reports[0].report_date);
    };
    run();
    return () => {
      if (poll.current) clearInterval(poll.current);
    };
  }, [load, open]);

  async function generate() {
    setBusy(true);
    setInfo(null);
    const before = list?.[0]?.generated_at ?? null;
    try {
      const res = await apiPost<{ status: string; reason: string | null }>("/api/reports/generate", {});
      setInfo(res.status === "running" ? "Génération déjà en cours…" : "Génération lancée : collecte des données réelles (1 à 3 min).");
      let tries = 0;
      poll.current = setInterval(async () => {
        tries += 1;
        const reports = await load();
        if ((reports?.[0] && reports[0].generated_at !== before) || tries > 24) {
          if (poll.current) clearInterval(poll.current);
          setBusy(false);
          setInfo(tries > 24 ? "Toujours en cours : rechargez la page dans quelques minutes." : null);
          if (reports?.[0]) await open(reports[0].report_date);
        }
      }, 10_000);
    } catch (e) {
      setBusy(false);
      setError(e instanceof ApiError ? e.message : String(e));
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,2.4fr)]">
      <Card
        title="Archives"
        action={
          <button
            type="button"
            onClick={generate}
            disabled={busy}
            className="inline-flex items-center gap-1 rounded-lg bg-burgundy px-2.5 py-1.5 text-xs font-medium text-white hover:bg-deep-red disabled:opacity-60"
          >
            <RefreshCw className={`size-3.5 ${busy ? "animate-spin" : ""}`} aria-hidden /> Générer maintenant
          </button>
        }
      >
        {info && <p className="mb-3 text-xs text-muted">{info}</p>}
        {list && list.length === 0 && <p className="py-4 text-center text-sm text-muted">Aucun rapport pour l&apos;instant.</p>}
        {list && list.length > 0 && (
          <ul className="divide-y divide-border">
            {list.map((r) => (
              <li key={r.report_date}>
                <button
                  type="button"
                  onClick={() => open(r.report_date)}
                  aria-current={current?.report_date === r.report_date}
                  className={`w-full rounded-lg px-2 py-2 text-left text-sm hover:bg-surface ${current?.report_date === r.report_date ? "bg-surface font-medium" : ""}`}
                >
                  {formatDate(r.report_date)}
                  <span className="block text-[11px] font-normal text-muted">{STATUS[r.status]}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
        {error && <p className="mt-2 text-xs text-negative">{error}</p>}
        <p className="mt-3 text-[11px] text-muted">Généré automatiquement chaque jour à 20 h (heure du Maroc) et envoyé sur Telegram.</p>
      </Card>

      <Card title={current ? `Rapport du ${formatDate(current.report_date)}` : "Rapport du jour"}>
        {current ? (
          <>
            <p className="mb-3 text-[11px] text-muted">
              Généré {formatDateTime(current.generated_at)} · {STATUS[current.status]}
            </p>
            <div className="finny-markdown text-sm">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{current.content}</ReactMarkdown>
            </div>
          </>
        ) : (
          <p className="py-8 text-center text-sm text-muted">Aucun rapport sélectionné.</p>
        )}
      </Card>
    </div>
  );
}
