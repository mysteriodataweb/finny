# Sources de données — ce que nos plans gratuits permettent réellement

Vérifié le 2026-11-22 avec les vraies clés (`backend/scripts/check_providers.py` : 9/9 OK).
Code : `backend/app/services/market_data/`.

## Twelve Data — `twelvedata.py`
| Élément | Constat |
|---|---|
| Plan | « basic » (gratuit) — **8 crédits/minute, 800/jour** (endpoint `/api_usage`) |
| Fonctionne | `/quote` (actions, ETF), `/time_series` (historique OHLCV), `/api_usage` |
| **Refusé** | Indice `SPX` → « available starting with the Pro or Venture plan » ; `IXIC` invalide |
| Choix Finny | Grands indices représentés par des **ETF qui les répliquent** : SPY (S&P 500), QQQ (Nasdaq-100), DIA (Dow Jones), **toujours affichés comme ETF**, jamais comme l'indice lui-même |
| Limiteur | 7 **crédits**/min (marge de 1) ; une cotation groupée coûte 1 crédit par symbole ; cache 60 s (cotations), 1 h (historique journalier) |
| Priorité (Phase 5c, corrigée le 2026-11-24) | La détection des mouvements garde 3 crédits de réserve pour l'affichage des indices ; sinon elle est « reportée ». Les alertes, la watchlist, les secteurs et la recherche passent par Finnhub |

## Finnhub — `finnhub.py`
| Élément | Constat |
|---|---|
| Plan | gratuit — **60 requêtes/minute** (en-tête `x-ratelimit-limit`) |
| Fonctionne | `/quote`, `/news`, `/company-news`, `/stock/profile2`, `/calendar/earnings` |
| **Refusé** | `/stock/candle` (historique) → HTTP 403 ; l'historique vient donc de Twelve Data |
| Calendrier des résultats | Champs lus (doc officielle) : `symbol`, `date`, `hour` (bmo/amc/dmh), `year`, `quarter`, `epsEstimate`, `epsActual`, `revenueEstimate`, `revenueActual` — présence contrôlée par `check_providers.py` |
| Piège géré | Symbole inconnu → Finnhub renvoie des **zéros** ; le client lève une erreur au lieu d'afficher un prix de 0 |
| Limiteur | 55 appels/min ; cache 60 s (cotations), 5–10 min (actualités), 24 h (profils) |

## FRED — `fred.py`
Gratuit, limite documentée 120 requêtes/min (limiteur à 100). Valeur manquante `"."` → `None`.

| Série | Thème | Signification |
|---|---|---|
| CPIAUCSL | Inflation | Indice des prix à la consommation (mensuel) |
| FEDFUNDS | Taux d'intérêt | Taux effectif des fonds fédéraux (mensuel) |
| UNRATE | Chômage | Taux de chômage US (mensuel) |
| GDP | PIB | PIB nominal US (trimestriel) |
| DGS10 / DGS2 | Obligations | Rendement des bons du Trésor à 10 / 2 ans (quotidien) |

La fréquence, les unités et la date de dernière mise à jour sont lues via `/fred/series`
(`FredClient.series_info`) plutôt que supposées.

## Provenance
Chaque réponse est un `ProviderResult` : `source`, `endpoint`, `fetched_at` (UTC), `from_cache`, `data`.
