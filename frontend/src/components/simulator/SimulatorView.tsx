"use client";

import { useEffect, useState } from "react";
import { Card } from "@/components/ui/Card";
import { StatusMessage } from "@/components/market/StatusMessage";
import { apiGet, formatPrice } from "@/lib/api";
import type { Order } from "@/lib/portfolio";
import { usePortfolios } from "@/lib/portfolio";
import { OrderForm } from "./OrderForm";
import { OrdersList } from "./OrdersList";
import { PortfolioPicker } from "./PortfolioPicker";
import { useValuation } from "./useValuation";

/** Page Investment Simulator : saisie d'ordres, ordres en attente, historique. */
export function SimulatorView() {
  const { portfolios, selected, setSelected, reload: reloadList, error: listError } = usePortfolios();
  const { data: valuation, error, loading, reload } = useValuation(selected);
  const [history, setHistory] = useState<Order[] | null>(null);

  // L'historique suit chaque valorisation (elle peut avoir exécuté des ordres en attente).
  useEffect(() => {
    if (selected === null || !valuation || valuation.portfolio.id !== selected) return;
    let cancelled = false;
    apiGet<Order[]>(`/api/portfolios/${selected}/orders?limit=50`)
      .then((list) => !cancelled && setHistory(list.filter((o) => o.status !== "pending")))
      .catch(() => !cancelled && setHistory(null));
    return () => {
      cancelled = true;
    };
  }, [selected, valuation]);

  const refresh = () => {
    reload();
    reloadList();
  };

  if (!portfolios) return <StatusMessage loading={!listError} error={listError} hasData={false} />;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex justify-end">
        <PortfolioPicker portfolios={portfolios} selected={selected} onSelect={setSelected} onCreated={(id) => reloadList(id)} />
      </div>
      {valuation?.executed_now && valuation.executed_now.length > 0 && (
        <p role="status" className="rounded-xl bg-accent-soft px-4 py-3 text-sm">
          {valuation.executed_now.length} pending order(s) executed at the last price update.
        </p>
      )}
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
        <Card title="Place a virtual order">
          {selected !== null && <OrderForm portfolioId={selected} valuation={valuation} onPlaced={refresh} />}
        </Card>
        <div className="flex min-w-0 flex-col gap-6">
          <Card title="Pending orders">
            {valuation && selected !== null ? (
              <OrdersList portfolioId={selected} orders={valuation.pending_orders} cancellable onChange={refresh} empty="No pending orders." />
            ) : (
              <StatusMessage loading={loading} error={error} hasData={false} />
            )}
            {valuation && (
              <p className="mt-3 text-[11px] text-muted">
                Checked at each price update (every 2 min on this page). Cash: {formatPrice(valuation.cash, "USD")}.
              </p>
            )}
          </Card>
          <Card title="Trade history">
            {history && selected !== null ? (
              <OrdersList portfolioId={selected} orders={history} empty="No trades yet." />
            ) : (
              <StatusMessage loading={loading} error={error} hasData={false} />
            )}
          </Card>
        </div>
      </div>
      {valuation && <p className="text-[11px] text-muted">{valuation.disclaimer}</p>}
    </div>
  );
}
