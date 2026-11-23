# Journal des changements et explications

Chaque changement important est expliqué ici simplement.

## 2026-11-21 — Phase 1 : création du dépôt

| Fichier | Pourquoi |
|---|---|
| `.git/` | Dépôt git initialisé (branche `main`) pour suivre l'historique et pouvoir revenir en arrière. |
| `.gitignore` | Empêche de versionner `.env` (secrets), les venv Python, `node_modules`, caches et logs. |
| `.env.example` | Liste les variables attendues **sans valeurs** : quelqu'un qui clone le projet sait quoi configurer. |
| `README.md` | Présentation, stack et structure du projet. |
| `docs/01_audit_et_plan.md` | Audit, architecture, contradictions, dépendances, plan. |
| `docs/ERREURS_ET_AMELIORATIONS.md` | Erreurs rencontrées et pistes d'amélioration. |

Aucun fichier existant n'a été supprimé ni modifié.

## 2026-11-21 — Phase 2a : squelettes + premier déploiement

### Backend (`backend/`)
| Fichier | Rôle |
|---|---|
| `app/config.py` | Lit `.env` (racine) avec `pydantic-settings`. Clés stockées en `SecretStr` (jamais affichées). Accepte `FINNHUB_API_KEY` **et** l'ancien nom `FINHUB_API_KEY`. |
| `app/main.py` | Application FastAPI + CORS (seul le frontend autorisé peut appeler l'API depuis un navigateur). |
| `app/api/routes/health.py` | `GET /health` : l'API répond + indique quelles clés sont *présentes* (oui/non), sans valeur. |
| `tests/test_health.py` | 4 tests : santé, non-fuite des secrets, ancien nom Finnhub, lecture des origines CORS. |
| `requirements.txt` / `requirements-dev.txt` | Dépendances production / développement (tests). |
| `.python-version` | Python 3.13 (déjà installé ; 3.12 impossible à télécharger, disque C: plein). |

Lancer en local (PowerShell) :
```powershell
cd D:\projects\finny\backend
.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload      # http://localhost:8000/health
python -m pytest -q
```

### Frontend (`frontend/`)
Next.js 16 + TypeScript + Tailwind 4, palette Finny (doc 13). La page d'accueil appelle `/health`
et affiche l'état de l'API. `NEXT_PUBLIC_API_URL` indique l'adresse du backend (ce n'est **pas**
un secret : elle est visible dans le navigateur).

```powershell
cd D:\projects\finny\frontend
npm run dev                        # http://localhost:3000
```

### Déploiement
| Élément | Valeur |
|---|---|
| GitHub (privé) | https://github.com/mysteriodataweb/finny |
| Backend — Render (gratuit, Frankfurt) | https://finny-api-b51f.onrender.com — redéploie automatiquement à chaque `git push` sur `main` |
| Frontend — Vercel | https://finny-alpha.vercel.app — déployé via `vercel deploy --prod` depuis `frontend/` |

