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

## 2026-11-24 — Phase 5c : détection des mouvements, calendrier des résultats, alertes

Session de travail dans un environnement cloud **sans clés API** : tout est testé avec des réponses simulées
(fixtures ayant la forme des vraies réponses) et une vraie base PostgreSQL 16 locale. **Aucun appel réel aux
fournisseurs n'a pu être fait** : voir « À vérifier avec vos clés » ci-dessous.

### Ce qui a été construit
| Fichier | Rôle |
|---|---|
| `backend/app/services/analysis/movements.py` | **Détection déterministe en Python** (jamais par le LLM) : forte hausse/baisse, mouvement inhabituel (score z), changement de volatilité |
| `backend/app/services/market_engine/engine.py` | `movement()`, `scan_movements()`, `earnings()`, `background_quotes_wait()` |
| `backend/app/services/market_engine/schemas.py` | `MovementReport`, `MovementSignal`, `EarningsEvent` (chacun avec sa provenance) |
| `backend/app/services/alerts.py` | Règle d'alerte pure (`evaluate`) + création / suppression / réarmement / vérification |
| `backend/app/db/models.py` + `alembic/versions/2026_11_24_1000-5c1a7e2b9d40_market_alerts.py` | Nouvelle table `market_alerts` |
| `backend/app/api/routes/intelligence.py` | `GET /api/intelligence/movements`, `GET /api/intelligence/earnings` |
| `backend/app/api/routes/alerts.py` | `GET/POST /api/alerts`, `DELETE /api/alerts/{id}`, `POST /api/alerts/{id}/rearm`, `POST /api/alerts/check` |
| `backend/app/services/ai/tools.py` | 2 nouveaux outils pour l'agent : `get_market_movements`, `get_earnings_calendar` |
| `backend/app/services/market_data/base.py` | Le limiteur compte désormais des **crédits** (voir « Correction importante ») |
| `frontend/src/components/intelligence/` | `MovementsList`, `EarningsList`, `AlertsPanel` (+ `ActiveAlertsCount`) |
| `frontend/src/app/intelligence/page.tsx`, `frontend/src/app/page.tsx` | Cartes vides remplacées par les vraies données |

### Comment fonctionne la détection (explication simple)
On part des **clôtures journalières** (66 séances ≈ 3 mois, Twelve Data). On calcule les rendements journaliers
(variation d'un jour à l'autre), puis trois tests :

1. **Forte variation** : la dernière séance a bougé d'au moins ±3 %. Simple et lisible.
2. **Mouvement inhabituel (score z)** : on compare la dernière variation à la « normale » de l'actif.
   `z = (variation du jour − moyenne) / écart-type` calculés sur les séances **précédentes**.
   Exemple : un ETF qui bouge habituellement de ±0,3 %/jour et prend +1,5 % → z ≈ 5 → inhabituel, même si
   +1,5 % < 3 %. Pour Tesla, +1,5 % est banal (z faible). Seuil : |z| ≥ 2,5.
3. **Changement de volatilité** : écart-type des 5 dernières séances ÷ écart-type des séances d'avant.
   ≥ 1,8 → volatilité en hausse ; ≤ 0,5 → accalmie.

Points de rigueur :
- La période de référence **exclut** les séances analysées (sinon le jour testé « dilue » son propre score).
- Moins de 20 rendements de référence → pas de score z ni de ratio (seul le seuil de ±3 % reste) : on le dit.
- Si la dernière barre est la **séance en cours**, les signaux sont marqués « à confirmer à la clôture ».
- Ces seuils sont des **conventions**, pas des vérités de marché ; ils sont affichés sous la liste.
- Une forte variation isolée fait souvent aussi monter la volatilité sur 5 jours : les deux signaux peuvent
  apparaître ensemble, c'est cohérent (ce sont deux mesures différentes du même événement).

### Calendrier des résultats
`FinnhubClient.earnings_calendar()` (déjà vérifié en réel en Phase 2b : clé `earningsCalendar`). Les noms des champs
lus (`symbol`, `date`, `hour`, `year`, `quarter`, `epsEstimate`, `epsActual`, `revenueEstimate`, `revenueActual`)
viennent de la **documentation officielle Finnhub** ; `check_providers.py` vérifie maintenant leur présence dans la
vraie réponse. Une ligne sans symbole ou sans date est écartée ; une valeur non numérique devient `None`.
Par défaut, seules les « grandes valeurs suivies » (`EARNINGS_SYMBOLS`) sont affichées ; le bouton « Toutes »
montre tout le calendrier (le filtre ne coûte aucun appel).

