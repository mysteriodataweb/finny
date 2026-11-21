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
