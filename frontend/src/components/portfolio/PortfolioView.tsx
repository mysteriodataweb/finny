"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Card } from "@/components/ui/Card";
import { FreshnessBadge } from "@/components/market/FreshnessBadge";
import { StatusMessage } from "@/components/market/StatusMessage";
import { PortfolioPicker } from "@/components/simulator/PortfolioPicker";
import { useValuation } from "@/components/simulator/useValuation";
import { apiGet, formatDateTime, formatNumber, formatPercent, formatPrice } from "@/lib/api";
import type { Snapshot } from "@/lib/portfolio";
import { usePortfolios } from "@/lib/portfolio";
import { PerformanceChart } from "./PerformanceChart";

function Tile({ label, value, sub, tone }: { label: string; value: string; sub?: string; tone?: "pos" | "neg" | null }) {
  return (
    <div className="rounded-2xl bg-surface p-4">
      <p className="text-xs text-muted">{label}</p>
      <p className={`mt-1 text-xl font-bold tabular-nums ${tone === "pos" ? "text-positive" : tone === "neg" ? "text-negative" : ""}`}>{value}</p>
      {sub && <p className="mt-0.5 text-[11px] text-muted">{sub}</p>}
    </div>
  );
}

const tone = (v: number | null | undefined) => (v === null || v === undefined || v === 0 ? null : v > 0 ? "pos" : "neg");

/** Page Virtual Portfolio : valeur, positions, gains/pertes, comparaison au S&P 500. */
export function PortfolioView() {
  const { portfolios, selected, setSelected, reload: reloadList, error: listError } = usePortfolios();
  const { data: v, error, loading } = useValuation(selected);
  const [snapshots, setSnapshots] = useState<Snapshot[] | null>(null);

  useEffect(() => {
    if (selected === null || !v || v.portfolio.id !== selected) return;
    let cancelled = false;
    apiGet<Snapshot[]>(`/api/portfolios/${selected}/snapshots`)
      .then((s) => !cancelled && setSnapshots(s))
      .catch(() => !cancelled && setSnapshots(null));
    return () => {
      cancelled = true;
    };
  }, [selected, v]);

  if (!portfolios) return <StatusMessage loading={!listError} error={listError} hasData={false} />;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex justify-end">
        <PortfolioPicker portfolios={portfolios} selected={selected} onSelect={setSelected} onCreated={(id) => reloadList(id)} />
      </div>

      {!v ? (
        <StatusMessage loading={loading || !error} error={error} hasData={false} />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            <Tile label="Valeur totale" value={formatPrice(v.total_value, "USD")} sub={v.total_value === null ? "cours manquant" : `capital ${formatPrice(v.portfolio.initial_capital, "USD")}`} />
            <Tile label="Performance depuis la création" value={formatPercent(v.return_pct)} tone={tone(v.return_pct)} />
            <Tile label="Liquidités" value={formatPrice(v.cash, "USD")} />
            <Tile label="Gains/pertes réalisés" value={formatPrice(v.realized_pnl, "USD")} tone={tone(v.realized_pnl)} sub="ventes, frais déduits" />
            <Tile label="Gains/pertes latents" value={formatPrice(v.unrealized_pnl, "USD")} tone={tone(v.unrealized_pnl)} sub="positions au dernier cours" />
            <Tile label="Frais payés" value={formatPrice(v.total_fees, "USD")} sub={`hors spread et slippage`} />
          </div>
          {error && <StatusMessage loading={false} error={error} hasData />}
          {v.notes.map((n) => (
            <p key={n} className="text-xs text-negative">
              {n}
            </p>
          ))}

          <Card title="Positions" action={<Link href="/simulator" className="text-xs text-accent hover:underline">Passer un ordre</Link>}>
            {v.positions.length === 0 ? (
              <p className="py-5 text-center text-sm text-muted">Aucune position : le portefeuille est entièrement en liquidités.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[560px] text-left text-sm tabular-nums">
                  <thead className="text-xs text-muted">
                    <tr>
                      <th className="pb-2 font-medium">Actif</th>
                      <th className="pb-2 text-right font-medium">Quantité</th>
                      <th className="pb-2 text-right font-medium">Coût moyen*</th>
                      <th className="pb-2 text-right font-medium">Dernier cours</th>
                      <th className="pb-2 text-right font-medium">Valeur</th>
                      <th className="pb-2 text-right font-medium">Latent</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {v.positions.map((p) => (
                      <tr key={p.symbol}>
                        <td className="py-2">
                          <span className="font-semibold">{p.symbol}</span>
                          {p.tracks_index && <span className="ml-1 text-xs text-muted">ETF {p.tracks_index}</span>}
                        </td>
                        <td className="py-2 text-right">{formatNumber(p.quantity, 6)}</td>
                        <td className="py-2 text-right">{formatPrice(p.average_cost, "USD")}</td>
                        <td className="py-2 text-right">
                          <span className="inline-flex items-center gap-1.5">
                            {formatPrice(p.price, "USD")}
                            {p.provenance && <FreshnessBadge freshness={p.provenance.freshness} />}
                          </span>
                        </td>
                        <td className="py-2 text-right">{formatPrice(p.market_value, "USD")}</td>
                        <td className={`py-2 text-right ${p.unrealized_pnl === null ? "" : p.unrealized_pnl >= 0 ? "text-positive" : "text-negative"}`}>
                          {formatPrice(p.unrealized_pnl, "USD")} <span className="text-xs">({formatPercent(p.unrealized_pnl_pct)})</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <p className="mt-2 text-[11px] text-muted">
                  * frais d&apos;achat inclus. Cours Twelve Data différés{v.priced_at && `, récupérés ${formatDateTime(v.priced_at)}`}. Valeur au dernier cours, pas au prix de revente (spread non déduit).
                </p>
              </div>
            )}
          </Card>

          <Card title="Performance comparée au S&P 500">
            {v.benchmark ? (
              <div className="mb-4 grid grid-cols-2 gap-3 sm:max-w-md">
                <Tile label="Portefeuille" value={formatPercent(v.benchmark.portfolio_return_pct)} tone={tone(v.benchmark.portfolio_return_pct)} />
                <Tile label="S&P 500 (ETF SPY)" value={formatPercent(v.benchmark.benchmark_return_pct)} tone={tone(v.benchmark.benchmark_return_pct)} />
                <p className="col-span-2 text-[11px] text-muted">Depuis le {formatDateTime(v.benchmark.since)} (premier instantané avec un cours de SPY).</p>
              </div>
            ) : (
              <p className="mb-4 text-sm text-muted">Comparaison disponible après une première valorisation complète (cours de SPY observé).</p>
            )}
            {snapshots && <PerformanceChart snapshots={snapshots} />}
          </Card>
          <p className="text-[11px] text-muted">{v.disclaimer}</p>
        </>
      )}
    </div>
  );
}