### Alertes
- 4 conditions : cours ≥ seuil, cours ≤ seuil, hausse du jour ≥ X %, baisse du jour ≥ X %.
- Une alerte ne se déclenche **que sur un cours observé « différé »** : jamais sur un cours périmé ou absent
  (dans ce cas : « non évaluée », aucune décision). La valeur observée, le fournisseur et l'horodatage de marché
  sont enregistrés (contrainte en base : une alerte « déclenchée » doit avoir son observation).
- Une alerte déclenchée ne se redéclenche pas tant qu'on ne la « réarme » pas (évite les notifications en boucle).
- Vérification : par le navigateur, toutes les 10 min tant qu'une page avec alertes est ouverte
  (`POST /api/alerts/check`). **Pas encore de vérification en tâche de fond côté serveur** : Render gratuit
  s'endort après 15 min ; ce sera traité avec Telegram (Phase 8).
- Les alertes exigent la base (`DATABASE_URL`) ; sans elle, l'API répond 503 avec un message clair.
- Pas d'authentification avant la Phase 9 : `user_id` est facultatif pour l'instant.

### Correction importante : quota Twelve Data compté en crédits
En vérifiant l'affichage, l'Overview affichait « Quota atteint » sur les indices : la détection (5 historiques)
et les cotations se disputaient le quota. Deux causes :
1. **Problème existant** : le limiteur comptait des *appels*, mais Twelve Data facture des *crédits*
   (une cotation groupée SPY,QQQ,DIA = 3 crédits). Le limiteur sous-estimait donc la consommation.
   → `RateLimiter.acquire(provider, cost)` ; `quotes()` coûte 1 crédit par symbole.
2. Les tâches de fond (détection, vérification des alertes) passent maintenant **après** l'affichage :
   elles laissent toujours **4 crédits de réserve** (3 pour les indices + 1 pour le graphique). Ce qui ne peut pas
   être fait est marqué « reporté » (`deferred: true`), jamais inventé, et le navigateur réessaie après ~75 s.
   Les données en cache (1 h pour l'historique) ne coûtent rien et ne sont jamais reportées.
   Conséquence : au plus **3 symboles distincts** dans les alertes actives (3 + 4 = 7 crédits/min).

### Vérifications effectuées dans cette session
- 132 tests backend (dont 38 nouveaux), 13 ignorés (ceux qui exigent Neon).
- Migration appliquée sur un **vrai PostgreSQL 16** (SQL généré par Alembic), retour arrière testé, et
  comparaison modèles ↔ base : **aucune différence**.
- Service d'alertes exécuté sur ce PostgreSQL : création, déclenchement, contrainte refusant une alerte
  « déclenchée » sans observation.
- Frontend : `npm run lint` et `npm run build` OK ; captures d'écran (bureau et mobile 390 px, pas de défilement
  horizontal) avec un backend de test alimenté par des fixtures (scratchpad, non versionné).

### À vérifier avec vos clés (non fait ici : pas de clés dans l'environnement cloud)
```powershell
cd backend
.venv\Scripts\python scripts\check_providers.py   # vérifie aussi les champs du calendrier des résultats
.venv\Scripts\alembic upgrade head                # crée la table market_alerts sur Neon
.venv\Scripts\uvicorn app.main:app --reload       # puis ouvrir http://localhost:8000/docs
```
Puis, dans `/docs` : `GET /api/intelligence/movements`, `GET /api/intelligence/earnings`, créer une alerte avec
`POST /api/alerts` et lancer `POST /api/alerts/check`.

## 2026-11-24 — Phase 6a : simulateur d'investissement et portefeuilles virtuels

### Décisions validées (conflits C3 et C4 de `docs/01_audit_et_plan.md`)
| Sujet | Décision |
|---|---|
| C3 Portefeuilles | **Plusieurs** portefeuilles indépendants (5 max) ; un portefeuille par défaut de **100 USD** créé automatiquement |
| C4 Ordres | **Complet (doc 12)** : au marché, limite, stop loss, take profit |
| Taille des ordres | **Actions fractionnaires** (6 décimales) ; achat possible « en montant » (ex. 20 $) |
| Coûts | Frais **0,1 %**, spread **0,05 %**, slippage **0,05 %** (réglables : `SIM_*` dans `.env`) |

### Fichiers
| Fichier | Rôle |
|---|---|
| `backend/app/services/simulator/rules.py` | **Règles d'exécution pures** (Decimal) : prix effectif, conditions de déclenchement, coûts, coût moyen, gain réalisé |
| `backend/app/services/simulator/service.py` | Portefeuilles, validation et exécution des ordres, valorisation, instantanés, comparaison au S&P 500 |
| `backend/app/api/routes/portfolios.py` | `GET/POST /api/portfolios`, `GET /api/portfolios/{id}` (valorisation), ordres, annulation, instantanés |
| `backend/alembic/versions/2026_11_24_1400-6a3d1f0c7b21_simulateur.py` | Colonnes `observed_price`, `realized_pnl`, `status_reason` ; type d'actif facultatif ; contrainte « stop loss / take profit = ventes » |
| `backend/app/services/market_data/twelvedata.py` | Cache des cotations **par symbole** (voir plus bas) |
| `frontend/src/components/simulator/` | Formulaire d'ordre, listes d'ordres, sélecteur de portefeuille, valorisation |
| `frontend/src/components/portfolio/` | Page portefeuille, graphique de performance, tuile de l'Overview |

