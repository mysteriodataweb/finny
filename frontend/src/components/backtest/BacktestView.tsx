"use client";

import { useMemo, useState } from "react";
import { ComparisonChart } from "@/components/charts/ComparisonChart";
import { Card } from "@/components/ui/Card";
import { ApiError, apiPost, formatDate, formatNumber, formatPercent, formatPrice } from "@/lib/api";

type Metrics = {
  start?: string;
  end?: string;
  days: number;
  invested_capital?: number;
  final_value?: number;
  total_return_pct?: number;
  cagr_pct?: number | null;
  max_drawdown_pct?: number;
  volatility_annual_pct?: number | null;
  sharpe_ratio_rf0?: number | null;
  trades?: number;
  total_fees?: number;
  exposure_pct?: number;
};

type BacktestResult = {
  symbol: string;
  tracks_index: string | null;
  strategy: string;
  period: string;
  capital: number;
  metrics: Metrics;
  benchmark: { symbol: string; tracks_index: string; metrics: Metrics | null };
  curve: { date: string; strategy: number; benchmark: number | null }[];
  trades: { date: string; side: string; quantity: number; price: number; observed_open: number; fees: number; reason: string }[];
  notes: string[];
  limitations: string[];
  source: { provider: string; retrieved_at: string; from_cache: boolean };
};

const STRATEGIES = {
  buy_and_hold: { label: "Acheter et conserver", help: "Tout le capital est investi à l'ouverture du premier jour, puis conservé." },
  sma_crossover: {
    label: "Croisement de moyennes mobiles",
    help: "Achat quand la moyenne courte passe au-dessus de la longue, vente dans le cas inverse. Signal à la clôture, exécution à l'ouverture du lendemain.",
  },
  dca: { label: "Investissement mensuel", help: "Le capital est versé en parts égales le premier jour de bourse de chaque mois." },
} as const;

type Strategy = keyof typeof STRATEGIES;

const ROWS: { key: keyof Metrics; label: string; kind: "pct" | "money" | "num" | "int" }[] = [
  { key: "total_return_pct", label: "Rendement total", kind: "pct" },
  { key: "cagr_pct", label: "Rendement annualisé (CAGR)", kind: "pct" },
  { key: "max_drawdown_pct", label: "Pire baisse depuis un sommet (drawdown)", kind: "pct" },
  { key: "volatility_annual_pct", label: "Volatilité annualisée", kind: "pct" },
  { key: "sharpe_ratio_rf0", label: "Ratio de Sharpe (taux sans risque 0 %)", kind: "num" },
  { key: "final_value", label: "Valeur finale", kind: "money" },
  { key: "total_fees", label: "Frais payés", kind: "money" },
  { key: "trades", label: "Opérations", kind: "int" },
  { key: "exposure_pct", label: "Temps investi", kind: "pct" },
];

function cell(m: Metrics | null | undefined, row: (typeof ROWS)[number]): string {
  const v = m?.[row.key];
  if (v === null || v === undefined || typeof v === "string") return "—";
  if (row.kind === "pct") return row.key === "exposure_pct" ? `${formatNumber(v, 1)} %` : formatPercent(v);
  if (row.kind === "money") return formatPrice(v, "USD");
  if (row.kind === "int") return String(v);
  return formatNumber(v);
}

