# État du projet Finny — passation (mis à jour le 2026-11-24)

À lire en premier pour reprendre le développement. Détails des choix : `docs/JOURNAL.md`. Problèmes rencontrés :
`docs/ERREURS_ET_AMELIORATIONS.md`. **Mise en ligne : `docs/DEPLOIEMENT.md`.** Règles de travail : `CLAUDE.md`.
Spécifications : `prompt_claude/docs/` (13 documents).

## En ligne
| Élément | Adresse |
|---|---|
| Frontend (Vercel) | https://finny-alpha.vercel.app |
| Backend (Render, gratuit, s'endort après 15 min) | https://finny-api-b51f.onrender.com — doc interactive `/docs` |
| Dépôt GitHub (public) | https://github.com/mysteriodataweb/finny — travail sur la branche `alfred/sweet-curie-o4up66` |

## Phases (plan : `docs/01_audit_et_plan.md` §7)
| Phase | État |
|---|---|
| 1 Audit et plan | ✅ |
| 2 Backend, fournisseurs, base Neon + Alembic | ✅ |
| 3 Market Data Engine + dashboard connecté | ✅ |
| 4 Serveur MCP Scrapling | ✅ (local ; désactivé sur Render) |
| 5a/5b Agent IA Groq, messages vocaux Whisper | ✅ |
| 5c Mouvements, alertes, calendrier des résultats | ✅ |
| 6a Simulateur et portefeuilles virtuels | ✅ |
| 6b Simulation assistée par l'IA (confirmation explicite) | ✅ |
| 6c Backtesting sans biais d'anticipation | ✅ |
| 7 Recherche, watchlist, secteurs | ✅ |
| 8 Telegram + synthèse vocale Gemini | ✅ (code et tests simulés ; **à essayer avec vos clés**) |
| 9 Rapport de 20 h, authentification, guide de déploiement | ✅ (code sur `main` ; authentification **non activée** pour l'instant) |

Tout ce qui a été développé depuis la Phase 5c l'a été **sans clés API** (environnement cloud) : fournisseurs, Groq,
Gemini et Telegram ont été simulés dans les tests, la base testée sur un PostgreSQL 16 local. Les scripts `check_*.py`
servent à valider le comportement réel avec vos clés.

## Ajouts après la Phase 9
- **Cours Financial Learning** (2026-11-27) : 15 chapitres du débutant à l'avancé, quiz, progression
  (`frontend/content/learning/`, détails dans JOURNAL).

## Actions manuelles en attente (dans l'ordre)
1. **Régénérer la clé Finnhub** (apparue dans un journal local en Phase 3), puis la mettre dans `.env` et sur Render.
2. `cd backend` puis `.venv\Scripts\alembic upgrade head` (tables et colonnes des Phases 5c et 6a sur Neon).
3. `.venv\Scripts\python scripts\check_providers.py` : vérifie aussi les champs du calendrier des résultats, de la
   recherche Finnhub et la cotation d'un ETF sectoriel.
4. `.venv\Scripts\python scripts\check_tts.py` : choisir `GEMINI_TTS_MODEL` et `GEMINI_TTS_VOICE`.
5. Créer le bot Telegram et tester en local (`telegram_polling.py`).
6. Code déjà sur `main` (Render redéploie). Suivre `docs/DEPLOIEMENT.md` : migrations, redéploiement Vercel, puis
   Telegram et GitHub Actions. Plus tard : activer l'authentification (§2 bis).

## Pistes d'amélioration (non commencées)
- Compteur journalier des crédits Twelve Data (800/jour).
- Vérification des alertes et des ordres en attente côté serveur (planificateur).
- Devises et matières premières (disponibilité gratuite à vérifier).
- Backtesting à dates libres (`start_date` / `end_date`).

## Variables d'environnement
Liste complète et commentée : `.env.example` (racine). Le fichier `.env` n'est **jamais** versionné : dans un
nouvel environnement, il faut le recréer avec les clés (Twelve Data, Finnhub, FRED, Groq, Gemini, Neon, Telegram).

## Lancer et tester
```bash
# Backend (Python 3.13)
cd backend
uv venv --python 3.13 .venv && uv pip install --python .venv -r requirements-dev.txt
.venv/bin/python -m pytest -q                     # 219 tests (ceux qui touchent Neon sont ignorés sans DATABASE_URL ;
                                                  # FINNY_TEST_PG_URL=… pour rejouer les tests de base sur un PostgreSQL vide et migré)
.venv/bin/uvicorn app.main:app --reload           # http://localhost:8000/docs
.venv/bin/python scripts/check_providers.py       # vraies API (Twelve Data, Finnhub, FRED)
.venv/bin/python scripts/check_agent.py           # vrai modèle Groq
.venv/bin/python scripts/check_tts.py             # modèles TTS Gemini accessibles + échantillon audio
.venv/bin/python scripts/telegram_polling.py      # bot Telegram en local (polling)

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
- Calculs financiers uniquement en Python (`analysis/`, `simulator/rules.py`, `backtest/engine.py`), jamais par le LLM.
- Conflits C3/C4 tranchés le 2026-11-24 : plusieurs portefeuilles (défaut 100 USD), ordres complets du doc 12,
  actions fractionnaires, frais 0,1 % / spread 0,05 % / slippage 0,05 %.
- L'IA **propose** des ordres virtuels, l'utilisateur **confirme** dans l'application web (jamais depuis Telegram).
- Quota Twelve Data compté en crédits ; tâches de fond avec réserve de 4 crédits pour l'affichage ; watchlist,
  secteurs et recherche via Finnhub.
- Authentification : mot de passe unique + jeton signé ; **facultative pour l'instant** (décision du 2026-11-24) :
  sans `FINNY_ACCESS_PASSWORD`, l'API reste ouverte. À activer avant de partager l'adresse (`DEPLOIEMENT.md` §2 bis).