### Les règles d'exécution, expliquées simplement
Le plan gratuit ne donne que le **dernier cours différé** P (pas l'offre et la demande réelles). On suppose donc :

| Ordre | Quand il s'exécute | À quel prix |
|---|---|---|
| Au marché (achat) | tout de suite si le marché est **ouvert**, sinon au premier cours observé après l'ouverture | P × (1 + 0,025 % + 0,05 %) : demi-spread + slippage |
| Au marché (vente) | idem | P × (1 − 0,025 % − 0,05 %) |
| Limite (achat) | quand le prix acheteur supposé P × 1,00025 ≤ limite | ce prix acheteur (pas de slippage) |
| Limite (vente) / take profit | quand le prix vendeur supposé P × 0,99975 ≥ limite | ce prix vendeur |
| Stop loss | quand P ≤ seuil | comme un ordre au marché : **peut être sous le seuil** (comme en réalité lors d'une chute brutale) |

Plus les frais : 0,1 % du montant. Exemple vérifié par un test : acheter 0,5 action à P = 100 $ coûte
0,5 × 100,075 = 50,0375 $ + 0,05 $ de frais = **50,0875 $**.

Règles de rigueur (doc 12 : « un ordre ne doit pas être exécuté arbitrairement ») :
- **Jamais d'exécution** marché fermé, ni sur un cours périmé ou indisponible.
- Un ordre en attente ne s'exécute qu'avec un cours **récupéré après sa création** (pas de prix antérieur à l'ordre).
- On ne voit que les cours observés (toutes les 2 min quand la page est ouverte) : un passage bref sous une limite
  entre deux observations n'est **pas** vu. C'est volontaire : on n'invente pas de prix intermédiaire.
- Les ordres en attente sont vérifiés à chaque valorisation (`GET /api/portfolios/{id}`), dans l'ordre de création.
- Contrôle des liquidités **à la saisie** (estimation) **et à l'exécution** (prix réel) ; pas de découvert, pas de
  vente à découvert. Un ordre devenu impossible est **rejeté avec son motif** (ex. stop loss et take profit sur les
  mêmes actions : le second est rejeté car la position a déjà été vendue).
- Une demande invalide (prix limite manquant, symbole inconnu…) est refusée (422) **sans** être enregistrée.
- Verrou de ligne sur le portefeuille (PostgreSQL) : deux requêtes simultanées n'exécutent pas deux fois un ordre.

### Valorisation et comparaison au S&P 500
- Valeur = liquidités + quantité × dernier cours. Si un cours manque ou est périmé : **pas de total** (jamais estimé).
- Coût moyen **frais d'achat inclus** ; gain réalisé = produit de la vente (frais déduits) − coût moyen.
- Un **instantané** est enregistré au plus toutes les 30 min (historique des performances, Neon gratuit : 0,5 Go).
- Comparaison avec SPY depuis le **premier instantané qui a un cours de SPY** : même point de départ pour les deux
  (sinon la comparaison serait trompeuse). Graphique en **base 100** : un seul axe. Dividendes non inclus.

### Quota Twelve Data : cache par symbole
Avant, `/quote?symbol=SPY,QQQ,DIA` et `/quote?symbol=AAPL,SPY` étaient deux entrées de cache distinctes : SPY était
payé deux fois. Désormais chaque symbole a sa propre entrée (60 s) : une requête groupée ne demande que les symboles
absents du cache. Un portefeuille est limité à **4 actifs** (positions + ordres en attente) pour qu'une valorisation
tienne en une requête de 5 symboles (avec SPY).

### Utilisateur
Pas d'authentification avant la Phase 9 : un utilisateur local unique `local@finny.invalid` (domaine réservé,
aucune vraie adresse) possède les portefeuilles.

### Vérifications
- 177 tests (dont 31 pour le simulateur, chaque test de base exécuté **sur SQLite et sur un vrai PostgreSQL 16**
  avec `FINNY_TEST_PG_URL`), 13 ignorés (Neon).
- Migration appliquée sur PostgreSQL 16, retour arrière testé, aucune différence modèles ↔ base.
- Parcours complet via l'API (achat au marché, limite en attente, stop loss, rejet pour liquidités insuffisantes).
- Captures d'écran (bureau, mobile 390 px en mode sombre) avec des cours de test ; la courbe de performance a été
  vérifiée avec des instantanés de démonstration insérés dans la base de test locale (jamais sur Neon).
- Palette du graphique validée par le script de la skill dataviz (clair et sombre : tous les contrôles passent).

### À faire avec vos clés
```powershell
cd backend
.venv\Scripts\alembic upgrade head      # applique 5c1a7e2b9d40 puis 6a3d1f0c7b21 sur Neon
```
Puis, **pendant la séance de Wall Street** (9 h 30 – 16 h à New York, soit 14 h 30 – 21 h au Maroc en ce moment), passer un petit
ordre au marché dans Investment Simulator : hors séance, il reste en attente (comportement voulu).

## 2026-11-24 — Phase 6b : simulation assistée par l'IA (avec confirmation)

Principe (doc 12 §5 : « AI-Assisted Simulation with explicit user confirmation ») : **l'IA propose, l'utilisateur
décide**. Le LLM n'a AUCUN moyen de passer un ordre lui-même.

| Fichier | Rôle |
|---|---|
| `backend/app/services/ai/tools.py` | `get_virtual_portfolio` (lecture seule, aucun crédit de cotation) et `propose_virtual_order` (aucun effet : valide la forme et renvoie une « proposition ») |
| `backend/app/services/ai/agent.py` | Collecte les propositions (2 au plus par réponse) |
| `backend/app/api/routes/chat.py` | `proposals` ajouté à la réponse de `/api/chat` |
| `backend/app/services/ai/prompts.py` | Règle 10 : proposer seulement si l'utilisateur le demande, taille modeste, stop loss suggéré, ne jamais dire que l'ordre est passé ; « ne rien faire » est une réponse valable |
| `frontend/src/components/chat/ProposalCard.tsx` | Carte « Proposition d'ordre VIRTUEL — à confirmer » avec **Confirmer** / **Ignorer** |

Parcours : question → l'agent consulte le portefeuille et les données → `propose_virtual_order` → la carte s'affiche →
clic **Confirmer** → `POST /api/portfolios/{id}/orders` avec `decided_by = "ai"` et la justification de l'IA.
Le backend refait toutes les vérifications (liquidités, position, marché ouvert, cours observé) : une proposition
irréaliste est refusée ou reste en attente comme n'importe quel ordre.

Vérifié aussi : les propositions invalides (stop loss à l'achat, prix limite manquant, justification absente…) sont
refusées par l'outil. Tests : `tests/test_proposals.py` (LLM simulé).

### Vérification des documentations (réseau de l'environnement cloud)
Les sites `ai.google.dev`, `core.telegram.org`, `twelvedata.com` et `finnhub.io` sont **bloqués** dans cet
environnement. Plutôt que d'écrire des endpoints de mémoire, j'ai lu le code des **SDK officiels** publiés sur PyPI :
`google-genai` 3.6.1 (Google), `finnhub-python` 2.4.30, `twelvedata` 1.4.0, et `python-telegram-bot` 22.8 (dont les
docstrings reprennent la documentation de la Bot API). Les points vérifiés sont cités dans chaque phase.

## 2026-11-24 — Phase 6c : backtesting historique

| Fichier | Rôle |
|---|---|
| `backend/app/services/backtest/engine.py` | Stratégies et métriques **pures** (aucun réseau) |
| `backend/app/services/backtest/service.py` | Historique réel (moteur → Twelve Data), référence SPY, notes et limites |
| `backend/app/api/routes/backtest.py` | `POST /api/backtest` |
| `frontend/src/components/backtest/BacktestView.tsx` | Formulaire, tableau comparatif, courbe base 100, opérations, limites |
| `frontend/src/components/charts/ComparisonChart.tsx` | Graphique commun (portefeuille vs SPY, stratégie vs SPY) |

### Stratégies
| Stratégie | Règle |
|---|---|
| Acheter et conserver | Tout investir à l'ouverture du premier jour |
| Croisement de moyennes mobiles | Moyenne courte > longue → acheter ; < → vendre (tout ou rien, sans levier) |
| Investissement mensuel (DCA) | Capital versé en parts égales le premier jour de bourse de chaque mois |

### Pas de biais d'anticipation (explication)
Le biais d'anticipation consiste à utiliser, sans le vouloir, une information qu'on n'aurait pas eue à l'époque
(ex. décider avec la clôture d'un jour ET acheter à ce même cours). Ici :
1. le signal du jour t est calculé avec les clôtures **jusqu'à t inclus** (`sma(values, window, end)` n'utilise jamais
   d'indice > t) ;
2. l'ordre est exécuté à l'**ouverture de t+1** ;
3. un test « de propriété » le prouve : on remplace tout le futur à partir d'un jour donné par des prix différents,
   et les décisions **antérieures** restent strictement identiques (`test_no_look_ahead_future_changes_do_not_change_past_decisions`).

La barre de la séance en cours (provisoire) est exclue. Les moyennes mobiles disposent d'un historique de
« préchauffage » avant le début de la période, qui ne sert jamais à trader.

### Métriques
Rendement total, rendement annualisé (CAGR, non calculé pour le DCA car les versements sont étalés), pire baisse
depuis un sommet (drawdown), volatilité annualisée (écart-type journalier × √252), ratio de Sharpe avec un taux sans
risque de 0 % (indiqué), nombre d'opérations, frais, temps investi. Référence : SPY acheté et conservé sur les
**mêmes dates** (jointure par date, aucune date inventée).

### Limites affichées à l'utilisateur
Dividendes non comptés ; ajustement des fractionnements non vérifié pour le plan gratuit — une variation d'un jour
supérieure à +80 % ou inférieure à −45 % est **signalée** comme fractionnement possible (jamais corrigée en silence) ;
exécution simulée ; performances passées ≠ futures.

Vérifié dans le SDK officiel `twelvedata` : `/time_series` accepte aussi `start_date` et `end_date`. Je ne les utilise pas
encore : les périodes sont exprimées en nombre de séances (`outputsize`, déjà vérifié en réel en Phase 2b).

Tests : `tests/test_backtest.py` (10 tests, séries construites à la main).

## 2026-11-24 — Phase 7 : recherche, watchlist, secteurs

| Fichier | Rôle |
|---|---|
| `backend/app/services/market_data/finnhub.py` | `search(q)` → `/search?q=` (vérifié dans le SDK officiel `finnhub-python`) |
| `backend/app/services/market_engine/engine.py` | `light_quotes` (cotations Finnhub), `sectors`, `search`, `normalize_finnhub_quote` |
| `backend/app/services/watchlist.py` + `api/routes/watchlist.py` | Watchlist (tables existantes `watchlists` / `watchlist_items`, aucune migration), recherche, secteurs |
| `frontend/src/components/markets/` | `SearchBox` (barre du haut), `WatchlistCard`, `SectorsCard`, `MoversCard` |

### Choix liés aux quotas gratuits
- **Twelve Data** (8 crédits/min) reste réservé aux indices, graphiques, simulateur et backtests.
- **Finnhub** (60 requêtes/min) sert la recherche (cache 24 h), la watchlist (15 actifs max) et les secteurs.
  Ses cotations n'indiquent pas si le marché est ouvert : elles sont toujours présentées comme **différées**.
- **Secteurs** : les 11 ETF « Select Sector SPDR » (XLK Technologie, XLF Finance…), **toujours étiquetés ETF**,
  comme SPY pour le S&P 500.
- **Plus fortes variations** : calculées **parmi les actifs suivis** (watchlist + ETF sectoriels) et présentées comme
  telles ; pas de classement de tout le marché (aucune source gratuite vérifiée).
- **Recherche** : seules les places américaines sont proposées par défaut (symboles sans suffixe « .XX ») car les
  cotations gratuites portent surtout sur les États-Unis (`us_only=false` pour tout voir).
- **Devises et matières premières** : non affichées — disponibilité gratuite non vérifiable depuis l'environnement
  (documentation bloquée) ; rien plutôt qu'une donnée incertaine.

### À vérifier avec vos clés
`scripts/check_providers.py` contrôle maintenant aussi : les champs de `/search` (`result[].symbol`, `description`,
`type`, lus de mémoire dans la doc Finnhub, donc **à confirmer**) et la cotation d'un ETF sectoriel (XLK) par Finnhub
sur le plan gratuit. Si XLK n'est pas coté, la carte Secteurs affichera « indispo. » (jamais une valeur inventée).

## 2026-11-24 — Phase 8 : bot Telegram et synthèse vocale Gemini

### Ce qui a été vérifié (sans accès aux sites de documentation)
| Point | Source |
|---|---|
| Appel TTS : `client.aio.models.generate_content(..., config=GenerateContentConfig(response_modalities=["AUDIO"], speech_config=SpeechConfig(voice_config=VoiceConfig(prebuilt_voice_config=PrebuiltVoiceConfig(voice_name=…)))))` | SDK officiel `google-genai` 3.6.1 (README + tests) |
| Modèles cités : `gemini-3.8-flash-tts` (README), `gemini-2.5-flash-preview-tts` (tests) ; voix `Charon`, `Kore`, `Puck`, `Leda`, `Aoede` | idem — **non retenus d'office** : `scripts/check_tts.py` liste les modèles réellement accessibles avec votre clé |
| `sendVoice` accepte OGG/OPUS, **MP3** ou M4A ; en-tête `X-Telegram-Bot-Api-Secret-Token` ; secret 1–256 caractères `A-Z a-z 0-9 _ -` ; message ≤ 4096 caractères ; téléchargement ≤ 20 Mo | `python-telegram-bot` 22.8 (Bot API 10.0) |
| Gratuité de la synthèse vocale Gemini | **Non vérifiable ici** (page des tarifs bloquée). Sans facturation activée sur le projet Google, aucun coût n'est possible : une limite dépassée renvoie une erreur 429 |

### Fichiers
| Fichier | Rôle |
|---|---|
| `backend/app/services/speech/tts.py` | `GeminiSpeaker` : nettoyage du Markdown, extrait ≤ 1 200 caractères, consigne de ton (« calme, posée, professionnelle »), format audio **lu dans le type MIME** (PCM → WAV pour le web, MP3 pour Telegram via `lameenc`) |
| `backend/app/api/routes/speech.py` | `POST /api/speech/synthesize` → audio WAV (limite 4/min, 50/jour par IP) |
| `backend/app/services/telegram/bot.py` | Toute la logique du bot : `/start`, `/help`, `/market`, `/portfolio`, `/report`, questions écrites, messages vocaux (Whisper → agent → réponse écrite + vocale) |
| `backend/app/api/routes/telegram.py` | `POST /api/telegram/webhook` : vérifie le secret, répond 200 immédiatement, traite ensuite |
| `backend/scripts/telegram_polling.py` | Mode **polling** pour le développement local (doc 7) |
| `backend/scripts/telegram_set_webhook.py` | Enregistre le webhook de **production** |
| `backend/scripts/check_tts.py` | Liste les modèles TTS accessibles et crée `tts_sample_fr.wav` |
| `frontend/src/components/chat/ListenButton.tsx` | Bouton « Écouter » sous chaque réponse de l'assistant |

### Sécurité et coûts
- **Liste blanche** `TELEGRAM_ALLOWED_CHAT_IDS` : un inconnu n'obtient que son identifiant de chat (pour que vous
  puissiez l'ajouter) ; ses messages ne déclenchent **aucun** appel à l'IA.
- Limite de questions par chat (mêmes valeurs que le web) ; mise à jour en double ignorée (`update_id`).
- Les ordres **proposés** par l'IA ne peuvent pas être confirmés depuis Telegram : la confirmation explicite se fait
  dans l'application web.
- Le démarrage de l'API ne contacte jamais Telegram (initialisation au premier message).
- Réponses envoyées en texte brut : un Markdown mal formé ferait échouer l'envoi.

### Mise en route (avec vos clés, sur votre PC)
1. Créer le bot avec **@BotFather** (`/newbot`), copier le jeton dans `TELEGRAM_BOT_TOKEN`.
2. `.venv\Scripts\python scripts\telegram_polling.py`, envoyer `/start` au bot : il répond votre identifiant de chat.
3. Le mettre dans `TELEGRAM_ALLOWED_CHAT_IDS`, relancer le script, tester une question écrite puis vocale.
4. Voix : `.venv\Scripts\python scripts\check_tts.py`, choisir un modèle listé et une voix masculine posée dans la doc
   Google, les mettre dans `GEMINI_TTS_MODEL` / `GEMINI_TTS_VOICE`, relancer pour écouter `tts_sample_fr.wav`.
5. Production : après le déploiement, `scripts\telegram_set_webhook.py https://<backend>.onrender.com`.

Tests : `tests/test_telegram_voice.py` (Gemini et Telegram simulés, aucune requête réseau ; l'encodage MP3 est réel).

## 2026-11-24 — Phase 9 : rapport de 20 h, authentification, préparation du déploiement

### Rapport quotidien (doc 3 §G)
| Fichier | Rôle |
|---|---|
| `backend/app/services/reporting/daily.py` | Collecte (données réelles, provenance), synthèse IA facultative, mise en forme Markdown, stockage, envoi Telegram |
| `backend/app/api/routes/reports.py` | `POST /api/reports/cron` (public, secret `X-Finny-Cron-Secret`), `GET /api/reports`, `/latest`, `/{date}`, `POST /api/reports/generate` |
| `deploy/github-actions/daily-report.yml` | Modèle de tâche planifiée GitHub Actions (gratuit) |
| `frontend/src/components/reports/` | Page Reports (archives, lecture, « Générer maintenant ») et carte de l'Overview |

Les 8 sections demandées par le doc 3 : état général des marchés, évolution des indices, actualités importantes,
événements économiques, opportunités détectées (**observations**, pas des recommandations), risques à surveiller,
état du portefeuille virtuel, perspectives pour la prochaine séance (calendrier des résultats ; **aucune prévision
chiffrée**). En tête, une « Synthèse de Finny » rédigée par Groq **à partir des seules données collectées** ; si l'IA
est indisponible, le rapport reste complet et le dit.

Planification : GitHub Actions appelle l'API à 19:05, 20:05 et 21:05 UTC ; l'API ne génère qu'une fois par jour et
seulement s'il est au moins 20 h **à Casablanca** (fuseau `Africa/Casablanca`, changements d'heure gérés par tzdata).
Le rapport est enregistré dans `daily_reports` (table déjà prévue) puis envoyé aux chats Telegram autorisés.
La détection des mouvements utilise alors une réserve de crédits nulle (personne ne regarde le dashboard) et réessaie
une minute plus tard les symboles reportés.

### Authentification (doc 10)
| Fichier | Rôle |
|---|---|
| `backend/app/services/auth.py` | Mot de passe unique → jeton signé HMAC-SHA256 (7 jours), vérification à temps constant |
| `backend/app/api/deps.py` (`require_auth`) | Appliqué à toutes les routes privées |
| `backend/app/api/routes/auth.py` | `POST /api/auth/login` (limité : 5/min, 30/jour par IP), `GET /api/auth/status` |
| `frontend/src/components/auth/` | Écran de connexion, bouton de déconnexion ; jeton envoyé dans `Authorization: Bearer` |

Règles : la connexion est exigée dès que `FINNY_ACCESS_PASSWORD` est configuré. **Décision du 2026-11-24 (après la
mise en production) : authentification facultative pour l'instant** — sans mot de passe, l'API reste ouverte, y compris
en production (avertissement dans les journaux au démarrage). Version précédente : API fermée (503) en production sans
mot de passe ; abandonnée pour ne pas bloquer le site en ligne avant la configuration. Routes publiques : `/health`, connexion,
webhook Telegram (secret propre), déclenchement du rapport (secret propre). Pas de cookie (domaines différents
Vercel/Render) ; déconnexion = oubli du jeton ; changer `FINNY_SECRET_KEY` invalide toutes les sessions.

### Sécurité des journaux
Le masquage des secrets dans les journaux couvre désormais **tous** les champs secrets de la configuration
automatiquement (avant : liste fixe) et le jeton Telegram présent dans les URL de la Bot API (`/bot<id>:<jeton>/`).

### Déploiement
Guide pas à pas : `docs/DEPLOIEMENT.md` (Render, Vercel, Neon, Telegram, GitHub Actions). Je n'ai accès à aucun de ces
comptes depuis l'environnement de développement : la mise en ligne reste à faire par vous.

### Vérifications
- 219 tests backend (233 avec PostgreSQL local), lint et types du frontend OK, build Next.js OK.
- Parcours vérifié dans le navigateur avec un backend de test en mode production : écran de connexion, mot de passe
  refusé, connexion, génération d'un rapport, lecture, bouton de déconnexion.


## 2026-11-24 — Vérification en production (après migration annoncée)

Vérifié depuis l'environnement cloud (hôtes Render et Vercel autorisés pour cette session) :

| Élément | Résultat |
|---|---|
| `/health` | OK — production, base, Twelve Data, Finnhub, FRED, Groq, Telegram configurés ; voix Gemini non configurée |
| Site Vercel | Nouvelle version en ligne |
| Indices, historique, actualités, FRED, recherche, secteurs, calendrier des résultats | OK, **données réelles** (ex. SPY 719,25 $, séance en cours, « différé ») |
| Agent Groq (`/api/chat`) | OK (`openai/gpt-oss-120b`) |
| Backtest AAPL 1 an | OK : +31,03 % contre +10,07 % pour SPY |
| Portefeuilles (liste), rapports (liste), watchlist | OK |
| `/api/alerts`, valorisation du portefeuille | **Erreur 500** — les deux routes qui dépendent des migrations `5c1a7e2b9d40` et `6a3d1f0c7b21` : la base utilisée par Render ne semble pas migrée |
| Détection des mouvements | Toujours « reportée » : **défaut de conception corrigé** (ci-dessous) |

### Corrections (branche de travail ; mise en production à valider)
1. **Réserve de crédits** : avec l'Overview ouverte, les indices consomment 3 crédits par minute ; il restait exactement
   4 crédits, soit la réserve : la détection n'avançait jamais. Réserve ramenée à 3 : environ un symbole analysé par
   minute, puis tout est en cache pendant 1 h.
2. **Alertes** vérifiées avec les cotations **Finnhub** (aucun crédit Twelve Data) : plus de concurrence avec
   l'affichage ; 10 symboles au lieu de 3 ; vérification toutes les 5 min.
3. **Diagnostic** : `/health` indique `database_schema` = version Alembic en base, version attendue par le code et
   `up_to_date` (mis en cache 10 min pour ne pas réveiller Neon à chaque appel).

### Migration : piste la plus probable
Si `alembic upgrade head` a été lancé depuis une copie locale **pas encore mise à jour** (sans `git pull`), Alembic ne
connaît pas les nouvelles migrations et ne fait rien. Vérifier : `git pull`, puis `.venv\Scripts\alembic current`
doit afficher `6a3d1f0c7b21 (head)` ; sinon `.venv\Scripts\alembic upgrade head`. Vérifier aussi que `DATABASE_URL`
du `.env` local est la même base (même branche Neon) que celle de Render.

## 2026-11-27 — Financial Learning : parcours de cours du débutant à l'avancé

Demande : des cours déjà disponibles sur les différents chapitres de la bourse, très accessibles.

| Fichier | Rôle |
|---|---|
| `frontend/content/learning/*.md` | **15 chapitres** rédigés en Markdown (faciles à relire et à modifier) |
| `frontend/src/lib/learning.ts` | Index : niveau, titre, durée, résumé, quiz (3 questions avec explications), questions suggérées à Finny |
| `frontend/src/app/learning/page.tsx` | Catalogue par niveau + progression, puis l'assistant |
| `frontend/src/app/learning/[slug]/page.tsx` | Page de chapitre, générée au build (15 pages statiques) |
| `frontend/src/components/learning/` | Catalogue, quiz interactif, progression (mémorisée dans le navigateur) |
| `frontend/src/app/not-found.tsx` | Page « introuvable » en français pour tout le site |

### Le parcours (thèmes du doc 3 §F)
- **Débutant** : la bourse ; les actions ; les indices et les ETF ; les obligations ; les dividendes ; lire une cotation et
  passer un ordre.
- **Intermédiaire** : rendement et risque ; indicateurs économiques ; analyse fondamentale ; lire l'actualité avec recul ;
  stratégies de base.
- **Avancé** : analyse technique ; gestion des risques ; mesurer une performance (et les biais des backtests) ;
  psychologie de l'investisseur.

Chaque chapitre suit le même plan : l'essentiel en une phrase, une image de la vie courante, un **exemple aux chiffres
fictifs** (toujours signalé), les mots à retenir, les pièges à éviter, « Pratiquer avec Finny » (renvoi vers le
simulateur, le backtesting, les indicateurs…), puis un quiz et des questions suggérées à l'assistant.

### Règles de rédaction
- Contenu **pédagogique général** : aucun cours de bourse ni chiffre de marché réel ; les exemples sont fictifs et
  arrondis ; les calculs des exemples et des quiz ont été revérifiés.
- Prudence sur les affirmations : « cause possible », « souvent », « pas systématiquement » (ex. courbe des taux
  inversée) ; aucune promesse de rendement ; pas de conseil fiscal.
- Les limites de Finny sont rappelées là où elles comptent (cours différés, ETF au lieu des indices, dividendes non
  inclus dans le simulateur et le backtesting).

### Points techniques
- Next.js 16 en mode `cacheComponents` : `dynamicParams` est refusé, et lire un fichier pendant la génération est
  considéré comme une donnée non mise en cache. Solution trouvée dans la documentation locale de Next.js :
  directive `"use cache"` sur la fonction qui lit le chapitre. Une adresse inconnue affiche la page « introuvable ».
- Progression : `localStorage` du navigateur (simple confort ; rien n'est envoyé au serveur).

Vérifié : lint, types, build (15 pages de chapitre générées), parcours dans le navigateur (quiz, progression,
navigation entre chapitres, mobile 390 px sans défilement horizontal).

## 2026-12-09 — Présentation du dépôt (README)

Demande : rendre le projet présentable sur le profil GitHub (dépôt épinglé).

| Fichier | Changement |
|---|---|
| `README.md` | Réécrit : principe en trois niveaux (IA → Risk Engine → Solana), diagrammes d'architecture, tableau des modules, démarrage rapide, index de la documentation, sécurité |
| `frontend/README.md` | Remplace le texte par défaut de `create-next-app` par une description du frontend (pages, organisation, commandes, déploiement) |
| `docs/ETAT_DU_PROJET.md` | Le dépôt est indiqué comme **public** (il l'est sur GitHub) |

### Choix
- Les chiffres cités viennent du dépôt et ont été vérifiés : **351 tests backend réussis, 13 ignorés** (ceux qui
  demandent Neon), relancés le 2026-12-09 ; adresse du programme Devnet reprise de `docs/04_solana_backend.md`.
- **Pas de lien vers le site en ligne dans le README** : `DEPLOIEMENT.md` §2 bis demande d'activer
  `FINNY_ACCESS_PASSWORD` avant de partager l'adresse (sinon l'API, l'agent Groq et les envois Solana sont ouverts
  à tous). Une fois l'authentification activée, on pourra ajouter un lien « Démo ».
- Aucun code modifié.
