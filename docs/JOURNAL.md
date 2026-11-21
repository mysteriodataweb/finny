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
