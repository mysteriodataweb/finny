# État du projet Finny — passation (mis à jour le 2026-11-24)

À lire en premier pour reprendre le développement (par exemple dans Claude Code en ligne).
Détails des choix : `docs/JOURNAL.md`. Problèmes rencontrés : `docs/ERREURS_ET_AMELIORATIONS.md`.
Règles de travail : `CLAUDE.md`. Spécifications : `prompt_claude/docs/` (13 documents).

## En ligne
| Élément | Adresse |
|---|---|
| Frontend (Vercel) | https://finny-alpha.vercel.app |
| Backend (Render, gratuit, s'endort après 15 min) | https://finny-api-b51f.onrender.com — doc interactive `/docs` |
| Dépôt GitHub (privé) | https://github.com/mysteriodataweb/finny |

Render redéploie automatiquement à chaque push sur `main`. Le frontend est déployé avec
`vercel deploy --prod` depuis `frontend/` (pas encore relié à GitHub).

## Phases (plan : `docs/01_audit_et_plan.md` §7)
| Phase | État |
|---|---|
| 1 Audit et plan | ✅ |
| 2 Backend, fournisseurs (Twelve Data, Finnhub, FRED), base Neon + Alembic | ✅ |
| 3 Market Data Engine + dashboard connecté aux vraies données | ✅ |
| 4 Serveur MCP Scrapling (`scrapling-mcp/`) | ✅ (local uniquement ; 503 « non configuré » sur Render) |
| 5a Agent IA Groq + outils + conversation | ✅ |
| 5b Messages vocaux (Groq Whisper) | ✅ |
| 5c Détection des mouvements de marché, alertes, calendrier des résultats | ✅ (tests simulés + PostgreSQL local ; **à vérifier avec les vraies clés**, voir JOURNAL) |
| **6 Simulateur, portefeuille virtuel, backtesting** | ⏭️ **prochaine étape** |
| 7 Dashboard complet (watchlist, recherche, secteurs) | partiellement fait |
| 8 Telegram + synthèse vocale Gemini | à faire |
| 9 Rapport de 20 h (Maroc), authentification, déploiement final | à faire |

## Étape suivante : Phase 6 (doc 12 §5 et §6)
- Simulateur : ordres virtuels market / limit, stop loss, take profit ; frais, spread, slippage documentés.
  Un ordre limit reste **en attente** tant qu'un cours observé ne remplit pas la condition (tables
  `portfolio_transactions`, `portfolio_positions`, `portfolio_snapshots` déjà prévues).
- Trancher avant de coder : conflits C3 (un ou plusieurs portefeuilles) et C4 (types d'ordres) de
  `docs/01_audit_et_plan.md` §3.
- Attention au quota Twelve Data : réutiliser `background_quotes_wait()` / la réserve de crédits (Phase 5c).

## Phase 5c en bref (détails : JOURNAL)
- `GET /api/intelligence/movements` : forte hausse/baisse (±3 %), mouvement inhabituel (score z ≥ 2,5),
  volatilité 5 j vs référence (×1,8 / ×0,5) — calculs Python sur `MONITOR_SYMBOLS`.
- `GET /api/intelligence/earnings` : calendrier Finnhub (sociétés suivies `EARNINGS_SYMBOLS` ou toutes).
- `/api/alerts` : alertes en base (table `market_alerts`), vérifiées sur cours observés ; 3 symboles max.
- Limiteur Twelve Data en **crédits** + réserve de 4 crédits pour l'affichage (tâches de fond « reportées »).

## Actions manuelles en attente
0. **Appliquer la migration Phase 5c sur Neon** : `cd backend` puis `.venv\Scripts\alembic upgrade head`
   (crée `market_alerts`). Puis `.venv\Scripts\python scripts\check_providers.py` pour vérifier les champs
   du calendrier des résultats avec la vraie clé Finnhub.
1. **Render → finny-api → Environment** : ajouter `GROQ_API_KEY` (sinon `/api/chat` et `/api/speech/transcribe`
   répondent 503 en production), et éventuellement `DATABASE_URL` (enregistrement en base en production).
2. **Régénérer la clé Finnhub** (elle est apparue dans un journal local en Phase 3), puis la mettre à jour
   dans `.env` et sur Render.

## Variables d'environnement
Liste complète et commentée : `.env.example` (racine). Le fichier `.env` n'est **jamais** versionné : dans un
nouvel environnement, il faut le recréer avec les clés (Twelve Data, Finnhub, FRED, Groq, Gemini, Neon, Telegram).

## Lancer et tester
```bash
# Backend (Python 3.13)
cd backend
uv venv --python 3.13 .venv && uv pip install --python .venv -r requirements-dev.txt
.venv/bin/python -m pytest -q                     # 145 tests (ceux qui touchent Neon sont ignorés sans DATABASE_URL)
.venv/bin/uvicorn app.main:app --reload           # http://localhost:8000/docs
.venv/bin/python scripts/check_providers.py       # vraies API (Twelve Data, Finnhub, FRED)
.venv/bin/python scripts/check_agent.py           # vrai modèle Groq

# Serveur MCP Scrapling (environnement séparé)
cd scrapling-mcp
uv venv --python 3.13 .venv && uv pip install --python .venv -r requirements-dev.txt
.venv/bin/python -m pytest -q                     # 22 tests

# Frontend (Next.js 16 : lire frontend/AGENTS.md — API différentes des versions connues)
cd frontend && npm install && npm run lint && npm run build
```
Sous Windows : remplacer `.venv/bin/` par `.venv\Scripts\`.

## Particularités de la machine Windows d'origine (sans effet ailleurs)
- **Avast** intercepte le HTTPS : `truststore` (Python) et `scrapling-mcp/finny_scrapling/certs.py` (curl_cffi).
- **Smart App Control** bloque des DLL : SQLAlchemy en mode Python pur (`backend/app/__init__.py`), pilote `pg8000`.
- **PostgreSQL 18** a défini `CURL_CA_BUNDLE` pour toute la machine.
- **Disque C: plein** : caches sur `D:\dev-cache` ; le build Next.js local peut échouer faute de mémoire.

## Décisions importantes déjà prises (ne pas les refaire)
- Indices via les **ETF SPY, QQQ, DIA**, toujours étiquetés comme ETF (indices hors plan Twelve Data gratuit) — validé.
- Navigation du doc 13 ; thème clair + sombre ; maquette `prompt_claude/photo.jpg` — validé.
- Serveur MCP Scrapling **maison** (3 outils en lecture seule, liste blanche de domaines) plutôt que le serveur
  officiel (qui accepte toute URL et exécute du JavaScript) — voir JOURNAL Phase 4.
- Agent : `openai/gpt-oss-120b`, raisonnement `medium` (plus fiable que `low` au vu des essais réels) ;
  ≈ 7 400 tokens par analyse → environ une analyse par minute sur le plan gratuit (8 000 tokens/min).
- Cours toujours marqués « différé » (jamais « temps réel ») ; barre du jour marquée provisoire pendant la séance.
- Calculs financiers uniquement en Python (`analysis/indicators.py`), jamais par le LLM.
