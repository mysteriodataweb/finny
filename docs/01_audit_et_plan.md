# Phase 1 — Audit, architecture et plan

_Date : 2026-11-21_

## 1. Audit du projet existant

| Élément | Constat |
|---|---|
| Code source | Aucun (projet vierge) |
| `CLAUDE.md` | Règles de collaboration + première tâche |
| `prompt_claude/docs/` | 13 fichiers de spécifications (rôle, fonctionnel, données, MCP, IA, UI, architecture, BDD, sécurité, méthode, nouvelles exigences, design) |
| `.env` | Présent, 6 variables (valeurs non lues) |
| Git | Aucun dépôt → **initialisé** (branche `main`) |

### Environnement de développement

| Outil | Version | Commentaire |
|---|---|---|
| Python (`python`) | 3.11.9 | OK pour FastAPI |
| Python (`py` launcher) | 3.14.3 (défaut), 3.13 | Plusieurs Python installés → on isolera le backend dans un venv |
| uv | 0.12.2 | Gestionnaire Python rapide, gratuit → recommandé pour le venv |
| Node.js / npm | 22.23.1 / 10.9.8 | OK pour Next.js (Phase 7) |
| git / gh | 2.53 / 2.105 | OK |
| psql | absent | Pas bloquant : on accède à Neon via SQLAlchemy (`psycopg`) |

### Problèmes détectés dans `.env`

1. **Espaces autour du `=`** (`GROQ_API_KEY =...`). Certains outils les tolèrent, d'autres non
   (Docker, Render, scripts shell). → À corriger : `GROQ_API_KEY=...`
2. **Faute de frappe** : `FINHUB_API_KEY` au lieu de `FINNHUB_API_KEY`. → À renommer.
3. **Variable manquante** : `DATABASE_URL` (Neon) — nécessaire en Phase 2.
4. Le fichier ne se termine pas par un retour à la ligne (mineur).

Je n'ai pas modifié `.env` : c'est votre fichier de secrets.

## 2. Architecture proposée

```
                 ┌──────────────┐        ┌───────────────┐
   Navigateur ──►│  Next.js     │──HTTP─►│               │──► Twelve Data
                 │  (Vercel)    │        │   FastAPI     │──► Finnhub
                 └──────────────┘        │   (Render)    │──► FRED
   Telegram ────────────webhook─────────►│               │──► Groq / Gemini
                                         │ Market Data   │
                                         │ Engine        │──► Neon PostgreSQL
                                         └──────┬────────┘
                                                │ MCP
                                         ┌──────▼────────┐
                                         │ Scrapling MCP │──► pages Web autorisées
                                         └───────────────┘
```

Principes :
- **Un client par fournisseur** (`twelvedata.py`, `finnhub.py`, `fred.py`) derrière une
  **interface commune** qui renvoie des données normalisées avec leur provenance
  (`provider`, `retrieved_at`, `market_timestamp`, `freshness`).
- **Market Data Engine** central : cache, limites de débit, validation, fraîcheur.
- **Calculs financiers en Python déterministe**, jamais par le LLM.
- **Agent IA unique** (pas de multi-agent) qui appelle des outils.
- Clés API uniquement côté backend.

Ajustement par rapport à `8_Architecture_Technique.md` : dans l'arborescence indicative,
`market.py`, `news.py`… sont au même niveau que `routes/`. Je propose de les placer **dans**
`api/routes/` (plus cohérent). Les spécifications restent dans `prompt_claude/docs/` ;
`docs/` contient mes explications.

## 3. Contradictions entre documents (à trancher par vous)

