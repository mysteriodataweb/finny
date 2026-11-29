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
  buy_and_hold: { label: "Buy and hold", help: "All capital is invested at the first day's open, then held." },
  sma_crossover: {
    label: "Moving average crossover",
    help: "Buys when the short average rises above the long one, sells in the opposite case. Signal at the close, execution at the next open.",
  },
  dca: { label: "Monthly investing", help: "Capital is invested in equal parts on the first trading day of each month." },
} as const;

type Strategy = keyof typeof STRATEGIES;

const ROWS: { key: keyof Metrics; label: string; kind: "pct" | "money" | "num" | "int" }[] = [
  { key: "total_return_pct", label: "Total return", kind: "pct" },
  { key: "cagr_pct", label: "Annualized return (CAGR)", kind: "pct" },
  { key: "max_drawdown_pct", label: "Worst drop from a peak (drawdown)", kind: "pct" },
  { key: "volatility_annual_pct", label: "Annualized volatility", kind: "pct" },
  { key: "sharpe_ratio_rf0", label: "Sharpe ratio (0% risk-free rate)", kind: "num" },
  { key: "final_value", label: "Final value", kind: "money" },
  { key: "total_fees", label: "Fees paid", kind: "money" },
  { key: "trades", label: "Trades", kind: "int" },
  { key: "exposure_pct", label: "Time invested", kind: "pct" },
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
      setError(e instanceof ApiError ? (e.status === 429 ? `Quota reached: try again in ${e.retryAfter ?? 60} s.` : e.message) : String(e));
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
      <Card title="Set up a test">
        <form onSubmit={run} className="flex flex-col gap-3">
          <div className="grid grid-cols-2 gap-2">
            <label className="flex flex-col gap-1 text-xs text-muted">
              Actif
              <input className={input} value={symbol} maxLength={15} onChange={(e) => setSymbol(e.target.value.toUpperCase())} />
            </label>
            <label className="flex flex-col gap-1 text-xs text-muted">
              Period
              <select className={input} value={period} onChange={(e) => setPeriod(e.target.value)}>
                <option value="1y">1 year</option>
                <option value="3y">3 years</option>
                <option value="5y">5 years</option>
                <option value="10y">10 years</option>
              </select>
            </label>
            <label className="col-span-2 flex flex-col gap-1 text-xs text-muted">
              Strategy
              <select className={input} value={strategy} onChange={(e) => setStrategy(e.target.value as Strategy)}>
                {Object.entries(STRATEGIES).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-xs text-muted">
              Capital (virtual USD)
              <input className={input} inputMode="decimal" value={capital} onChange={(e) => setCapital(e.target.value)} />
            </label>
            {strategy === "sma_crossover" && (
              <>
                <label className="flex flex-col gap-1 text-xs text-muted">
                  Short average (days)
                  <input className={input} inputMode="numeric" value={shortW} onChange={(e) => setShortW(e.target.value)} />
                </label>
                <label className="flex flex-col gap-1 text-xs text-muted">
                  Long average (days)
                  <input className={input} inputMode="numeric" value={longW} onChange={(e) => setLongW(e.target.value)} />
                </label>
              </>
            )}
            {strategy === "dca" && (
              <label className="flex flex-col gap-1 text-xs text-muted">
                Number of monthly deposits
                <input className={input} inputMode="numeric" value={months} onChange={(e) => setMonths(e.target.value)} />
              </label>
            )}
          </div>
          <p className="text-xs text-muted">{STRATEGIES[strategy].help}</p>
          <button type="submit" disabled={busy} className="rounded-xl bg-burgundy px-4 py-2 text-sm font-medium text-white hover:bg-deep-red disabled:opacity-60">
            {busy ? "Computing on real history…" : "Run backtest"}
          </button>
          {error && <p className="text-xs text-negative">{error}</p>}
          <p className="text-[11px] text-muted">Cost: 1 to 2 Twelve Data credits (asset + SPY), results cached for 1 h.</p>
        </form>
      </Card>

      <div className="flex min-w-0 flex-col gap-6">
        {!result ? (
          <Card title="Results">
            <p className="py-8 text-center text-sm text-muted">Set up a test and run it: results are computed in Python on real historical prices.</p>
          </Card>
        ) : (
          <>
            <Card title={`${STRATEGIES[result.strategy as Strategy]?.label ?? result.strategy} — ${result.symbol}`}>
              <p className="mb-3 text-xs text-muted">
                {formatDate(result.metrics.start)} to {formatDate(result.metrics.end)} · {result.metrics.days} sessions · capital {formatPrice(result.capital, "USD")}
              </p>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[420px] text-left text-sm tabular-nums">
                  <thead className="text-xs text-muted">
                    <tr>
                      <th className="pb-2 font-medium">Metric</th>
                      <th className="pb-2 text-right font-medium">{result.symbol}</th>
                      <th className="pb-2 text-right font-medium">S&amp;P 500 (SPY, buy and hold)</th>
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
            <Card title="Compared performance (base 100)">
              <ComparisonChart
                points={points}
                labels={{ a: `${result.symbol} — strategy`, b: "S&P 500 (SPY)" }}
                dateOnly
                emptyText="Not enough points to draw the curve."
                footnote={
                  result.strategy === "dca"
                    ? "Monthly investing: the curve includes deposits (it does not measure returns only)."
                    : "Base 100 on the first day. Values at actual closes; dividends not included."
                }
              />
            </Card>
            <Card title={`Simulated trades (${result.trades.length})`}>
              {result.trades.length === 0 ? (
                <p className="py-4 text-center text-sm text-muted">No trades: the signal was never triggered.</p>
              ) : (
                <div className="max-h-64 overflow-auto">
                  <table className="w-full text-left text-xs tabular-nums">
                    <thead className="text-muted">
                      <tr>
                        <th className="py-1 font-medium">Date</th>
                        <th className="py-1 font-medium">Trade</th>
                        <th className="py-1 text-right font-medium">Quantity</th>
                        <th className="py-1 text-right font-medium">Price (open)</th>
                        <th className="py-1 text-right font-medium">Fees</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {result.trades.map((t, i) => (
                        <tr key={i}>
                          <td className="py-1">{formatDate(t.date)}</td>
                          <td className="py-1">{t.side === "buy" ? "Buy" : "Sell"} · {t.reason}</td>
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
            <Card title="Limits of this test">
              <ul className="list-disc space-y-1 pl-5 text-xs text-muted">
                {result.limitations.map((l) => (
                  <li key={l}>{l}</li>
                ))}
              </ul>
              <p className="mt-2 text-[11px] text-muted">
                Source: Twelve Data{result.source.from_cache ? " (cache)" : ""}.
              </p>
            </Card>
          </>
        )}
      </div>
    </div>
  );
}
