"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { formatDateTime, formatNumber } from "@/lib/api";
import type { Snapshot } from "@/lib/portfolio";

type Point = { t: number; iso: string; portfolio: number; benchmark: number | null };

const H = 220;

/** Date courte pour l'axe (heure du Maroc) : évite les chevauchements sur mobile. */
function axisDate(iso: string): string {
  return new Date(iso).toLocaleString("fr-FR", { timeZone: "Africa/Casablanca", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
}
const M = { top: 12, right: 64, bottom: 24, left: 40 };
const SERIES = [
  { key: "portfolio" as const, label: "Portefeuille", color: "var(--series-1)" },
  { key: "benchmark" as const, label: "S&P 500 (SPY)", color: "var(--series-2)" },
];

/**
 * Portefeuille et S&P 500 (ETF SPY) ramenés à une BASE 100 au même point de départ : un seul axe,
 * comparaison directe des performances. Uniquement des instantanés réellement enregistrés (aucun point interpolé).
 */
export function PerformanceChart({ snapshots }: { snapshots: Snapshot[] }) {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(600);
  const [hover, setHover] = useState<number | null>(null);
  const [table, setTable] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => setWidth(Math.max(280, entry.contentRect.width)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const points = useMemo<Point[]>(() => {
    const start = snapshots.findIndex((s) => s.benchmark_price !== null);
    if (start < 0) return [];
    const base = snapshots[start];
    return snapshots.slice(start).map((s) => ({
      t: new Date(s.taken_at).getTime(),
      iso: s.taken_at,
      portfolio: (s.total_value / base.total_value) * 100,
      benchmark: s.benchmark_price !== null ? (s.benchmark_price / (base.benchmark_price as number)) * 100 : null,
    }));
  }, [snapshots]);

  if (points.length < 2) {
    return (
      // Même élément racine que le graphique : l'observateur de taille reste attaché quand les points arrivent.
      <div ref={ref}>
        <p className="py-6 text-center text-sm text-muted">
          La courbe apparaîtra après plusieurs valorisations (un point enregistré toutes les 30 min au plus, quand la page est ouverte).
        </p>
      </div>
    );
  }

  const values = points.flatMap((p) => [p.portfolio, p.benchmark ?? p.portfolio]).concat(100);
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  const pad = Math.max((hi - lo) * 0.1, 0.2);
  const [y0, y1] = [lo - pad, hi + pad];
  const [t0, t1] = [points[0].t, points[points.length - 1].t];
  const innerW = width - M.left - M.right;
  const x = (t: number) => M.left + ((t - t0) / (t1 - t0 || 1)) * innerW;
  const y = (v: number) => M.top + (1 - (v - y0) / (y1 - y0)) * (H - M.top - M.bottom);

  const path = (key: "portfolio" | "benchmark") => {
    let d = "";
    let pen = false;
    for (const p of points) {
      const v = p[key];
      if (v === null) {
        pen = false; // pas de valeur : la ligne s'interrompt, rien n'est inventé
        continue;
      }
      d += `${pen ? "L" : "M"}${x(p.t).toFixed(1)},${y(v).toFixed(1)}`;
      pen = true;
    }
    return d;
  };

  const last = points[points.length - 1];
  const active = hover !== null ? points[hover] : null;

  function onMove(e: React.PointerEvent<SVGSVGElement>) {
    const rect = e.currentTarget.getBoundingClientRect();
    const px = e.clientX - rect.left;
    let best = 0;
    points.forEach((p, i) => {
      if (Math.abs(x(p.t) - px) < Math.abs(x(points[best].t) - px)) best = i;
    });
    setHover(best);
  }

  function onKey(e: React.KeyboardEvent<SVGSVGElement>) {
    if (e.key === "ArrowRight") setHover((h) => Math.min((h ?? -1) + 1, points.length - 1));
    if (e.key === "ArrowLeft") setHover((h) => Math.max((h ?? points.length) - 1, 0));
  }

  const ticks = [y0 + pad, 100, y1 - pad].filter((v, i, a) => a.findIndex((w) => Math.abs(w - v) < (y1 - y0) * 0.08) === i);

  return (
    <div ref={ref}>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-3 text-xs">
        <ul className="flex gap-4" aria-label="Légende">
          {SERIES.map((s) => (
            <li key={s.key} className="flex items-center gap-1.5 text-muted">
              <svg width="16" height="4" aria-hidden>
                <line x1="0" y1="2" x2="16" y2="2" stroke={s.color} strokeWidth="2" strokeLinecap="round" />
              </svg>
              {s.label}
            </li>
          ))}
        </ul>
        <button type="button" onClick={() => setTable((v) => !v)} className="text-accent hover:underline" aria-pressed={table}>
          {table ? "Voir le graphique" : "Voir le tableau"}
        </button>
      </div>

      {table ? (
        <div className="max-h-64 overflow-auto">
          <table className="w-full text-left text-xs tabular-nums">
            <thead className="text-muted">
              <tr>
                <th className="py-1 font-medium">Date (heure du Maroc)</th>
                <th className="py-1 text-right font-medium">Portefeuille</th>
                <th className="py-1 text-right font-medium">S&amp;P 500 (SPY)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {points.map((p) => (
                <tr key={p.iso}>
                  <td className="py-1">{formatDateTime(p.iso)}</td>
                  <td className="py-1 text-right">{formatNumber(p.portfolio)}</td>
                  <td className="py-1 text-right">{formatNumber(p.benchmark)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="relative">
          <svg
            width={width}
            height={H}
            role="img"
            tabIndex={0}
            aria-label={`Base 100 : portefeuille ${formatNumber(last.portfolio)}, S&P 500 ${formatNumber(last.benchmark)} au ${formatDateTime(last.iso)}. Flèches gauche/droite pour parcourir.`}
            onPointerMove={onMove}
            onPointerLeave={() => setHover(null)}
            onKeyDown={onKey}
            onBlur={() => setHover(null)}
            className="block touch-none outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {ticks.map((v) => (
              <g key={v}>
                <line x1={M.left} x2={width - M.right} y1={y(v)} y2={y(v)} stroke="var(--border)" strokeDasharray={v === 100 ? "4 3" : undefined} />
                <text x={M.left - 6} y={y(v)} dy="0.32em" textAnchor="end" fontSize="10" fill="var(--muted)">
                  {formatNumber(v, 1)}
                </text>
              </g>
            ))}
            {SERIES.map((s) => (
              <path key={s.key} d={path(s.key)} fill="none" stroke={s.color} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
            ))}
            {/* Étiquettes directes en fin de ligne (texte en couleur d'encre, la pastille porte la couleur) */}
            {SERIES.map((s, i) => {
              const v = last[s.key];
              if (v === null) return null;
              const other = last[SERIES[1 - i].key];
              const nudge = other !== null && Math.abs(y(v) - y(other)) < 12 ? (v >= other ? -6 : 6) : 0;
              return (
                <g key={s.key}>
                  <circle cx={x(last.t)} cy={y(v)} r="3" fill={s.color} stroke="var(--card)" strokeWidth="2" />
                  <text x={x(last.t) + 8} y={y(v) + nudge} dy="0.32em" fontSize="11" fill="var(--foreground)">
                    {formatNumber(v, 1)}
                  </text>
                </g>
              );
            })}
            {active && (
              <g pointerEvents="none">
                <line x1={x(active.t)} x2={x(active.t)} y1={M.top} y2={H - M.bottom} stroke="var(--muted)" strokeWidth="1" />
                {SERIES.map((s) =>
                  active[s.key] !== null ? (
                    <circle key={s.key} cx={x(active.t)} cy={y(active[s.key] as number)} r="4" fill={s.color} stroke="var(--card)" strokeWidth="2" />
                  ) : null,
                )}
              </g>
            )}
            <text x={M.left} y={H - 6} fontSize="10" fill="var(--muted)">
              {axisDate(points[0].iso)}
            </text>
            <text x={width - M.right} y={H - 6} fontSize="10" fill="var(--muted)" textAnchor="end">
              {axisDate(last.iso)}
            </text>
          </svg>
          {active && (
            <div
              className="pointer-events-none absolute top-2 rounded-lg border border-border bg-card px-3 py-2 text-xs shadow-sm"
              style={{ left: Math.min(Math.max(x(active.t) + 10, 0), width - 170) }}
            >
              <p className="mb-1 text-muted">{formatDateTime(active.iso)}</p>
              {SERIES.map((s) => (
                <p key={s.key} className="flex items-center gap-2">
                  <svg width="12" height="4" aria-hidden>
                    <line x1="0" y1="2" x2="12" y2="2" stroke={s.color} strokeWidth="2" strokeLinecap="round" />
                  </svg>
                  <strong className="tabular-nums">{formatNumber(active[s.key])}</strong>
                  <span className="text-muted">{s.label}</span>
                </p>
              ))}
            </div>
          )}
        </div>
      )}
      <p className="mt-2 text-[11px] text-muted">Base 100 au premier instantané. SPY : ETF qui réplique le S&amp;P 500, dividendes non inclus.</p>
    </div>
  );
}