| # | Sujet | Doc A | Doc B |
|---|---|---|---|
| C1 | Pages / navigation | `7_Interface_utilisateur` : Overview, Markets, Watchlist, Analysis, Portfolio, News, Economic Calendar, Finny Chat, Reports, Settings | `13_Design_requirement` : Overview, Global Market Monitor, Market Intelligence, Financial News, Investment Simulator, Virtual Portfolio, Historical Backtesting, Financial Learning, Reports, Settings |
| C2 | Thème | `7` : « Mode sombre disponible » | `13` : palette claire (fond #F5F4F2) sans mode sombre explicite |
| C3 | Portefeuilles | `3` : un portefeuille virtuel de 100 USD | `12` : plusieurs portefeuilles virtuels indépendants |
| C4 | Ordres | `3` : achats/ventes simples | `12` : ordres market/limit, stop loss, take profit, slippage |

Ma recommandation : `12` et `13` sont les plus récents → ils priment, avec un mode sombre
optionnel ajouté, et un portefeuille par défaut de 100 USD (C3). **Décision du 2026-11-24 : C3 = plusieurs
portefeuilles avec un portefeuille par défaut de 100 USD ; C4 = ordres complets du doc 12 (voir JOURNAL, Phase 6a).**
**Ces conflits concernent les
phases 6–7 ; ils ne bloquent pas la Phase 2.**

## 4. Points à vérifier avant de coder (pas d'hypothèse)

- **Twelve Data (plan gratuit)** : quotas, accès aux indices (S&P 500, Nasdaq) — souvent
  restreint aux plans payants ; dans ce cas on afficherait des ETF (SPY, QQQ) **en le signalant
  clairement**. WebSocket : vérifier les conditions.
- **Finnhub (plan gratuit)** : endpoints réellement accessibles, quota par minute, WebSocket.
- **FRED** : gratuit ; choisir et documenter les séries (CPIAUCSL, FEDFUNDS, GDP, UNRATE, DGS10…).
- **Scrapling** : interface MCP réellement disponible dans la doc officielle (Phase 4).
- **Gemini TTS** : modèles et voix disponibles (Phase 5/8).

Ces vérifications seront faites sur la documentation officielle **et** par des appels de test
réels avec vos clés.

## 5. Dépendances (Phase 2)

Backend (Python 3.12 dans un venv géré par `uv`) :

| Paquet | Rôle |
|---|---|
| `fastapi`, `uvicorn[standard]` | API web |
| `pydantic`, `pydantic-settings` | Validation + lecture de `.env` |
| `httpx` | Client HTTP async pour les 3 API |
| `sqlalchemy`, `alembic`, `psycopg[binary]` | ORM, migrations, driver PostgreSQL (Neon) |
| `tenacity` | Ré-essais contrôlés en cas d'erreur réseau |
| `pytest`, `pytest-asyncio`, `respx` | Tests (respx simule HTTP **uniquement dans les tests**) |

Plus tard : `groq`, `google-genai`, `python-telegram-bot`, `scrapling`, `mcp`, et côté frontend Next.js/Tailwind.
Tout est gratuit / open source.

## 6. Variables d'environnement

| Variable | Service | Phase |
|---|---|---|
| `TWELVEDATA_API_KEY` | Twelve Data | 2 |
| `FINNHUB_API_KEY` | Finnhub | 2 |
| `FRED_API_KEY` | FRED | 2 |
| `DATABASE_URL` | Neon PostgreSQL | 2 |
| `GROQ_API_KEY`, `GROQ_LLM_MODEL`, `GROQ_STT_MODEL` | Groq | 5 |
| `GEMINI_API_KEY`, `GEMINI_TTS_MODEL`, `GEMINI_TTS_VOICE` | Gemini | 5/8 |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET` | Telegram | 8 |

Voir `.env.example`.

## 7. Plan de développement

| Phase | Contenu | Critère de validation |
|---|---|---|
| **1** ✅ | Audit, repo git, plan | Ce document validé par vous |
| **2a** | Squelette FastAPI, `config.py`, `/health`, venv | `pytest` vert, `/health` répond |
| **2b** | Clients Twelve Data, Finnhub, FRED + script de test réel par fournisseur | Chaque API répond avec vos clés ; quotas/limites documentés |
| **2c** | Neon : connexion, modèles SQLAlchemy, première migration Alembic | Tables créées sur Neon |
| 3 | Market Data Engine : normalisation, cache, rate-limit, validation, fraîcheur | Tests + données réelles |
| 4 | Serveur MCP Scrapling | Outil MCP appelé depuis le backend |
| 5 | Agent Groq, prompts, outils, STT | Réponses avec appels d'outils vérifiés |
| 6 | Calculs, simulateur, portefeuille(s), backtesting | Tests déterministes des calculs |
| 7 | Dashboard Next.js (design `13`) | Pages connectées aux vraies données |
| 8 | Telegram + voix | Messages écrits et vocaux |
| 9 | Rapports 20h (Maroc), déploiement Render/Vercel, auth | Déploiement fonctionnel |

On ne passe à une phase qu'après validation de la précédente.
