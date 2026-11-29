# Finny Guard : de FastAPI à Solana Devnet (2026-11-29)

## Ce qui se passe
1. L'utilisateur demande une vérification, puis **confirme** (deux clics).
2. Le Risk Engine Python donne un avis préliminaire. Un `REJECTED` reste envoyable, pour enregistrer le refus.
3. Une ligne `guard_decisions` est écrite en base **avant** l'envoi, puis la transaction est signée et envoyée.
4. Le programme Rust recalcule la décision. Finny **relit le compte** sur la chaîne et affiche ce résultat.

`python_status` et `chain_status` sont deux champs séparés, jamais recopiés l'un dans l'autre.

## Fichiers
| Fichier | Rôle |
|---|---|
| `backend/app/services/solana/risk_guard.py` | Adresses (PDA), instructions, lecture des comptes |
| `backend/app/services/solana/client.py` | RPC Solana : signature, envoi, confirmation, relecture |
| `backend/app/services/guard/decisions.py` | Enregistrement et reprise d'une décision en attente |
| `backend/app/api/routes/guard.py` | `GET /chain`, `GET` et `POST /decisions`, `POST /decisions/{id}/refresh` |
| `backend/alembic/versions/2026_11_29_0600-7b4e9c1d2a35_guard_decisions.py` | Table `guard_decisions` (appliquée sur Neon) |
| `backend/scripts/guard_solana.py` | Diagnostic, et création de la politique avec `--init` |
| `backend/tests/test_guard_solana.py` | Tests avec un faux RPC |
| `frontend/src/components/guard/` | `ChainSubmit`, `RecordedCard`, `RecordedDecisions` |

## Choix techniques
- **`solders` + `httpx`** : `solders` signe et calcule les adresses, `httpx` (déjà là) parle au RPC. Pas d'`anchorpy`.
- **Devnet vérifié** : l'empreinte du premier bloc (`getGenesisHash`) est contrôlée avant tout envoi. Un RPC Mainnet est refusé.
- **Pas de double envoi** : `request_id` unique par demande. Un renvoi après coupure retrouve la même ligne.
- **Trois états** : `pending` (résultat inconnu), `confirmed` (relu sur la chaîne), `failed`. Un délai dépassé n'est pas un
  échec : « Relire le résultat » tranche, sans jamais renvoyer la transaction.
- **Signature et lien Explorer affichés seulement si confirmés** : une signature calculée n'est pas une preuve.
- **Limite d'envois** par adresse IP : chaque décision coûte des SOL de test à l'autorité.
- Allocations impossibles à coder (actif inconnu, valeur non entière, vide, plus de 20 lignes) : refus 422 avant l'envoi.

## Erreurs rencontrées
| Erreur | Solution |
|---|---|
| `uv` : certificat inconnu (Avast) | Option `--system-certs` |
| Crainte que Smart App Control bloque `solders` (audit, B5) | Testé : `solders` 0.29.0 fonctionne sur ce PC |
| `.venv\Scripts\alembic` : accès refusé | `.venv\Scripts\python -m alembic` |

## Vérifié
- 352 tests backend (hors `test_db.py` et `test_repository.py`, qui utilisent Neon), types, lint et build du frontend.
- Programme `4GgmfZyJiZEsjX3RJ1udKsLbZvEyP68nkLNKU7FJyT38` déployé sur Devnet, politique créée (30 %, version 1).
- Deux vraies transactions, envoyées depuis le PC : allocation conforme APPROVED, allocation à 40 % REJECTED.
- Migration appliquée sur Neon ; `/health` et `/api/guard/chain` répondent sur Render.

## Nom et accueil (2026-11-29)
- Le produit s'appelle **Finny Guard** ; l'assistant IA garde le nom **Finny** ; la page `/guard` s'appelle **Risk Guard**
  (pour ne pas porter le nom du produit). Les identifiants techniques (`finny-theme`, API) ne changent pas.
- Accueil (`frontend/src/app/page.tsx`) : présentation, 4 étapes, deux dernières décisions lues dans l'API. Le reste est conservé.

## Limites et améliorations
- Une seule autorité signe pour tous les utilisateurs (MVP). Plus tard : le portefeuille de l'utilisateur.
- Sans `FINNY_ACCESS_PASSWORD`, n'importe qui peut envoyer des décisions (dans la limite par IP) et lire la liste.
- Le RPC public de Devnet est limité en débit ; un RPC gratuit dédié est possible via `SOLANA_RPC_URL`.
- Garder la politique à 30 % : si elle change on-chain, le contrôle Python (3 000 bps) peut diverger, ce qui sera visible.

## Commandes (PowerShell)
```powershell
cd D:\projects\finny\backend
uv pip install --system-certs --python .venv\Scripts\python.exe -r requirements.txt
.venv\Scripts\python -m alembic upgrade head        # modifie Neon : table guard_decisions (et migrations en retard)
.venv\Scripts\python scripts\guard_solana.py         # diagnostic
.venv\Scripts\python scripts\guard_solana.py --init  # après le déploiement, une seule fois
```

## Déploiement (Devnet)
- Identifiant du programme : `4GgmfZyJiZEsjX3RJ1udKsLbZvEyP68nkLNKU7FJyT38`. La clé de l'ancien (`55Z4…`) étant introuvable,
  une nouvelle a été générée dans `D:\solana-keys\risk_guard-keypair.json`, **hors du dépôt**.
- Autorité : `9DipNs1Dd2LfcBoA5xNod6r55KGLRZErFN4fYCBQepP9`. Prévoir 2 SOL de test.
- Erreur rencontrée : l'adresse publique avait été mise dans `SOLANA_AUTHORITY_KEYPAIR` (44 caractères). Il faut la clé
  complète, c'est-à-dire le contenu de `D:\solana-keys\authority.json` (64 nombres entre crochets).
- `.github/workflows/deploy-risk-guard-devnet.yml` déploie quand un tag `risk-guard-devnet-*` est poussé. Il vérifie le réseau
  et que la clé correspond à `declare_id!`.

## Interface en anglais (2026-11-29)
- Textes de l'interface, formats (`en-US`) et messages Guard, Solana et chat en anglais ; les codes (`ASSET_LIMIT_EXCEEDED`…) ne changent pas.
- Indicateurs FRED et secteurs : libellés anglais dans le frontend (`EconomyGrid.tsx`, `lib/sectors.ts`), le rapport français garde les siens.
- L'IA répond toujours dans la langue de la question (doc 6).
- Reste en français : les 15 cours et leurs quiz, le rapport quotidien, Telegram, et les messages détaillés du simulateur, du
  backtesting, des alertes et des mouvements.
