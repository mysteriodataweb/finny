# État du projet Finny — passation (2026-11-23)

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
| **5c Détection des mouvements de marché, alertes, calendrier des résultats** | ⏭️ **prochaine étape** |
| 6 Simulateur, portefeuille virtuel, backtesting | à faire |
| 7 Dashboard complet (watchlist, recherche, secteurs) | partiellement fait |
| 8 Telegram + synthèse vocale Gemini | à faire |
| 9 Rapport de 20 h (Maroc), authentification, déploiement final | à faire |

## Étape suivante : 5c (doc 12 §4)
- Détection **déterministe en Python** (pas par le LLM) : fortes hausses et baisses, volatilité inhabituelle
  (comparer la volatilité récente à celle de la période), à partir de `MarketDataEngine.history()` et des
  fonctions de `backend/app/services/analysis/indicators.py`.
- Attention au quota Twelve Data gratuit (8 crédits/min, 800/jour) : surveiller une courte liste de symboles et
  mettre en cache.
- Calendrier des résultats : `FinnhubClient.earnings_calendar()` existe déjà (vérifié en réel).
- Alertes configurables (table à prévoir : la base actuelle n'a pas de table d'alertes).
- Remplir les cartes vides de `frontend/src/app/intelligence/page.tsx` et de l'Overview.

## Actions manuelles en attente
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
.venv/bin/python -m pytest -q                     # 107 tests (ceux qui touchent Neon sont ignorés sans DATABASE_URL)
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
