# Erreurs rencontrées et propositions d'amélioration

## Erreurs / anomalies

| Date | Problème | Explication | Solution |
|---|---|---|---|
| 2026-11-21 | Fichiers de spécifications vides à la première lecture | Les fichiers n'étaient pas encore enregistrés sur le disque | Relus après enregistrement |
| 2026-11-21 | `.env` : espaces autour de `=` | Format non standard, mal lu par certains outils (Docker, Render, shell) | Écrire `CLE=valeur` sans espaces |
| 2026-11-21 | `.env` : `FINHUB_API_KEY` | Faute de frappe (Finnhub prend deux « n ») | Renommer en `FINNHUB_API_KEY` |
| 2026-11-21 | `.env` : pas de `DATABASE_URL` | Neon pas encore configuré | Créer un projet Neon et ajouter l'URL de connexion |

## Améliorations proposées

- Utiliser `uv` pour créer un venv Python 3.12 dédié au backend (plusieurs Python sont installés sur la machine).
- Trancher les contradictions C1 à C4 de `docs/01_audit_et_plan.md` avant les phases 6–7.

## Phase 2a — 2026-11-21

| Problème | Explication | Solution |
|---|---|---|
| `uv` : `invalid peer certificate: UnknownIssuer` | Un antivirus/proxy intercepte HTTPS ; uv n'utilisait pas les certificats Windows | Option `--system-certs` |
| `Espace insuffisant sur le disque (os error 112)` | **C: plein (81 Mo libres sur 119 Go)** | Python 3.13 déjà installé utilisé ; caches `uv`/`npm` déplacés vers `D:\dev-cache` |
| `pyenv: No global/local python version` | La commande `python` du terminal pointe vers pyenv non configuré | Toujours utiliser `backend\.venv\Scripts\python` |
| Render CLI : `no workspace set` | Première utilisation du CLI | `render workspace set <id>` |
| Render CLI ne modifie pas les variables d'environnement | Limite du CLI v2.31 | Origine CORS (non secrète) mise par défaut dans `config.py` ; variables secrètes via le dashboard Render |

### Améliorations proposées
- **Libérer de l'espace sur C:** (prioritaire) : nettoyage de disque Windows, vider `%TEMP%`, désinstaller des programmes inutiles.
- Connecter le projet Vercel au dépôt GitHub (Root Directory = `frontend`) pour un déploiement automatique à chaque push, comme sur Render.
- Avertissement Starlette « httpx deprecated » dans les tests : sans impact, à suivre lors des mises à jour.
| `next build` local : `exit code 134` (mémoire) | Il reste < 1 Go de **mémoire virtuelle** : le fichier d'échange `C:\pagefile.sys` ne peut pas grandir car C: est plein | Build vérifié sur Vercel (déploiement preview) ; `tsc --noEmit` et `npm run lint` restent faisables en local |
| Heredocs bash longs mal interprétés | Apostrophes françaises dans du texte entre `'…'` | Fichiers écrits avec l'outil d'écriture, pas via le shell |

