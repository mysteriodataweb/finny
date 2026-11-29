# Audit Finny → Finny Guard (2026-11-29)

Source : `prompt_claude/newprompt.md` (hackathon Dev3pack, délai ≈ 4 h).
Point de départ : `main` à jour (`git pull`, commit `b8a5dfc`), aucun travail local perdu.

## 1. Architecture existante (vérifiée dans le code)

| Couche | Existant | Emplacement |
|---|---|---|
| Frontend | Next.js 16 / React, déployé sur Vercel, 10 pages (dashboard, markets, portfolio, simulator, backtesting, intelligence, reports, learning, news, settings) | `frontend/src/app/` |
| Backend | FastAPI déployé sur Render, 13 routeurs, authentification facultative | `backend/app/main.py`, `backend/app/api/routes/` |
| Base | Neon PostgreSQL + SQLAlchemy 2.1 (pilote `pg8000`) + Alembic (3 migrations) | `backend/app/db/models.py`, `backend/alembic/versions/` |
| Données | Twelve Data (cours, historiques), Finnhub (actualités, recherche, résultats), FRED (macro), avec cache et quotas | `backend/app/services/market_data/`, `market_engine/` |
| IA | Agent Groq `openai/gpt-oss-120b` avec appels d'outils, dont `propose_virtual_order` (l'IA propose, l'utilisateur confirme) | `backend/app/services/ai/` |
| Simulation | Portefeuilles virtuels (capital par défaut 100 USD), ordres market/limit/stop, frais, valorisation, snapshots | `backend/app/services/simulator/` |
| Autres | Backtesting, alertes, rapport de 20 h, Telegram, voix, cours de 15 chapitres | divers |

**Blockchain : rien n'existe** (aucun projet Anchor, aucun client Solana).

## 2. Réutilisable tel quel ou presque
- **Portefeuille virtuel** : création, cash, positions, ordres simulés → il suffit de créer un portefeuille « Finny Guard » à 1 000 USD.
- **MarketDataEngine** : cours et historiques. BTC/USD et ETH/USD chez Twelve Data : **à vérifier avec la clé** (jamais testés dans le projet).
- **Agent IA + carte de proposition** (`ProposalCard.tsx`) : même principe à étendre aux propositions d'allocation.
- **Règle « calculs uniquement en Python, jamais par le LLM »** : déjà en place, elle correspond au Risk Engine demandé.
- Cours Learning, dashboard, thème, authentification : on garde tout.

## 3. À créer
1. **Risk Engine Python** (déterministe, en points de base : 10 000 = 100 %, max 3 000 par actif, total = 10 000, aucun négatif, actifs valides).
2. **Proposition d'allocation structurée** (outil IA `propose_allocation` + schéma Pydantic).
3. **Programme Anchor `risk_guard`** : `initialize_policy`, `update_policy`, `evaluate_and_record`.
4. **Client Solana Python** (préparation, signature et envoi de la transaction sur Devnet, lecture du compte décision).
5. **Table `guard_decisions`** (détails et explication IA hors chaîne, plus signature, statut et lien Explorer) avec sa migration Alembic.
6. **Routes `/api/guard/...`** et **page Guard** dans le frontend, plus le rebranding « Finny Guard ».

