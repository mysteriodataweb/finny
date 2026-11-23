# Serveur MCP Scrapling de Finny

Serveur MCP **séparé du backend** (doc 5) qui lit des pages publiques de **domaines autorisés**
(sites officiels d'entreprises) pour compléter Twelve Data, Finnhub et FRED — sans les remplacer.

## Outils exposés (lecture seule, HTTP uniquement)
| Outil | Rôle |
|---|---|
| `list_allowed_domains` | Domaines consultables |
| `fetch_page(url, extraction="markdown", css_selector=None, max_chars=20000)` | Contenu principal + `source`, `final_url`, `title`, `fetched_at`, `content_sha256`, `duplicate_of` |
| `find_in_page(url, keywords, max_passages=5)` | Passages contenant les mots-clés |

**Absents volontairement** : navigateur, exécution de JavaScript, URL arbitraires, formulaires.

## Protections (indépendantes du LLM)
- **Liste blanche** : `allowed_domains.txt` (ou variable `ALLOWED_DOMAINS`), sous-domaines inclus ; https seul ;
  IP directes, ports non standard et identifiants dans l'URL refusés ; redirection vers un domaine non autorisé = contenu ignoré.
- **robots.txt** respecté pour l'agent `FinnyBot` ; robots.txt illisible = abstention.
- Identité honnête : `User-Agent: FinnyBot/0.1 (...)`, pas d'imitation de navigateur.
- **Politesse** : 5 s minimum entre deux requêtes vers un même domaine.
- **Cache** 1 h + **détection des doublons** (empreinte SHA-256 du contenu).
- Contenu caché retiré (`main_content_only=True`, protection contre l'injection de consignes).

## Installation et lancement (PowerShell)
```powershell
cd D:\projects\finny\scrapling-mcp
uv venv --python 3.13 .venv
uv pip install --system-certs --python .venv -r requirements-dev.txt
.venv\Scripts\python -m pytest -q                  # 22 tests
.venv\Scripts\python -m finny_scrapling.server     # transport stdio (normalement lancé par le backend)
```
Le backend le démarre automatiquement (`backend/app/services/scrapling_client.py`) s'il trouve
`scrapling-mcp/.venv` (ou la variable `SCRAPLING_MCP_PYTHON`).

## Bibliothèque
Scrapling **0.5.1** figée : on utilise `FetcherSession` et `Convertor._extract_content`, la même fonction que
le serveur MCP officiel de Scrapling (fonction interne, d'où la version figée). Licence BSD-3-Clause.
