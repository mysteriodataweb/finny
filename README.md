# Finny

> **Reprendre le développement :** lire d'abord [`docs/ETAT_DU_PROJET.md`](docs/ETAT_DU_PROJET.md) (état, prochaine étape, commandes).

Assistant financier personnel alimenté par l'IA : surveillance des marchés, actualités,
indicateurs macroéconomiques, analyses pédagogiques et portefeuille **virtuel**
(aucune transaction réelle).

> Statut : **Phase 1 — Audit et préparation** (voir `docs/01_audit_et_plan.md`).

## Structure du dépôt

```
finny/
├── prompt_claude/docs/   # Cahier des charges (source des exigences)
├── docs/                 # Explications techniques, journal des changements, erreurs
├── backend/              # FastAPI (Phase 2+)
├── scrapling-mcp/        # Serveur MCP Scrapling indépendant (Phase 4)
├── frontend/             # Next.js + TypeScript + Tailwind (Phase 7)
├── database/             # Schéma / migrations (Phase 2)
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
