# Risk Engine de Finny Guard

L'IA **propose** une allocation ; seul le Risk Engine **décide** `APPROVED` ou `REJECTED`.

## Fichiers
| Fichier | Rôle |
|---|---|
| `backend/app/services/guard/risk_engine.py` | Règles et décision (`evaluate`) : ni base, ni réseau, ni IA |
| `backend/app/services/guard/schemas.py` | Forme d'une proposition de l'IA, puis appel du moteur (`evaluate_proposal`) |
| `backend/tests/test_risk_engine.py` | Tests pytest |

## Règles
Un point de base (bps) vaut 0,01 % : 10 000 bps = 100 %. On ne calcule qu'en entiers, donc sans erreur d'arrondi.

| Règle | Code si non respectée |
|---|---|
| Au moins une ligne | `EMPTY_ALLOCATION` |
| Au plus 20 lignes | `TOO_MANY_LINES` |
| Ligne = exactement `asset` (texte) et `bps` | `INVALID_LINE` |
| Actif parmi BTC, ETH, SP500_ETF, CASH (casse exacte) | `UNKNOWN_ASSET` |
| Chaque actif une seule fois | `DUPLICATE_ASSET` |
| `bps` entier, sans conversion, tenant sur 64 bits | `INVALID_BPS` |
| `bps` >= 0 | `NEGATIVE_BPS` |
| Au plus 3 000 bps par actif, CASH exempté | `ASSET_LIMIT_EXCEEDED` |
| Total = 10 000 bps, CASH compris | `TOTAL_MISMATCH` |

CASH est facultatif, et 100 % CASH est accepté. Avec trois actifs plafonnés à 30 %, une allocation approuvée
contient toujours au moins 10 % de CASH.

Le résultat contient le statut, **toutes** les raisons et les détails. Si une ligne est illisible, le total vaut
`None` : on n'affiche pas un total faux.

## Choix techniques
- **Liste plutôt que dictionnaire** : `{"BTC": 1, "BTC": 2}` perd un doublon sans erreur en Python.
- **`type(bps) is int`** : en Python `True` est aussi un entier, `isinstance` l'accepterait.
- **Champs inconnus refusés** : l'IA ne peut pas envoyer `approved` ou `status`.
- **Forme et règles séparées** : Pydantic vérifie la forme, le moteur revérifie tout indépendamment.

## Intégration à l'agent Groq
1. L'IA appelle l'outil `propose_allocation` (`backend/app/services/ai/tools.py`), sans effet et sans base.
2. La forme est vérifiée, puis le Risk Engine décide. Un `REJECTED` est un résultat normal (`ok: true`) ;
   `ok: false` veut dire que la proposition est mal formée.
3. `agent.py` garde la proposition et la décision (2 au plus par réponse : l'IA peut corriger une fois).
4. `POST /api/chat` les renvoie dans `allocations`, à côté de `proposals` (ordres virtuels).

La clé de l'outil est `allocation_proposal`, car `agent.py` traite `proposal` comme un ordre virtuel.

## API et page Guard
- `GET /api/guard/policy` : règles en vigueur ; `POST /api/guard/evaluate` : décision. Routes privées si l'authentification
  est activée (`backend/app/api/routes/guard.py`).
- Une allocation mal saisie donne un `REJECTED` expliqué (200) ; un champ `approved` ou `status` donne un 422.
- Page `/guard` (`frontend/src/app/guard/page.tsx`) : saisie manuelle et discussion avec l'IA. L'interface ne recalcule
  aucune règle. `DecisionCard.tsx` affiche la décision du moteur, aussi dans les autres discussions.
- Erreur corrigée : un caractère Unicode invalide dans un nom d'actif empêchait d'encoder la réponse JSON.

Tests sans aucun accès à Neon (PowerShell supprime une variable vide, d'où l'adresse factice) :
```powershell
cd D:\projects\finny\backend
$env:DATABASE_URL = 'postgresql://x:x@127.0.0.1:1/x'
.venv\Scripts\python -m pytest -q --ignore=tests/test_db.py --ignore=tests/test_repository.py
Remove-Item Env:DATABASE_URL
```

## Limites et améliorations
- Le moteur vérifie des pourcentages, pas les prix ni la qualité de l'analyse.
- Le capital de 1 000 USD est une constante, pas encore utilisée (aucun portefeuille créé).
- Telegram n'affiche pas encore la décision structurée, seulement le texte de l'IA, qui peut se tromper.
- La justification de l'IA est coupée à 500 caractères, parfois au milieu d'une phrase.
- Plan gratuit Groq : deux questions rapprochées peuvent dépasser le quota par minute.
- Le programme Solana reprend les mêmes règles (cas communs : `solana/risk_cases.json`). Suite : `docs/04_solana_backend.md`.

## Erreur rencontrée
Le contournement `DISABLE_SQLALCHEMY_CEXT_RUNTIME` de `backend/app/__init__.py` est sans effet avec SQLAlchemy 2.1.9.
Le venv local a été réparé en réinstallant SQLAlchemy en Python pur.

Lancer les tests :
```powershell
cd D:\projects\finny\backend
.venv\Scripts\python -m pytest -q tests/test_risk_engine.py
```
