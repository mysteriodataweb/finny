"use client";

import { useState } from "react";
import type { History } from "@/lib/api";
import { formatDate, formatPercent, formatPrice } from "@/lib/api";
import { usePolling } from "@/lib/usePolling";
import { FreshnessBadge, SourceLine } from "./FreshnessBadge";
import { StatusMessage } from "./StatusMessage";

const RANGES = [
  { label: "1M", size: 22 },
  { label: "3M", size: 66 },
  { label: "6M", size: 130 },
  { label: "1Y", size: 252 },
] as const;

const W = 600;
const H = 200;
const PAD = 8;

/** Courbe des clôtures journalières réelles (aucun point interpolé ou inventé). */
export function PriceChart({ symbols }: { symbols: { symbol: string; label: string }[] }) {
  const [symbol, setSymbol] = useState(symbols[0].symbol);
  const [range, setRange] = useState<(typeof RANGES)[number]>(RANGES[0]);
  const { data, error, loading } = usePolling<History>(`/api/market/history/${symbol}?interval=1day&outputsize=${range.size}`);
  const bars = data?.symbol === symbol ? data.bars : [];

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div role="tablist" className="flex gap-4 text-sm">
          {symbols.map((s) => (
            <button
              key={s.symbol}
              role="tab"
              aria-selected={s.symbol === symbol}
              onClick={() => setSymbol(s.symbol)}
              className={s.symbol === symbol ? "font-semibold text-foreground" : "text-muted hover:text-foreground"}
            >
              {s.label}
            </button>
          ))}
        </div>
        <div className="flex gap-1" role="group" aria-label="Period">
          {RANGES.map((r) => (
            <button
              key={r.label}
              onClick={() => setRange(r)}
              aria-pressed={r.label === range.label}
              className={`rounded-full px-2.5 py-1 text-xs ${r.label === range.label ? "bg-burgundy text-white" : "text-muted hover:bg-surface"}`}
            >
              {r.label}
            </button>
          ))}
        </div>
      </div>

      {bars.length > 1 ? <Chart bars={bars} currency={data?.currency ?? null} /> : <StatusMessage loading={loading} error={error} hasData={false} />}
      {data && bars.length > 1 && (
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
          <SourceLine provenance={data.provenance} />
          <FreshnessBadge freshness={data.provenance.freshness} />
        </div>
      )}
    </div>
  );
}

function Chart({ bars, currency }: { bars: History["bars"]; currency: string | null }) {
  const closes = bars.map((b) => b.close);
  const min = Math.min(...closes);
  const max = Math.max(...closes);
  const span = max - min || 1;
  const x = (i: number) => PAD + (i / (bars.length - 1)) * (W - 2 * PAD);
  const y = (v: number) => PAD + (1 - (v - min) / span) * (H - 2 * PAD);
  const points = bars.map((b, i) => `${x(i).toFixed(1)},${y(b.close).toFixed(1)}`).join(" ");
  const first = bars[0];
  const last = bars[bars.length - 1];
  const change = ((last.close - first.close) / first.close) * 100;
  const up = change >= 0;

  return (
    <figure>
      <div className="mb-2 flex items-baseline justify-between gap-2">
        <p className="text-2xl font-bold tabular-nums">{formatPrice(last.close, currency)}</p>
        <p className={`text-sm font-medium tabular-nums ${up ? "text-positive" : "text-negative"}`}>{formatPercent(change)} over the period</p>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="h-44 w-full" role="img" aria-label={`Closes from ${formatDate(first.time)} to ${formatDate(last.time)}`}>
        <polyline points={points} fill="none" stroke={up ? "var(--positive)" : "var(--negative)"} strokeWidth="2" strokeLinejoin="round" />
      </svg>
      <figcaption className="mt-1 flex justify-between text-[11px] text-muted">
        <span>{formatDate(first.time)}</span>
        <span>
          min {formatPrice(min, currency)} · max {formatPrice(max, currency)}
        </span>
        <span>{formatDate(last.time)}</span>
      </figcaption>
    </figure>
  );
}
