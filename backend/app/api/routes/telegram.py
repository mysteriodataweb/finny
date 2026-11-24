"""Webhook Telegram (production). En local, utiliser scripts/telegram_polling.py (getUpdates)."""
from __future__ import annotations

import hmac
import logging

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request

from app.config import get_settings

router = APIRouter(prefix="/api/telegram", tags=["telegram"])
logger = logging.getLogger("finny.telegram")

# En-tête envoyé par Telegram quand setWebhook a reçu `secret_token` (vérifié dans python-telegram-bot 22.8).
SECRET_HEADER = "X-Telegram-Bot-Api-Secret-Token"


@router.post("/webhook")
async def webhook(request: Request, background: BackgroundTasks) -> dict:
    bot = getattr(request.app.state, "telegram", None)
    secret = get_settings().telegram_webhook_secret
    if bot is None or secret is None:
        raise HTTPException(503, detail="Bot Telegram non configuré.")
    received = request.headers.get(SECRET_HEADER, "")
    if not hmac.compare_digest(received.encode(), secret.get_secret_value().encode()):
        logger.warning("Webhook Telegram refusé : secret invalide")
        raise HTTPException(403, detail="Secret invalide.")
    try:
        update = await request.json()
    except ValueError as exc:
        raise HTTPException(400, detail="Corps JSON invalide.") from exc
    if not isinstance(update, dict):
        raise HTTPException(400, detail="Mise à jour invalide.")
    # Réponse immédiate (Telegram renvoie la mise à jour s'il n'obtient pas de 200) ; traitement ensuite.
    background.add_task(bot.handle_update, update)
    return {"ok": True}
