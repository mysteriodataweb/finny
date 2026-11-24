"""Vérifie les 3 fournisseurs avec les VRAIES clés du fichier .env.

Usage (PowerShell) :
    cd D:\\projects\\finny\\backend
    .venv\\Scripts\\python scripts\\check_providers.py

Coût : ~3 crédits Twelve Data (sur 8/min et 800/jour), 3 requêtes Finnhub, 3 requêtes FRED.
N'affiche jamais les clés.
"""
from __future__ import annotations

import asyncio
import sys
from datetime import date, timedelta
from pathlib import Path

import truststore

truststore.inject_into_ssl()  # certificats Windows (nécessaire si un antivirus inspecte le HTTPS)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.services.market_data import (  # noqa: E402
    FRED_SERIES,
    FinnhubClient,
    FredClient,
    ProviderError,
    TwelveDataClient,
)

OK, KO = "[OK]", "[ÉCHEC]"


async def check(label: str, coro) -> bool:
    try:
        line = await coro
        print(f"{OK:8} {label} — {line}")
        return True
    except ProviderError as e:
        print(f"{KO:8} {label} — {e}")
        return False


async def main() -> int:
    s = get_settings()
    missing = [n for n, v in [("TWELVEDATA_API_KEY", s.twelvedata_api_key), ("FINNHUB_API_KEY", s.finnhub_api_key),
                              ("FRED_API_KEY", s.fred_api_key)] if v is None]
    if missing:
        print(f"{KO} clés manquantes : {', '.join(missing)}")
        return 1

    results: list[bool] = []
    today = date.today()

    async with TwelveDataClient(s.twelvedata_api_key.get_secret_value()) as td:
        async def td_quote():
            d = (await td.quote("AAPL")).data
            return f"AAPL clôture {d['close']} {d['currency']} le {d['datetime']} (marché ouvert : {d['is_market_open']})"

        async def td_series():
            d = (await td.time_series("SPY", "1day", 5)).data
            v = d["values"]
            return f"SPY {len(v)} séances, du {v[-1]['datetime']} au {v[0]['datetime']}"

        async def td_usage():
            d = (await td.api_usage()).data
            return f"quota {d['current_usage']}/{d['plan_limit']} par minute, {d['daily_usage']}/{d['plan_daily_limit']} par jour"

        print("\n== Twelve Data")
        results += [await check("cotation", td_quote()), await check("historique", td_series()),
                    await check("quota", td_usage())]

    async with FinnhubClient(s.finnhub_api_key.get_secret_value()) as fh:
        async def fh_quote():
            d = (await fh.quote("NVDA")).data
            return f"NVDA cours {d['c']} (variation {d['dp']} %)"

        async def fh_news():
            d = (await fh.market_news()).data
            return f"{len(d)} actualités, la plus récente de {d[0]['source']}" if d else "aucune actualité"

        async def fh_earnings():
            d = (await fh.earnings_calendar(today, today + timedelta(days=7))).data
            rows = d.get("earningsCalendar", [])
            # Phase 5c : le moteur lit ces champs (noms tirés de la documentation officielle) ; on vérifie
            # qu'ils sont bien présents dans la vraie réponse.
            expected = {"symbol", "date", "hour", "year", "quarter", "epsEstimate", "epsActual",
                        "revenueEstimate", "revenueActual"}
            missing = sorted(expected - set(rows[0])) if rows else []
            if missing:
                raise ProviderError("finnhub", f"champs absents de la réponse réelle : {', '.join(missing)}")
            return f"{len(rows)} publications de résultats dans les 7 jours (champs attendus présents)"

        async def fh_search():
            # Phase 7 : champs lus par le moteur (result[].symbol / description / type).
            d = (await fh.search("apple")).data
            rows = d.get("result", []) if isinstance(d, dict) else []
            missing = sorted({"symbol", "description", "type"} - set(rows[0])) if rows else ["result"]
            if missing:
                raise ProviderError("finnhub", f"champs absents de /search : {', '.join(missing)}")
            return f"{len(rows)} résultats pour « apple », ex. {rows[0]['symbol']} ({rows[0]['description']})"

        async def fh_etf_quote():
            # Phase 7 : les secteurs utilisent des ETF ; vérifie que Finnhub les cote sur le plan gratuit.
            d = (await fh.quote("XLK")).data
            return f"XLK (ETF Technologie) cours {d['c']} (variation {d['dp']} %)"

        print("\n== Finnhub")
        results += [await check("cotation", fh_quote()), await check("actualités", fh_news()),
                    await check("calendrier résultats", fh_earnings()), await check("recherche", fh_search()),
                    await check("cotation d'un ETF sectoriel", fh_etf_quote())]

    async with FredClient(s.fred_api_key.get_secret_value()) as fred:
        print("\n== FRED")
        for sid in ("CPIAUCSL", "UNRATE", "DGS10"):
            async def fred_obs(sid=sid):
                obs = (await fred.observations(sid, limit=1)).data["observations"][0]
                return f"{FRED_SERIES[sid]['label']} : {obs['value']} au {obs['date']}"

            results.append(await check(sid, fred_obs()))

    print(f"\n{sum(results)}/{len(results)} vérifications réussies")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
