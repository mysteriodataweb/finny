import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.config import BACKEND_DIR, Settings, get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health(settings: Settings = Depends(get_settings)) -> dict:
    """Vérifie que l'API répond. N'expose que la présence des clés, jamais leur valeur."""
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.app_env,
        "time_utc": datetime.now(timezone.utc).isoformat(),
        "providers_configured": settings.configured_providers(),
        **({"database_schema": database_schema()} if settings.database_url is not None else {}),
    }


_schema_cache: dict = {"at": 0.0, "value": None}
SCHEMA_TTL = 600  # 10 min : évite de réveiller la base Neon à chaque appel de /health


def database_schema() -> dict:
    """Version du schéma (Alembic) en base comparée à la version attendue par le code. Aucun secret exposé."""
    now = time.monotonic()
    if _schema_cache["value"] is not None and now - _schema_cache["at"] < SCHEMA_TTL:
        return _schema_cache["value"]
    try:
        from alembic.config import Config
        from alembic.script import ScriptDirectory

        cfg = Config()
        cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
        expected = ScriptDirectory.from_config(cfg).get_current_head()
    except Exception as exc:  # noqa: BLE001
        expected = None
        error = f"lecture des migrations impossible ({type(exc).__name__})"
    else:
        error = None
    current = None
    if error is None:
        try:
            from sqlalchemy import text

            from app.db.session import get_engine

            with get_engine().connect() as conn:
                current = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
        except Exception as exc:  # noqa: BLE001 — jamais de détail de connexion dans la réponse
            error = f"base injoignable ou non migrée ({type(exc).__name__})"
    value = {"current": current, "expected": expected, "up_to_date": current is not None and current == expected}
    if error:
        value["error"] = error
    _schema_cache.update(at=now, value=value)
    return value
