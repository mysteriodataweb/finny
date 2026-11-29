# Finny Guard

> **Reprendre le développement :** lire d'abord [`docs/ETAT_DU_PROJET.md`](docs/ETAT_DU_PROJET.md) (état, prochaine étape, commandes).

Copilote financier pédagogique (ex-Finny) : propositions d'allocation de l'IA, contrôle Python et vérification
indépendante sur **Solana Devnet** ([`docs/04_solana_backend.md`](docs/04_solana_backend.md)). Aussi : surveillance des marchés, actualités,
indicateurs macroéconomiques, analyses pédagogiques et portefeuille **virtuel**
(aucune transaction réelle).

> Statut : **phases 1 à 9 développées** (2026-11-24) — reste la mise en ligne avec vos clés :
> [`docs/DEPLOIEMENT.md`](docs/DEPLOIEMENT.md).

## Structure du dépôt

```
finny/
├── prompt_claude/docs/   # Cahier des charges (source des exigences)
├── docs/                 # Explications techniques, journal des changements, erreurs
├── backend/              # FastAPI, moteur de marché, agent IA, simulateur, backtesting, Telegram, rapports
├── scrapling-mcp/        # Serveur MCP Scrapling indépendant (Phase 4)
├── frontend/             # Next.js + TypeScript + Tailwind (dashboard)
├── deploy/               # Modèle de planification GitHub Actions (rapport de 20 h)
├── .env.example          # Variables d'environnement attendues (sans secrets)
└── CLAUDE.md             # Règles de collaboration
```

## Stack

| Couche | Technologie |
|---|---|
| Backend | Python, FastAPI, Pydantic, SQLAlchemy |
| Base de données | Neon PostgreSQL |
| Données | Twelve Data, Finnhub, FRED |
| Collecte Web | Scrapling (serveur MCP) |
| IA | Groq (LLM + Whisper STT), Gemini (TTS) |
| Frontend | Next.js, TypeScript, Tailwind CSS |
| Messagerie | Telegram Bot API |
| Hébergement | Vercel (frontend), Render (backend) |

## Sécurité

- Les clés API vivent uniquement dans `.env` (ignoré par git), côté backend.
- `.env.example` liste les variables attendues, sans valeurs.
