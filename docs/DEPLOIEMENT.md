# Déploiement de Finny (Phase 9)

Tout reste sur des **plans gratuits** : Render (API), Vercel (site), Neon (base), GitHub Actions (planification),
Telegram (bot). Je n'ai **pas** accès à vos comptes : les étapes ci-dessous sont à faire par vous, dans l'ordre.

## 0. Avant de commencer
- Fusionner la branche de travail dans `main` (Render redéploie automatiquement à chaque push sur `main`).
- Authentification **facultative pour l'instant** (décision du 2026-11-24) : sans `FINNY_ACCESS_PASSWORD`, l'API et
  le site restent **ouverts** (un avertissement apparaît dans les journaux Render). À activer avant de diffuser
  l'adresse du site : voir l'étape 2 bis.

## 1. Base Neon : appliquer les migrations
Depuis votre PC (le `.env` contient `DATABASE_URL`) :
```powershell
cd backend
.venv\Scripts\alembic upgrade head
```
Migrations ajoutées : `5c1a7e2b9d40` (alertes) puis `6a3d1f0c7b21` (simulateur).

## 2. Backend sur Render (service existant `finny-api`)
Dashboard Render → service → **Settings** :

| Réglage | Valeur |
|---|---|
| Root Directory | `backend` |
| Build Command | `pip install -r requirements.txt && alembic upgrade head` |
| Start Command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Version Python | fichier `backend/.python-version` (3.13) |

Le `alembic upgrade head` du build applique automatiquement les futures migrations (sans effet s'il n'y en a pas).

**Environment** (onglet *Environment*, jamais dans le code) :

| Variable | Valeur |
|---|---|
| `APP_ENV` | `production` |
| `TWELVEDATA_API_KEY`, `FINNHUB_API_KEY`, `FRED_API_KEY` | clés des fournisseurs (Finnhub : **régénérée**, voir ETAT_DU_PROJET) |
| `DATABASE_URL` | URL Neon |
| `GROQ_API_KEY` | clé Groq (chat, Whisper, rédaction du rapport) |
| `GEMINI_API_KEY`, `GEMINI_TTS_MODEL`, `GEMINI_TTS_VOICE` | après vérification avec `scripts/check_tts.py` |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, `TELEGRAM_ALLOWED_CHAT_IDS` | voir étape 4 |
| `REPORTS_CRON_SECRET` | 32+ caractères aléatoires : `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `FRONTEND_ORIGINS` | facultatif : déjà `http://localhost:3000,https://finny-alpha.vercel.app` par défaut |

Vérification : `https://<backend>.onrender.com/health` doit répondre `{"status": "ok", …}` avec la liste des services
configurés.

## 2 bis. Activer l'authentification (plus tard, avant de partager l'adresse du site)
Ajouter sur Render (Environment) :

| Variable | Valeur |
|---|---|
| `FINNY_ACCESS_PASSWORD` | votre mot de passe (long) |
| `FINNY_SECRET_KEY` | 48 caractères aléatoires : `python -c "import secrets; print(secrets.token_urlsafe(48))"` |

Aucun changement de code : après le redémarrage, `/api/market/overview` répond **401** sans connexion et le site
affiche l'écran **Connexion à Finny**.

## 3. Frontend sur Vercel
Variable `NEXT_PUBLIC_API_URL` = URL Render (déjà en place). Puis :
```powershell
cd frontend
vercel deploy --prod
```
(ou, mieux, relier le projet Vercel au dépôt GitHub avec Root Directory = `frontend`). Ouvrir le site : sans
authentification activée, le dashboard s'affiche directement ; une fois l'étape 2 bis faite, l'écran
**Connexion à Finny** apparaît.

## 4. Bot Telegram
1. Telegram → **@BotFather** → `/newbot` → copier le jeton dans `TELEGRAM_BOT_TOKEN` (Render et `.env` local).
2. Choisir `TELEGRAM_WEBHOOK_SECRET` : 1 à 256 caractères parmi `A-Z a-z 0-9 _ -`.
3. En local : `.venv\Scripts\python scripts\telegram_polling.py`, envoyer `/start` au bot → il répond votre
   **identifiant de chat** → le mettre dans `TELEGRAM_ALLOWED_CHAT_IDS` (Render et `.env`). Arrêter le script.
4. Enregistrer le webhook de production (une fois, après le déploiement Render) :
   ```powershell
   .venv\Scripts\python scripts\telegram_set_webhook.py https://<backend>.onrender.com
   ```
   ⚠️ Relancer `telegram_polling.py` en local **supprime** ce webhook : refaire l'étape 4 ensuite.
5. Tester `/market`, `/portfolio`, `/report`, une question écrite et un message vocal.

## 5. Rapport de 20 h (GitHub Actions)
1. Copier le modèle dans le dossier des workflows :
   ```powershell
   mkdir .github\workflows
   copy deploy\github-actions\daily-report.yml .github\workflows\daily-report.yml
   git add .github/workflows/daily-report.yml
   git commit -m "ci: planification du rapport quotidien"
   git push
   ```
2. GitHub → dépôt → **Settings → Secrets and variables → Actions** → créer `FINNY_API_URL` (URL Render, sans `/` final)
   et `FINNY_REPORTS_CRON_SECRET` (= `REPORTS_CRON_SECRET` de Render).
3. Onglet **Actions** → « Rapport quotidien Finny » → **Run workflow** pour tester : avant 20 h au Maroc la réponse est
   `skipped` (normal) ; pour un essai immédiat, utiliser le bouton **Générer maintenant** de la page Reports.

Pourquoi trois horaires (19:05, 20:05, 21:05 UTC) ? GitHub planifie en UTC alors que l'heure du Maroc varie
(UTC+0 / UTC+1). Le backend vérifie l'heure **locale** (`Africa/Casablanca`, tzdata) et ne génère qu'un rapport par
jour : les appels en trop répondent `skipped`. Les tâches planifiées GitHub peuvent avoir quelques minutes de retard.

## 6. Ce qui reste volontairement désactivé en production
- **Serveur MCP Scrapling** : non installé sur Render (mémoire et temps de build du plan gratuit). Les outils
  « page officielle » répondent « non configuré » ; l'agent fonctionne sans.

## 7. Vérification finale (liste)
- [ ] `/health` OK
- [ ] Overview avec indices, mouvements, portefeuille
- [ ] (plus tard) authentification activée : routes privées en 401 sans connexion, connexion sur le site
- [ ] Un ordre virtuel au marché **pendant la séance** de Wall Street (14 h 30 – 21 h au Maroc en ce moment)
- [ ] Un backtest, une recherche + ajout à la watchlist
- [ ] Telegram : `/start`, `/market`, message vocal, réponse vocale
- [ ] Rapport : bouton « Générer maintenant », puis réception sur Telegram
