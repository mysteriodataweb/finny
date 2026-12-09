# Finny Guard : frontend

Dashboard web de [Finny Guard](../README.md), construit avec **Next.js 16** (App Router), **React 19**,
**TypeScript** et **Tailwind CSS 4**, avec thèmes clair et sombre.

> ⚠️ Next.js 16 diffère des versions plus anciennes (`cacheComponents`, directive `"use cache"`, etc.).
> Lire [AGENTS.md](AGENTS.md) avant de modifier le code.

## Pages

| Route | Module |
|---|---|
| `/` | Overview : présentation, état des marchés et des portefeuilles, dernières décisions du Risk Guard |
| `/markets` | Global Market Monitor : indices (via ETF), actions, secteurs, watchlist, recherche |
| `/intelligence` | Market Intelligence : mouvements inhabituels, alertes, calendrier des résultats, analyses IA |
| `/news` | Financial News : actualités et indicateurs économiques |
| `/simulator` | Investment Simulator : ordres virtuels (marché, limite, stop loss, take profit) |
| `/portfolio` | Virtual Portfolio : positions, performance, comparaison avec le S&P 500 |
| `/guard` | Risk Guard : vérification d'une allocation, puis enregistrement sur Solana Devnet |
| `/backtesting` | Historical Backtesting |
| `/learning`, `/learning/[slug]` | Financial Learning : 15 chapitres statiques (`content/learning/*.md`), quiz, progression |
| `/reports` | Rapports quotidiens |
| `/settings` | Préférences, thème, état des services |

La navigation est définie dans `src/lib/nav.ts`.

## Organisation

```
frontend/
├── content/learning/   # Chapitres du cours, en Markdown
├── src/app/            # Pages (App Router)
├── src/components/     # Composants par module (guard, simulator, charts, layout…)
└── src/lib/            # Client API (api.ts), navigation, utilitaires Risk Guard et portefeuille
```

## Lancer en local

Le frontend appelle l'API FastAPI du dossier `backend/`, qui doit tourner en parallèle.

```bash
cp .env.example .env.local     # NEXT_PUBLIC_API_URL=http://localhost:8000
npm install
npm run dev                    # http://localhost:3000
```

| Commande | Rôle |
|---|---|
| `npm run dev` | Serveur de développement |
| `npm run lint` | ESLint |
| `npm run build` | Build de production (vérifie aussi les types) |
| `npm run start` | Sert le build de production |

`NEXT_PUBLIC_API_URL` est intégrée au build et visible dans le navigateur : n'y mettre aucun secret.
Toutes les clés API restent côté backend.

## Déploiement

Vercel, avec `frontend` comme Root Directory et `NEXT_PUBLIC_API_URL` pointant vers l'API Render.
Procédure complète : [docs/DEPLOIEMENT.md](../docs/DEPLOIEMENT.md).