Variables sur Render : `APP_ENV`, `TWELVEDATA_API_KEY`, `FINNHUB_API_KEY`, `FRED_API_KEY`
(pas encore `DATABASE_URL` : la base n'est pas utilisée avant la Phase 2c).
Variable sur Vercel : `NEXT_PUBLIC_API_URL`.

**Plan gratuit Render** : le serveur s'endort après ~15 min sans trafic ; la première requête
suivante prend ~1 min (la page l'indique).

## 2026-11-21 — Structure du frontend (design doc 13)

Décisions prises avec l'utilisateur :
- Navigation : **liste du document 13** (10 modules).
- Thème : **clair par défaut + mode sombre** (bouton lune/soleil, mémorisé dans le navigateur).
- Référence visuelle : `prompt_claude/photo.jpg` (barre latérale noire arrondie, grande carte blanche,
  tuiles grises, onglets texte, accent bordeaux à la place du noir).
- Structure maintenant, données plus tard : **aucune valeur inventée**. Chaque carte vide indique
  la phase qui l'alimentera (badge « Phase 3 », « Phase 6 »…).

| Fichier | Rôle |
|---|---|
| `frontend/src/lib/nav.ts` | Liste unique des 10 modules (lien, icône, phase, description). |
| `frontend/src/components/layout/Sidebar.tsx` | Barre latérale sombre (icônes seules sur tablette, icônes + texte sur grand écran). |
| `frontend/src/components/layout/MobileNav.tsx` | Menu ☰ pour téléphone (< 768 px). |
| `frontend/src/components/layout/Topbar.tsx` | Recherche (désactivée jusqu'en Phase 3), thème, notifications, profil. |
| `frontend/src/components/layout/ThemeToggle.tsx` | Bascule clair/sombre (classe `.dark` sur `<html>`). |
| `frontend/src/components/ui/*` | Briques réutilisables : `Card`, `EmptyState`, `PhaseBadge`, `Tabs`, `PageHeader`. |
| `frontend/src/components/ModulePage.tsx` | Gabarit commun des pages de modules. |
| `frontend/src/app/<module>/page.tsx` | Une page par module (markets, intelligence, news, simulator, portfolio, backtesting, learning, reports, settings). |
| `frontend/src/app/page.tsx` | Overview : accueil, indices (noms seuls), mouvements, actualités, portefeuille (100 $ de capital initial, valeur du cahier des charges), alertes, rapport, état de l'API. |

Vérifications : `tsc` OK, lint OK, build Vercel OK, les 10 pages répondent en production.

## 2026-11-22 — Phase 2b : clients Twelve Data, Finnhub, FRED

| Fichier | Rôle |
|---|---|
| `backend/app/services/market_data/base.py` | Commun : erreurs (`ProviderError`, `RateLimitError`, `AccessDeniedError`), limiteur de débit (fenêtre glissante), cache mémoire à durée de vie, provenance (`ProviderResult`). |
| `.../twelvedata.py` | Cotations, historique, quota. Détecte les erreurs renvoyées avec un HTTP 200. |
| `.../finnhub.py` | Cotations, actualités, profils, calendrier des résultats. |
| `.../fred.py` | Séries macro (inflation, taux, chômage, PIB, obligations) avec leur signification. |
| `backend/tests/test_providers.py` | 15 tests (réseau simulé, clairement marqué comme fixtures) : cache, quota, erreurs, clés jamais exposées, zéros Finnhub, valeurs manquantes FRED. |
| `backend/scripts/check_providers.py` | Vérification avec les **vraies** API (≈ 3 crédits Twelve Data). |
| `docs/SOURCES_DONNEES.md` | Ce que les plans gratuits permettent réellement. |

Pourquoi un **client asynchrone** (`httpx.AsyncClient`) : FastAPI pourra interroger plusieurs
fournisseurs en parallèle sans bloquer le serveur.
Pourquoi **refuser** l'appel quand le quota est atteint (plutôt qu'attendre) : une page web ne doit
pas rester bloquée une minute ; et dépasser le quota gratuit peut faire suspendre la clé.

Commandes (PowerShell) :
```powershell
cd D:\projects\finny\backend
.venv\Scripts\python -m pytest -q                 # 19 tests
.venv\Scripts\python scripts\check_providers.py   # vraies API
```

## 2026-11-23 — Phase 2c : base de données Neon

| Fichier | Rôle |
|---|---|
| `backend/app/db/models.py` | Les 13 entités du doc 9 (+ 3 tables de liaison : `watchlist_items`, `portfolio_positions`, `economic_observations`). |
| `backend/app/db/session.py` | Connexion à Neon (SQLAlchemy + pg8000), TLS vérifié, session par requête. |
| `backend/alembic/` + `alembic.ini` | Migrations. L'URL vient du `.env`, jamais écrite dans les fichiers. |
| `backend/alembic/versions/2026_11_23_0111-…_schema_initial.py` | Création des 16 tables + insertion des 3 fournisseurs dans `data_sources`. |
| `backend/tests/test_db.py` | 8 tests (dont 6 sur Neon, dans une transaction annulée : rien n'est conservé). |

### Choix expliqués
- **Provenance** (exigence du doc 9) : `market_data`, `financial_news` et `economic_observations`
  ont toutes `source_id`, `external_id`, `published_at`, `retrieved_at`,
  `reference_period_start/end` et `validation_status` (pending / validated / rejected / stale).
- **Argent en `Numeric`** (décimal exact) et jamais en `float` : `0.1 + 0.2` ne doit pas donner `0.30000000000000004` sur un solde.
- **Règles métier garanties par la base** (même si le code a un bug) :
  solde ≥ 0 (pas de découvert), quantité ≥ 0 (pas de vente à découvert), ordre limit/stop ⇒ prix de déclenchement,
  ordre exécuté ⇒ prix réel observé + horodatage (doc 12 : pas d'exécution arbitraire).
- **Valeurs par défaut du cahier des charges** : capital 100 USD, tolérance au risque modérée, fuseau `Africa/Casablanca`, benchmark SPY.
- **Enums en texte + contrainte CHECK** plutôt qu'en type ENUM PostgreSQL : plus simple à faire évoluer avec Alembic.
- **ETF ↔ indice** : colonne `assets.tracks_index` (ex. SPY → « S&P 500 »), pour toujours afficher qu'il s'agit d'un ETF.

### Commandes (PowerShell)
```powershell
cd D:\projects\finny\backend
.venv\Scripts\alembic current                       # version du schéma sur Neon
.venv\Scripts\alembic revision --autogenerate -m "…" # après modification de models.py
.venv\Scripts\alembic upgrade head                  # appliquer
.venv\Scripts\alembic check                         # vérifier qu'il n'y a pas d'écart
.venv\Scripts\python -m pytest -q                   # 27 tests
```

## 2026-11-23 — Phase 3 : Market Data Engine

```
Fournisseurs (clients Phase 2b, cache + limite de débit partagés)
  → MarketDataEngine : normalise, valide, qualifie la fraîcheur      backend/app/services/market_engine/engine.py
  → Routes /api/... (JSON avec provenance)                          backend/app/api/routes/market.py
  → Dashboard (rafraîchi 60 s, onglet visible seulement)            frontend/src/components/market/
  → Enregistrement Neon en arrière-plan (journalier, macro, news)   backend/app/services/market_engine/repository.py
```

### Routes
| Route | Données | Coût fournisseur |
|---|---|---|
| `GET /api/market/overview` | SPY, QQQ, DIA (ETF répliquant S&P 500, Nasdaq-100, Dow Jones) | 3 crédits Twelve Data, **1 requête groupée**, cache 60 s |
| `GET /api/market/quotes?symbols=AAPL,NVDA` | Cotations (max 5 symboles) | 1 crédit/symbole |
| `GET /api/market/history/{symbol}?interval=1day&outputsize=30` | Historique OHLCV validé | 1 crédit, cache 1 h |
| `GET /api/news?category=general&limit=20` | Actualités Finnhub | cache 5 min |
| `GET /api/news/company/{symbol}?days=7` | Actualités d'une entreprise | cache 10 min |
| `GET /api/economy/indicators` | 6 séries FRED (dernière + précédente valeur) | cache 1 h |

Documentation interactive : `https://finny-api-b51f.onrender.com/docs`.

### Fraîcheur (doc 12 : « ne jamais présenter du différé comme du temps réel »)
| Statut | Quand |
|---|---|
| `delayed` (« Différé ») | Cotation récente. Le plan gratuit ne prouve pas le temps réel → **jamais `real_time`**. Marché fermé : « dernier cours de clôture du … » |
| `stale` (« Périmé ») | Dernière séance > 5 jours, ou marché ouvert mais cotation > 30 min |
| `historical` | Historique, indicateurs FRED (publiés avec décalage) |
| `unavailable` | Prix absent/invalide, symbole hors plan, horodatage manquant → **prix `null`, jamais 0 ni une valeur inventée** |

### Validation
Barre écartée si : prix ≤ 0, haut < bas, clôture hors [bas, haut], date illisible. Le nombre de barres écartées
est renvoyé (`rejected_bars`). Heures intraday converties depuis le fuseau de la place (`exchange_timezone`) vers UTC.

### Temps réel : pourquoi pas de WebSocket
Le doc 12 demande le WebSocket « lorsque l'abonnement le permet ». Sur nos plans gratuits ce n'est pas vérifié ;
on applique donc l'alternative prévue : **rafraîchissement périodique contrôlé** (60 s, pause si l'onglet est
caché, pause du délai `Retry-After` en cas de quota atteint). Le cache serveur fait que plusieurs visiteurs
ne consomment pas plus de quota.

Tests : 57 (dont 4 d'enregistrement sur Neon en transaction annulée). Vérifié avec les vraies API.

## 2026-11-23 — Phase 4 : serveur MCP Scrapling

### Vérification préalable (doc 5 : « vérifie les interfaces MCP réellement disponibles »)
Doc officielle (scrapling.readthedocs.io, PyPI) : Scrapling 0.5.1 fournit `scrapling-mcp` avec 17 outils,
**sans liste d'URL autorisées**, avec `browser_evaluate` (exécute du JavaScript arbitraire) et des outils
nécessitant un navigateur. Il exige aussi `mcp>=2`.

### Choix : notre propre serveur MCP, fin, au-dessus de la VRAIE bibliothèque Scrapling
Le doc 5 exige des URL autorisées, des outils adaptés, l'anti-doublons et l'absence d'exécution de code par le LLM.
→ `scrapling-mcp/` (processus séparé, SDK MCP officiel `FastMCP`), 3 outils en lecture seule, HTTP uniquement.
Détails : `scrapling-mcp/README.md`.

| Fichier | Rôle |
|---|---|
| `scrapling-mcp/finny_scrapling/policy.py` | Liste blanche, robots.txt, politesse, cache, doublons |
| `scrapling-mcp/finny_scrapling/server.py` | Serveur MCP (stdio) et ses 3 outils |
| `scrapling-mcp/finny_scrapling/certs.py` | Certificats Windows pour curl_cffi (Avast) |
| `scrapling-mcp/allowed_domains.txt` | nvidia.com, apple.com, microsoft.com |
| `backend/app/services/scrapling_client.py` | Client MCP : connexion durable, relance auto, outils en liste blanche, aucune clé API transmise |
| `backend/app/api/routes/web.py` | `GET /api/web/allowed-domains`, `/api/web/page?url=`, `/api/web/search?url=&keywords=` |

Vérifié de bout en bout : backend → MCP → serveur → page officielle NVIDIA (« NVIDIA Announces Financial Results
for Third Quarter Fiscal 2027 ») avec source et date ; URL non autorisée → 422.
Tests : 22 (serveur, dont échange MCP réel) + 64 (backend).

### Production
Le serveur n'est pas encore installé sur Render : les routes `/api/web/*` y répondent **503 « non configuré »**
(dégradation propre). L'installer sur Render est une décision de la Phase 9 (coût mémoire/temps de build).

## 2026-11-23 — Phase 5a : agent IA central (Groq)

### Vérifications préalables (doc officielle Groq + clé réelle)
- Modèles accessibles à la clé : seuls `openai/gpt-oss-120b` et `openai/gpt-oss-20b` sont des modèles **de production**
  avec appels d'outils (les Llama de la doc ne sont pas disponibles pour cette clé). Choix : `openai/gpt-oss-120b`.
- Plan gratuit mesuré (en-têtes `x-ratelimit-*`) : **1 000 requêtes/jour, 8 000 tokens/minute**. gpt-oss n'appelle
  pas plusieurs outils en parallèle.

### Architecture (doc 6 : un seul agent, pas de multi-agents)
| Fichier | Rôle |
|---|---|
| `backend/app/services/ai/agent.py` | Boucle : le modèle demande des outils → le backend les exécute → le modèle rédige (≤ 5 tours) |
| `backend/app/services/ai/tools.py` | 9 outils (indices, cotations, historique + stats, actualités, FRED, pages officielles via MCP). Validation des arguments, résultats compacts avec provenance |
| `backend/app/services/ai/prompts.py` | Règles : données des outils uniquement, faits/interprétations/hypothèses/prévisions, risques d'abord, contenu web = non fiable |
| `backend/app/services/ai/language.py` | Détection fr/en déterministe (gère les élisions « qu'un », « c'est ») |
| `backend/app/services/ai/llm.py` | Client Groq ; modèle lu dans `.env` (`GROQ_LLM_MODEL`) |
| `backend/app/services/analysis/indicators.py` | Variation, volatilité, drawdown, meilleur/pire jour **calculés en Python** (doc 3) |
| `backend/app/api/routes/chat.py` | `POST /api/chat` + limite par IP (6/min, 60/jour) pour protéger le quota |
| `frontend/src/components/chat/ChatPanel.tsx` | Conversation (pages Market Intelligence et Financial Learning), outils et sources affichés |

### Ce que les essais RÉELS ont révélé (et corrigé)
| Constat sur la vraie réponse | Correction |
|---|---|
| L'agent citait l'inflation, la Fed, le « PC gaming » **sans avoir appelé d'outil** (connaissances générales présentées comme faits) | Règle renforcée : tout fait macro/actualité/secteur doit venir d'un outil appelé, sinon « non vérifié » ; raisonnement `medium` (appelle alors les actualités et cite chaque risque avec sa source) |
| « Cours de clôture du 23 nov. » alors que la séance était **en cours** | Le moteur détecte la barre de la séance en cours (`last_bar_provisional`) ; l'agent écrit « dernier cours (séance en cours) » |
| Dates du plus haut / du meilleur jour **devinées** par le modèle | Dates calculées en Python et fournies par l'outil |
| « Cours d'ouverture du mois » pour la 1re clôture | Champs renommés sans ambiguïté (`close_on_first_day_of_period`…) |
| Réponse coupée | Sortie portée à 2 500 tokens (réglable) |
| Question entière en échec : Groq rejette (400) un appel d'outil hors schéma (`days: 30` > max 14) | Plus de bornes strictes dans les schémas : le code ramène les valeurs dans les limites ; repli sans outil après deux échecs |

Coût mesuré d'une analyse d'entreprise : ≈ 7 400 tokens → **environ une analyse approfondie par minute** sur le plan
gratuit (au-delà : message « réessayez dans N s »). Une question pédagogique simple : ≈ 1 600 tokens.

### Limites connues (honnêtes)
- Le modèle peut encore formuler des **scénarios chiffrés** (ex. « pourrait revenir vers 220 $ ») : ils sont présentés
  comme hypothèses, mais ne reposent sur aucun modèle de prévision.
- Aucune donnée fondamentale (chiffre d'affaires, bénéfices) n'est encore disponible : l'agent le signale.

Tests : 92 (LLM simulé pour la mécanique) + `scripts/check_agent.py` (vrai modèle).

## 2026-11-23 — Phase 5b : messages vocaux (Groq Whisper)

| Fichier | Rôle |
|---|---|
| `backend/app/services/speech/stt.py` | Transcription : format/taille vérifiés (≤ 10 Mo ; flac, mp3, mp4, m4a, ogg, wav, webm), modèle lu dans `.env` (`GROQ_STT_MODEL`) |
| `backend/app/api/routes/speech.py` | `POST /api/speech/transcribe` (multipart), limite par IP (6/min, 100/jour), lecture bornée du fichier |
| `frontend/src/components/chat/VoiceButton.tsx` | Bouton micro (MediaRecorder) ; arrêt automatique à 2 min ; gestion du refus d'accès au micro |

**Vérifié avec un vrai fichier audio** (généré par la synthèse vocale de Windows, voix « Hortense », fr-FR) :
`verbose_json` renvoie `text`, `language` (« French ») et `duration` → la route renvoie `{"language": "fr", "duration_s": 5.38}`.

- Le paramètre `prompt` de Whisper (vocabulaire : Finny, NVIDIA, ETF, S&P 500…) corrige « Nvidia » → « NVIDIA ».
- « Finny » reste transcrit « Fini » avec cette voix de synthèse (qui prononce « fi-ni », un vrai mot français).
  Pas de correction automatique (elle casserait « j'ai fini ») : **le texte dicté est placé dans la zone de saisie
  pour être relu**, jamais envoyé directement.

Tests : 107 (service Groq simulé pour la mécanique ; essai réel ci-dessus).