/** Page Historical Backtesting : configuration, résultats, comparaison à SPY, limites affichées. */
export function BacktestView() {
  const [symbol, setSymbol] = useState("AAPL");
  const [period, setPeriod] = useState("3y");
  const [strategy, setStrategy] = useState<Strategy>("buy_and_hold");
  const [capital, setCapital] = useState("100");
  const [shortW, setShortW] = useState("20");
  const [longW, setLongW] = useState("50");
  const [months, setMonths] = useState("12");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<BacktestResult | null>(null);

  async function run(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      setResult(
        await apiPost<BacktestResult>("/api/backtest", {
          symbol: symbol.trim().toUpperCase(),
          period,
          strategy,
          capital: Number(capital.replace(",", ".")),
          short_window: Number(shortW),
          long_window: Number(longW),
          months: Number(months),
        }),
      );
    } catch (e) {
      setError(e instanceof ApiError ? (e.status === 429 ? `Quota atteint : réessayez dans ${e.retryAfter ?? 60} s.` : e.message) : String(e));
    } finally {
      setBusy(false);
    }
  }

  const points = useMemo(() => {
    if (!result || result.curve.length < 2) return [];
    const a0 = result.curve[0].strategy;
    const b0 = result.curve.find((p) => p.benchmark !== null)?.benchmark ?? null;
    // DCA : la valeur grossit avec les versements ; la base 100 compare alors des montants, pas des rendements.
    return result.curve.map((p) => ({ iso: p.date, a: (p.strategy / a0) * 100, b: p.benchmark !== null && b0 ? (p.benchmark / b0) * 100 : null }));
  }, [result]);

  const input = "w-full min-w-0 rounded-lg border border-border bg-card px-2.5 py-1.5 text-sm";
  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.6fr)]">
      <Card title="Configurer un test">
        <form onSubmit={run} className="flex flex-col gap-3">
          <div className="grid grid-cols-2 gap-2">
            <label className="flex flex-col gap-1 text-xs text-muted">
              Actif
              <input className={input} value={symbol} maxLength={15} onChange={(e) => setSymbol(e.target.value.toUpperCase())} />
            </label>
            <label className="flex flex-col gap-1 text-xs text-muted">
              Période
              <select className={input} value={period} onChange={(e) => setPeriod(e.target.value)}>
                <option value="1y">1 an</option>
                <option value="3y">3 ans</option>
                <option value="5y">5 ans</option>
                <option value="10y">10 ans</option>
              </select>
            </label>
            <label className="col-span-2 flex flex-col gap-1 text-xs text-muted">
              Stratégie
              <select className={input} value={strategy} onChange={(e) => setStrategy(e.target.value as Strategy)}>
                {Object.entries(STRATEGIES).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-xs text-muted">
              Capital (USD fictifs)
              <input className={input} inputMode="decimal" value={capital} onChange={(e) => setCapital(e.target.value)} />
            </label>
            {strategy === "sma_crossover" && (
              <>
                <label className="flex flex-col gap-1 text-xs text-muted">
                  Moyenne courte (jours)
                  <input className={input} inputMode="numeric" value={shortW} onChange={(e) => setShortW(e.target.value)} />
                </label>
                <label className="flex flex-col gap-1 text-xs text-muted">
                  Moyenne longue (jours)
                  <input className={input} inputMode="numeric" value={longW} onChange={(e) => setLongW(e.target.value)} />
                </label>
              </>
            )}
            {strategy === "dca" && (
              <label className="flex flex-col gap-1 text-xs text-muted">
                Nombre de versements mensuels
                <input className={input} inputMode="numeric" value={months} onChange={(e) => setMonths(e.target.value)} />
              </label>
            )}
          </div>
          <p className="text-xs text-muted">{STRATEGIES[strategy].help}</p>
          <button type="submit" disabled={busy} className="rounded-xl bg-burgundy px-4 py-2 text-sm font-medium text-white hover:bg-deep-red disabled:opacity-60">
            {busy ? "Calcul sur l'historique réel…" : "Lancer le backtest"}
          </button>
          {error && <p className="text-xs text-negative">{error}</p>}
          <p className="text-[11px] text-muted">Coût : 1 à 2 crédits Twelve Data (actif + SPY), résultats en cache 1 h.</p>
        </form>
      </Card>

      <div className="flex min-w-0 flex-col gap-6">
        {!result ? (
          <Card title="Résultats">
            <p className="py-8 text-center text-sm text-muted">Configurez un test puis lancez-le : les résultats sont calculés en Python sur les cours historiques réels.</p>
          </Card>
        ) : (
          <>
            <Card title={`${STRATEGIES[result.strategy as Strategy]?.label ?? result.strategy} — ${result.symbol}`}>
              <p className="mb-3 text-xs text-muted">
                Du {formatDate(result.metrics.start)} au {formatDate(result.metrics.end)} · {result.metrics.days} séances · capital {formatPrice(result.capital, "USD")}
              </p>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[420px] text-left text-sm tabular-nums">
                  <thead className="text-xs text-muted">
                    <tr>
                      <th className="pb-2 font-medium">Indicateur</th>
                      <th className="pb-2 text-right font-medium">{result.symbol}</th>
                      <th className="pb-2 text-right font-medium">S&amp;P 500 (SPY, acheter et conserver)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {ROWS.map((r) => (
                      <tr key={r.key}>
                        <td className="py-1.5 text-muted">{r.label}</td>
                        <td className="py-1.5 text-right">{cell(result.metrics, r)}</td>
                        <td className="py-1.5 text-right">{cell(result.benchmark.metrics, r)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {result.notes.length > 0 && (
                <ul className="mt-3 space-y-1">
                  {result.notes.slice(0, 6).map((n) => (
                    <li key={n} className="text-xs text-amber-700 dark:text-amber-300">
                      {n}
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            <Card title="Évolution comparée (base 100)">
              <ComparisonChart
                points={points}
                labels={{ a: `${result.symbol} — stratégie`, b: "S&P 500 (SPY)" }}
                dateOnly
                emptyText="Pas assez de points pour tracer la courbe."
                footnote={
                  result.strategy === "dca"
                    ? "Investissement mensuel : la courbe inclut les versements (elle ne mesure pas seulement le rendement)."
                    : "Base 100 au premier jour. Valeurs aux clôtures réelles ; dividendes non inclus."
                }
              />
            </Card>
            <Card title={`Opérations simulées (${result.trades.length})`}>
              {result.trades.length === 0 ? (
                <p className="py-4 text-center text-sm text-muted">Aucune opération : le signal n&apos;a jamais été déclenché.</p>
              ) : (
                <div className="max-h-64 overflow-auto">
                  <table className="w-full text-left text-xs tabular-nums">
                    <thead className="text-muted">
                      <tr>
                        <th className="py-1 font-medium">Date</th>
                        <th className="py-1 font-medium">Opération</th>
                        <th className="py-1 text-right font-medium">Quantité</th>
                        <th className="py-1 text-right font-medium">Prix (ouverture)</th>
                        <th className="py-1 text-right font-medium">Frais</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {result.trades.map((t, i) => (
                        <tr key={i}>
                          <td className="py-1">{formatDate(t.date)}</td>
                          <td className="py-1">{t.side === "buy" ? "Achat" : "Vente"} · {t.reason}</td>
                          <td className="py-1 text-right">{formatNumber(t.quantity, 6)}</td>
                          <td className="py-1 text-right">
                            {formatPrice(t.price, "USD")} <span className="text-muted">({formatPrice(t.observed_open, "USD")})</span>
                          </td>
                          <td className="py-1 text-right">{formatPrice(t.fees, "USD")}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
            <Card title="Limites de ce test">
              <ul className="list-disc space-y-1 pl-5 text-xs text-muted">
                {result.limitations.map((l) => (
                  <li key={l}>{l}</li>
                ))}
              </ul>
              <p className="mt-2 text-[11px] text-muted">
                Source : Twelve Data{result.source.from_cache ? " (cache)" : ""}.
              </p>
            </Card>
          </>
        )}
      </div>
    </div>
  );
}