- **Libérer C:** réglerait aussi le problème de mémoire (le fichier d'échange pourra grandir).

## Phase 2b — 2026-11-22

| Problème | Explication | Solution |
|---|---|---|
| Python : `CERTIFICATE_VERIFY_FAILED` vers les 3 API | **Avast Web/Mail Shield** remplace les certificats HTTPS par les siens (`issuer=Avast Web/Mail Shield Root`) ; Windows lui fait confiance, Python non | Bibliothèque officielle `truststore` : Python utilise les certificats de Windows (sans désactiver la sécurité SSL) |
| `sed -i` sur le dossier temporaire : « Invalid cross-device link » | `sed` de Git Bash ne peut pas renommer entre C: et D: | Modifier les fichiers avec l'outil d'édition |
| C: presque plein | — | Caches redirigés de façon permanente : `UV_CACHE_DIR`, `UV_PYTHON_INSTALL_DIR`, `UV_TOOL_DIR`, `PIP_CACHE_DIR` → `D:\dev-cache\…` (npm était déjà sur `D:\npm-cache`) |

### Améliorations proposées
- Le cache est en mémoire : il est perdu à chaque redémarrage/endormissement de Render. Suffisant
  pour l'instant ; on pourra le mettre en base (Neon) en Phase 2c/3 si besoin.
- 800 crédits/jour Twelve Data : il faudra regrouper les symboles (`/quote?symbol=AAPL,MSFT` compte
  1 crédit par symbole) et privilégier Finnhub pour les cotations simples (60/min).

## Phase 2c — 2026-11-23

| Problème | Explication | Solution |
|---|---|---|
| `DLL load failed … Une stratégie de contrôle d'application a bloqué ce fichier` (SQLAlchemy, psycopg) | **Smart App Control** de Windows 11 est activé et bloque les DLL récentes non signées | SQLAlchemy en mode 100 % Python (`DISABLE_SQLALCHEMY_CEXT_RUNTIME=1`, posé dans `app/__init__.py`, Windows seulement) ; pilote **pg8000** (100 % Python) au lieu de psycopg |
| pg8000 ne comprend pas `?sslmode=require&channel_binding=require` | Paramètres propres à libpq | Retirés par `build_url()` ; TLS imposé et certificat vérifié via `ssl_context` (truststore) |
| `pg_stat_ssl` indique `ssl = false` | L'URL passe par le **pooler** Neon : la vue décrit le lien pooler → base, pas notre connexion | Vérifié au niveau du socket : TLS 1.3 |
| Tests : `ProgrammingError` au lieu d'`IntegrityError` | pg8000 range toutes les erreurs serveur dans la même classe | Les tests vérifient le code SQLSTATE `23514` (violation de contrainte CHECK) |
| Session interrompue pendant une commande longue | — | Commandes découpées et bornées par `timeout` |

### Améliorations proposées
- Ajouter `DATABASE_URL` sur Render (dashboard → Environment) quand l'API utilisera la base (Phase 3).
- Smart App Control : le désactiver est **irréversible** sans réinstaller Windows ; on garde donc les solutions 100 % Python.
- Neon gratuit : 0,5 Go. Les barres `market_data` intraday grossissent vite → ne stocker que le journalier au départ.

## Phase 3 — 2026-11-23

| Problème | Explication | Solution |
|---|---|---|
| **Clé Finnhub écrite dans un log local** | `httpx` journalise l'URL complète au niveau INFO ; les fournisseurs attendent la clé dans l'URL | Journaux `httpx`/`httpcore` limités à WARNING + filtre qui masque `token=`, `apikey=`, `api_key=` et les valeurs des secrets (`app/logging_utils.py`, testé même en forçant le niveau DEBUG). Log local supprimé. Ce code n'avait pas encore été déployé sur Render. |
| Actualités vides pendant 5 min | Finnhub a renvoyé ponctuellement `[]`, mis en cache | Une réponse vide n'est plus mise en cache pour les actualités |
| Heures intraday décalées (aurait été +5 h) | Twelve Data donne l'heure de la place sans fuseau | Conversion via `meta.exchange_timezone` (testé : 9h30 New York = 14h30 UTC) |

### Recommandation
- **Régénérer la clé Finnhub** (finnhub.io → Dashboard → API key), puis mettre à jour `.env` et la variable
  `FINNHUB_API_KEY` sur Render : elle est apparue dans un journal local et dans la sortie de l'assistant.

## Phase 4 — 2026-11-23

| Problème | Explication | Solution |
|---|---|---|
| curl_cffi : `unable to get local issuer certificate` | curl_cffi a son propre magasin de certificats (Avast intercepte le HTTPS) | `certs.py` : fichier = certifi + autorités du magasin Windows, via `CURL_CA_BUNDLE` (vérification TLS conservée) |
| …le correctif était ignoré | **L'installateur de PostgreSQL 18 a défini `CURL_CA_BUNDLE` pour toute la machine** (`C:\Program Files\PostgreSQL\18\ssl\certs\ca-bundle.crt`, sans Avast) | Remplacée pour le processus du serveur uniquement ; la configuration système n'est pas modifiée |
| Markdown : `ModuleNotFoundError` | `markdownify` est dans l'extra `scrapling[rag]`, pas `[fetchers]` | Ajouté à `requirements.txt` |
| Liste des domaines « collée » (`apple.commicrosoft.com…`) | MCP renvoie une liste en un bloc de texte par élément | `parse_tool_result` + test de régression |
| Erreur de collecte pytest ponctuelle (`tests/test_db.py`) | Non reproduite sur 3 exécutions | À surveiller |
| C: retombé à 194 Mo | **Windows Update** : 2,34 Go dans `C:\Windows\SoftwareDistribution\Download` (nos caches sont sur D:) | Laisser Windows terminer ses mises à jour puis « Nettoyage de disque → Nettoyage des mises à jour Windows » |

### Améliorations proposées
- Ajouter un domaine à `allowed_domains.txt` = décision humaine après lecture de ses conditions d'utilisation.
- Phase 9 : installer le serveur sur Render (même service, second interpréteur) ou en service séparé (HTTP + jeton).

## Phase 5a — 2026-11-23

| Problème | Explication | Solution |
|---|---|---|
| `.env.example` annonçait `GROQ_LLM_MODEL`, le code lisait `GROQ_MODEL` | Un modèle réglé dans `.env` aurait été ignoré sans message | Les deux noms sont acceptés (`AliasChoices`) |
| Test d'heure du Maroc faux | J'avais supposé UTC+1 toute l'année ; **tzdata 2026.6 indique UTC+0 depuis fin 2026** | Le test calcule l'heure attendue avec tzdata au lieu d'une valeur codée en dur |
| Détection de langue ratée sur « Qu'est-ce qu'un ETF ? » | Les élisions françaises n'étaient pas découpées | Découpage sur apostrophes/traits d'union + particules (qu', l', c'…) |
| Voir le tableau « Ce que les essais réels ont révélé » dans JOURNAL.md | — | — |

### Améliorations proposées
- Ajouter **`GROQ_API_KEY` sur Render** (dashboard → finny-api → Environment) : sans elle, `/api/chat` répond 503 en production.
- Plus tard : enregistrer les analyses dans la table `analyses` (faits / hypothèses / prévisions séparés).
- Authentification (Phase 9) : la limite par IP n'est qu'une protection provisoire du quota.

## Phase 5b — 2026-11-23

| Problème | Explication | Solution |
|---|---|---|
| Build Next.js local : « Fatal process out of memory » | **C: à 90 Mo libres**, mémoire virtuelle à 632 Mo : le fichier d'échange ne peut pas grandir | Build effectué par Vercel ; `tsc` et `lint` passent en local |
| « Finny » transcrit « Fini » | Voix de synthèse qui prononce « fi-ni » | Vocabulaire passé à Whisper ; texte toujours relu avant envoi |

### ⚠️ Prioritaire
Libérer de l'espace sur C: (au moins 10 Go) : Paramètres → Système → Stockage → Fichiers temporaires,
puis « Nettoyage de disque » → « Nettoyer les fichiers système » (mises à jour Windows : 2,3 Go).

## Phase 5c — 2026-11-24

| Problème | Explication | Solution |
|---|---|---|
| Overview : « Quota atteint » sur les indices après l'ajout de la détection | Le limiteur comptait les **appels** et non les **crédits** Twelve Data (cotation groupée de 3 symboles = 3 crédits) ; la détection consommait le quota restant | Limiteur en crédits + réserve de 4 crédits pour l'affichage ; analyses reportées (`deferred`) puis réessayées automatiquement |
| « Aucun mouvement inhabituel sur 5 actifs » alors qu'aucun n'avait été analysé | La vue compacte ne distinguait pas « analysé sans signal » de « pas encore analysé » | Le message ne cite que les actifs réellement analysés ; les autres sont listés « pas encore analysés » |
| Report affiché en rouge comme une erreur | Un report volontaire n'est pas une panne | Champ `deferred` côté API, affichage neutre « En attente » |
| Formulaire d'alerte qui débordait de la carte | Champs avec une largeur minimale intrinsèque dans une colonne étroite | Grille 2 colonnes, `w-full min-w-0` |
| Tests d'alertes : `NOT NULL constraint failed: market_alerts.id` (SQLite) | SQLite n'auto-incrémente que `INTEGER`, pas `BIGINT` | `BigInteger().with_variant(Integer, "sqlite")` sur cette table : PostgreSQL reste en `BIGINT` (vérifié : aucune différence modèles ↔ base) |

### Améliorations proposées
- **Quota journalier Twelve Data (800 crédits/jour) non suivi** : le limiteur ne gère que la minute. Les cartes
  d'indices de l'Overview rafraîchies toutes les 60 s coûtent 3 crédits/min tant que la page est ouverte
  (≈ 180/h) : une page laissée ouverte une demi-journée peut épuiser le quota du jour. Pistes : rafraîchir les
  indices toutes les 5 min marché fermé, ou ajouter un compteur journalier côté backend.
- Vérifier les alertes **côté serveur** (tâche planifiée) plutôt que depuis le navigateur ; à faire avec Telegram
  (Phase 8). Render gratuit s'endort : prévoir un service de réveil gratuit ou un cron externe.
- Relier une alerte aux **actualités** de l'entreprise au moment du déclenchement (contexte pour l'Analyste IA).
- Les seuils de détection (3 %, z 2,5, ×1,8) pourraient devenir réglables dans Settings.

## Phase 6a — 2026-11-24

| Problème | Explication | Solution |
|---|---|---|
| `CHECK constraint failed: executed_has_price` pendant une exécution | Une requête (recherche de la source du prix) a déclenché l'**autoflush** de SQLAlchemy alors que l'ordre était déjà « exécuté » mais pas encore horodaté. La contrainte de la base a attrapé ce bug | Requêtes faites AVANT de modifier l'ordre, puis tous les champs remplis ensemble |
| Symbole inconnu : 404 au lieu de 422 | Pour un seul symbole, Twelve Data renvoie une erreur globale | Convertie en erreur de saisie (422) au moment de l'ordre |
| SPY payé deux fois (Overview + portefeuille) | Cache par requête groupée et non par symbole | Cache par symbole |
| Graphique : lignes invisibles en local | Le serveur `next dev` servait un **CSS périmé** (cache Turbopack) alors que le build de production était correct | Supprimer `frontend/.next/dev` puis relancer `npm run dev` |
| Tests PostgreSQL en échec après les captures | Les données de démonstration restaient dans la base de test locale | Base de test vidée ; ces tests supposent une base **vide et migrée** |
| ESLint `set-state-in-effect` | React 19 déconseille un `setState` synchrone dans un effet | État dérivé au lieu d'être réinitialisé ; mises à jour après `await` |

### Améliorations proposées
- **Simulation assistée par l'IA** (doc 12) : l'agent propose un ordre (outil en lecture seule), l'utilisateur le
  **confirme** explicitement dans l'interface ; l'ordre est enregistré avec `decided_by = ai` et la justification.
  Prévu en Phase 6b.
- Ordres en attente vérifiés **côté serveur** (tâche planifiée) plutôt qu'à l'ouverture de la page.
- Date d'expiration des ordres limite (aujourd'hui : valables jusqu'à annulation).
- Dividendes et fractionnements d'actions non gérés (positions et comparaison au S&P 500).

## Phases 6b, 6c et 7 — 2026-11-24

| Problème | Explication | Solution |
|---|---|---|
| Documentations Google, Telegram, Twelve Data et Finnhub inaccessibles | Le réseau de l'environnement cloud bloque ces domaines (`getaddrinfo ENOTFOUND`) | Lecture des **SDK officiels** sur PyPI (`google-genai`, `finnhub-python`, `twelvedata`, `python-telegram-bot`) ; ce qui n'a pas pu être vérifié est contrôlé par les scripts `check_*.py` avec vos clés |
| Watchlist : erreur 500 pendant la vérification visuelle | Le PostgreSQL **local** de test s'était arrêté (redémarrage du conteneur) | Redémarré ; sans rapport avec le code |
| Badge « Phase — » affiché sur une carte vide | `EmptyState` affichait toujours un badge | Badge masqué quand la phase vaut « — » |

### Améliorations proposées
- Autoriser les domaines de documentation (`ai.google.dev`, `core.telegram.org`, `twelvedata.com`, `finnhub.io`) dans
  les réglages réseau de l'environnement cloud, pour vérifier directement la documentation.
- Backtesting : utiliser `start_date` / `end_date` (vérifiés dans le SDK officiel Twelve Data) pour des dates libres.
- Watchlist : cliquer un actif pour l'afficher dans le graphique.

## Phases 8 et 9 — 2026-11-24

| Problème | Explication | Solution |
|---|---|---|
| Réglages figés au démarrage | `build_state(state, s=settings)` lisait la configuration à l'import | Lecture à l'appel (découvert par un test du webhook) |
| Nouveaux secrets non masqués dans les journaux | Liste fixe de secrets ; le jeton Telegram est dans le chemin des URL | Masquage automatique de tous les `SecretStr` + motif `/bot<id>:<jeton>/` (testé) |
| `authFetch` s'appelait lui-même | Remplacement automatique trop large dans `api.ts` | Corrigé avant tout test ; relu ligne par ligne |
| Écran de connexion absent pendant la vérification visuelle | Serveur `next dev` sur un cache périmé (même cause qu'en Phase 6a) | `.next/dev` et `.next/cache` supprimés, serveur relancé |
| Next.js 16 : « segment dropped from rendering » | Le garde d'authentification ne rendait rien pendant la vérification | La page reste rendue mais masquée, et elle est remontée après connexion |
| Double point dans les messages d'erreur du rapport | Le message du fournisseur finit déjà par un point | Point final retiré avant insertion |

### Améliorations proposées
- Confirmer avec vos clés : modèle et voix Gemini (`scripts/check_tts.py`), champs de `/search` et cotation des ETF
  sectoriels Finnhub (`scripts/check_providers.py`).
- Compteur de crédits Twelve Data **journalier** (800/jour) côté backend.
- Vérification des alertes et des ordres en attente côté serveur (même planificateur que le rapport).
- Authentification multi-utilisateur si l'application devait être partagée (aujourd'hui : un seul utilisateur).
- ⚠️ **Activer l'authentification** (`FINNY_ACCESS_PASSWORD`, `FINNY_SECRET_KEY`) avant de diffuser l'adresse du site :
  tant qu'elle est désactivée, n'importe qui connaissant l'URL peut utiliser l'assistant (quota Groq), lire et modifier
  le portefeuille virtuel, les alertes et la watchlist. Seules les limites par adresse IP protègent les quotas.