## 4. Blocages critiques
| # | Blocage | Conséquence | Action |
|---|---|---|---|
| B1 | **Disque C: : 0 Go libre** (D: : 286 Go) | Les fichiers temporaires de Claude Code et les outils écrivent sur C: → sorties tronquées, installations impossibles sur C: | Libérer quelques Go sur C:, ou relancer Claude Code avec `CLAUDE_CODE_TMPDIR=D:\dev-cache\tmp` |
| B2 | **Rust, Solana CLI, Anchor et WSL absents** | Impossible de compiler et de déployer le programme sur ce PC (Anchor exige Linux/WSL, et WSL ne s'installe pas avec C: plein) | Compiler et déployer via **GitHub Actions (Ubuntu, gratuit)** ; solution de secours : **Solana Playground** dans le navigateur |
| B3 | **Portefeuille Devnet + SOL de test** | Le déploiement coûte environ 2 SOL de Devnet (gratuits, mais obtenus au robinet) | Générer une clé Devnet (je fournis la commande), puis la créditer sur https://faucet.solana.com |
| B4 | **Migrations Neon en retard** (2 tests échouent, code `42703` = colonne absente) | Le simulateur n'a pas encore toutes ses colonnes sur Neon | `cd backend` puis `.venv\Scripts\alembic upgrade head` (ton autorisation est nécessaire : base partagée) |
| B5 | **Smart App Control** bloque des DLL | `solders` (signature Solana en Python, extension compilée) risque d'être bloqué en local ; aucun problème sur Render (Linux) | À tester ; en cas de blocage, la démo Solana passe par Render |

### Réparé pendant l'audit (venv local uniquement, aucun fichier du dépôt modifié)
- SQLAlchemy 2.1.9 n'utilise plus `DISABLE_SQLALCHEMY_CEXT_RUNTIME` : le contournement de `backend/app/__init__.py` ne sert plus. SQLAlchemy a été réinstallé **en Python pur** (`DISABLE_SQLALCHEMY_CEXT=1`, `--no-binary sqlalchemy`).
- Les dépendances de la Phase 8 (google-genai, python-telegram-bot, lameenc) manquaient dans le venv : installées.
- Résultat : **231 tests réussis, 2 échecs** (B4 uniquement).

## 5. Points contradictoires (à trancher, CLAUDE.md : « ne pas choisir en silence »)
- **C1 — Capital** : le prompt demande 1 000 USD ; la décision existante (doc 3) fixe 100 USD par défaut.
  Proposition : un portefeuille « Finny Guard » à 1 000 USD, sans toucher aux portefeuilles existants.
- **C2 — Actifs** : le scénario de démo utilise BTC et ETH, alors que Finny ne gère aujourd'hui qu'actions et ETF.
  Proposition : BTC/USD et ETH/USD via Twelve Data s'ils sont disponibles sur le plan gratuit ; sinon, prix marqués « mode démo » (jamais présentés comme réels).
- **C3 — Cash** : « Cash 20 % » compte comme une ligne d'allocation (soumise elle aussi à la limite de 30 % ?).
  Proposition : le cash est exempté de la limite de 30 % (c'est une réserve, pas un risque), mais il compte dans le total de 100 %. La règle est écrite dans le programme on-chain, pas seulement côté Python.

## 6. Conception Solana retenue (simple et sûre)
- **Compte Policy** (PDA `["policy", authority]`) : `authority`, `max_asset_bps` (3 000), `version`. Seule `authority` peut appeler `update_policy` (contrainte `has_one`).
- **Compte Decision** (PDA `["decision", policy, hash]`) : `decision_hash` (sha256 **calculé par le programme** sur les allocations reçues), `status` (APPROVED / REJECTED), `reason_code`, `total_bps`, `max_seen_bps`, `policy_version`, `timestamp`.
- `evaluate_and_record` reçoit uniquement les allocations (code actif + bps), **jamais de booléen `approved`**. Il recalcule tout et **réussit même en cas de rejet** : le statut REJECTED est donc bien conservé (une transaction en erreur serait annulée).
- Python : `solana` + `solders`, instruction construite à la main (discriminateur Anchor + sérialisation Borsh). Pas d'`anchorpy`, une dépendance lourde de plus.
- La chaîne vérifie les règles codées sur les données soumises. Elle **ne vérifie pas** la véracité des prix ni de l'analyse IA (c'est écrit dans l'interface).

## 7. Plan réaliste (≈ 4 h)
| Étape | Durée | Contenu | Dépend de |
|---|---|---|---|
| 0 | 10 min | Débloquer C:, choix C1–C3, branche `finny-guard` | toi |
| 1 | 40 min | Risk Engine Python (bps) + tests, schéma de proposition, outil IA `propose_allocation` | — |
| 2 | 50 min | Programme Anchor + tests Rust + workflow GitHub Actions (compilation, puis déploiement Devnet) | B2, B3 |
| 3 | 45 min | Client Solana Python, table `guard_decisions` + migration, routes `/api/guard` | 2 déployé, B4 |
| 4 | 45 min | Page Guard (proposition, validation Python, statut on-chain, signature, lien Explorer), rebranding, décisions récentes | 3 |
| 5 | 30 min | Les 2 scénarios réels sur Devnet, documentation, script de démo | tout |

Les étapes 1 et 4 (partie hors chaîne) peuvent avancer **avant** que Solana soit débloqué.
