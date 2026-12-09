# 🛡️ Finny Guard

**Copilote financier pédagogique : l'IA propose, un moteur de règles Python décide, et Solana Devnet vérifie.**

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Tailwind](https://img.shields.io/badge/Tailwind-4-06B6D4?logo=tailwindcss&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-4169E1?logo=postgresql&logoColor=white)
![Groq](https://img.shields.io/badge/LLM-Groq-F55036)
![Solana](https://img.shields.io/badge/Solana-Devnet%20·%20Rust-9945FF?logo=solana&logoColor=white)
![Telegram](https://img.shields.io/badge/bot-Telegram-26A5E4?logo=telegram&logoColor=white)
![Tests](https://img.shields.io/badge/tests%20backend-351%20passing-success?logo=pytest&logoColor=white)

Finny aide un investisseur débutant à **comprendre** les marchés : suivi des cours, actualités,
indicateurs macroéconomiques, analyses expliquées en langage simple, portefeuille **virtuel**,
backtesting et cours progressifs. Le module **Risk Guard** ajoute une garantie vérifiable : une
allocation proposée par l'IA n'est acceptée que si des règles déterministes l'approuvent. La décision
est ensuite recalculée indépendamment par un programme Solana et inscrite sur la blockchain de test.

> ⚠️ **Projet pédagogique.** Aucune transaction réelle, aucun argent réel. Portefeuilles virtuels,
> cours différés, Solana **Devnet** uniquement. Finny n'est pas un conseiller en investissement.

## Le principe : trois niveaux de confiance

```mermaid
flowchart LR
    U([Utilisateur]) -->|question| IA["Agent IA Finny<br/>Groq · outils typés"]
    IA -->|"propose une allocation<br/>(sans effet)"| RE["Risk Engine Python<br/>règles en entiers (bps)"]
    RE -->|APPROVED / REJECTED<br/>+ toutes les raisons| U
    U -->|confirme| TX["Transaction signée<br/>Solana Devnet"]
    TX --> P["Programme Rust risk_guard<br/>recalcule la décision"]
    P -->|compte relu sur la chaîne| U
```

1. **L'IA propose**, sans jamais décider : l'outil `propose_allocation` n'a aucun effet et refuse les
   champs inconnus. L'IA ne peut donc pas s'auto-attribuer un statut `approved`.
2. **Le Risk Engine décide** (`backend/app/services/guard/risk_engine.py`) : au plus 30 % par actif
   (CASH exempté), un total exactement égal à 100 %, des actifs connus et sans doublon. Les calculs se
   font en points de base entiers, donc sans erreur d'arrondi, et **toutes** les raisons d'un refus
   sont renvoyées.
3. **Solana vérifie** : le programme Rust recalcule la décision on-chain. Finny relit le compte et
   affiche ce résultat. Le statut Python et le statut on-chain restent deux champs séparés, jamais
   recopiés l'un dans l'autre.

Programme déployé sur Devnet : [`4GgmfZyJiZEsjX3RJ1udKsLbZvEyP68nkLNKU7FJyT38`](https://explorer.solana.com/address/4GgmfZyJiZEsjX3RJ1udKsLbZvEyP68nkLNKU7FJyT38?cluster=devnet).
Détails : [docs/03_risk_engine.md](docs/03_risk_engine.md) et [docs/04_solana_backend.md](docs/04_solana_backend.md).

## Fonctionnalités

| Module | Ce qu'il fait |
|---|---|
| **Overview** | Vue d'ensemble des marchés et des portefeuilles, dernières décisions du Risk Guard |
| **Global Market Monitor** | Cotations différées (Twelve Data, Finnhub), grands indices via les ETF SPY, QQQ et DIA (toujours étiquetés comme ETF), secteurs, watchlist, recherche |
| **Market Intelligence** | Mouvements inhabituels, volatilité, alertes de prix, calendrier des résultats, analyses de l'IA |
| **Financial News** | Actualités financières (Finnhub) et indicateurs macroéconomiques (FRED) |
| **Assistant Finny** | Agent Groq avec outils typés, messages vocaux transcrits par Whisper. Tous les calculs financiers sont faits en Python, jamais par le LLM |
| **Investment Simulator** | Plusieurs portefeuilles virtuels (100 USD par défaut), ordres au marché, limite, stop loss et take profit, actions fractionnaires, frais, spread et slippage simulés. L'IA peut proposer un ordre, que l'utilisateur confirme |
| **Virtual Portfolio** | Positions, plus-values et moins-values, comparaison avec le S&P 500 (via SPY) |
| **Historical Backtesting** | Test d'une stratégie sur données historiques réelles, sans biais d'anticipation |
| **Risk Guard** | Vérification d'une allocation par le Risk Engine, puis enregistrement sur Solana Devnet |
| **Financial Learning** | 15 chapitres du niveau débutant à avancé, avec quiz et suivi de progression |
| **Reports** | Rapport financier quotidien de 20 h, déclenché par un workflow GitHub Actions (modèle dans `deploy/`) |
| **Bot Telegram** | Conversations écrites et vocales, réponses lues par synthèse vocale Gemini |

## Architecture

```mermaid
flowchart TB
    subgraph Clients
        WEB["Next.js 16 · Vercel"]
        TG["Bot Telegram"]
    end
    subgraph Backend["FastAPI · Render"]
        API["API REST /api/*"]
        ME["Market Data Engine<br/>limiteurs de débit + cache"]
        AG["Agent IA (Groq)"]
        SIM["Simulateur · Backtesting"]
        RG["Risk Engine + client Solana"]
    end
    WEB --> API
    TG --> API
    API --> ME & AG & SIM & RG
    ME --> TD["Twelve Data"] & FH["Finnhub"] & FRED["FRED"]
    AG -.->|MCP, lecture seule| SC["Serveur MCP Scrapling<br/>domaines en liste blanche"]
    API --> DB[("PostgreSQL · Neon<br/>migrations Alembic")]
    RG --> SOL["Solana Devnet<br/>programme risk_guard"]
    GH["GitHub Actions"] -->|rapport de 20 h| API
```

| Couche | Technologies |
|---|---|
| Backend | Python 3.13, FastAPI, Pydantic, SQLAlchemy, Alembic, httpx |
| Base de données | PostgreSQL sur Neon |
| Données de marché | Twelve Data, Finnhub, FRED (plans gratuits, quotas suivis en crédits) |
| Collecte web | Serveur MCP Scrapling maison : 3 outils en lecture seule, domaines en liste blanche, `robots.txt` respecté |
| IA | Groq (LLM `openai/gpt-oss-120b`, transcription Whisper), Gemini (synthèse vocale) |
| Blockchain | Programme Rust sur Solana Devnet, client Python `solders` + `httpx` |
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS 4, thèmes clair et sombre |
| Hébergement | Vercel (frontend), Render (backend), GitHub Actions (tâches planifiées) |

## Démarrage rapide

Prérequis : Python 3.13, [uv](https://docs.astral.sh/uv/), Node.js 20+ et les clés listées dans
[`.env.example`](.env.example) (Twelve Data, Finnhub, FRED, Groq, Gemini, Neon, Telegram, toutes
disponibles avec un plan gratuit). Copier `.env.example` en `.env` à la racine et le remplir.

**Backend**

```bash
cd backend
uv venv --python 3.13 .venv && uv pip install --python .venv -r requirements-dev.txt
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload            # http://localhost:8000/docs
```

**Frontend**

```bash
cd frontend && npm install && npm run dev          # http://localhost:3000
```

**Tests et vérifications**

```bash
cd backend && .venv/bin/python -m pytest -q        # les tests Neon sont ignorés sans DATABASE_URL
.venv/bin/python scripts/check_providers.py        # vérifie les vraies API avec vos clés
```

Sous Windows, remplacer `.venv/bin/` par `.venv\Scripts\`. Commandes détaillées (serveur MCP, bot
Telegram, synthèse vocale) : [docs/ETAT_DU_PROJET.md](docs/ETAT_DU_PROJET.md). Mise en ligne :
[docs/DEPLOIEMENT.md](docs/DEPLOIEMENT.md).

## Structure du dépôt

```
finny/
├── backend/              # FastAPI : API, moteur de marché, agent IA, simulateur, backtesting,
│                         #   Risk Engine, client Solana, Telegram, rapports ; tests pytest
├── frontend/             # Next.js : dashboard, Risk Guard, cours (content/learning/*.md)
├── solana/               # Programme Rust risk_guard (Devnet) et ses tests
├── scrapling-mcp/        # Serveur MCP de lecture web, séparé du backend
├── deploy/               # Modèle GitHub Actions du rapport de 20 h
├── .github/workflows/    # Compilation et tests du programme Solana
├── docs/                 # Choix techniques, journal, erreurs rencontrées, déploiement
└── prompt_claude/docs/   # Cahier des charges (13 documents)
```

## Documentation

| Document | Contenu |
|---|---|
| [ETAT_DU_PROJET.md](docs/ETAT_DU_PROJET.md) | État des phases, décisions prises, commandes, actions en attente |
| [01_audit_et_plan.md](docs/01_audit_et_plan.md) | Audit initial et plan de développement par phases |
| [02_audit_finny_guard.md](docs/02_audit_finny_guard.md) | Audit et conception de Finny Guard |
| [03_risk_engine.md](docs/03_risk_engine.md) | Règles du Risk Engine et intégration à l'agent |
| [04_solana_backend.md](docs/04_solana_backend.md) | Du backend FastAPI au programme Solana |
| [SOURCES_DONNEES.md](docs/SOURCES_DONNEES.md) | Ce que les plans gratuits permettent réellement, vérifié avec les vraies clés |
| [DEPLOIEMENT.md](docs/DEPLOIEMENT.md) | Mise en ligne : Neon, Render, Vercel, Telegram, GitHub Actions |
| [JOURNAL.md](docs/JOURNAL.md) | Journal des changements et des choix techniques |
| [ERREURS_ET_AMELIORATIONS.md](docs/ERREURS_ET_AMELIORATIONS.md) | Erreurs rencontrées, solutions et pistes d'amélioration |

## Sécurité et fiabilité

- Les clés API restent côté backend, dans `.env` (ignoré par git). `.env.example` liste les
  variables attendues, sans aucune valeur.
- Avant tout envoi, le client Solana vérifie qu'il parle bien à Devnet (empreinte du bloc genèse) :
  un RPC Mainnet est refusé. Chaque demande porte un identifiant unique, donc pas de double envoi.
- Le serveur MCP n'accepte que des domaines en liste blanche, en HTTPS, sans exécution de JavaScript.
- Les cours sont toujours marqués « différé », jamais « temps réel ». Un symbole inconnu renvoie une
  erreur, jamais un prix de 0.
- L'authentification par mot de passe (`FINNY_ACCESS_PASSWORD`) est prête mais facultative. Elle
  doit être activée avant de partager l'adresse publique (voir
  [DEPLOIEMENT.md](docs/DEPLOIEMENT.md), §2 bis).
