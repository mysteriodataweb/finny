from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings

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
    }
