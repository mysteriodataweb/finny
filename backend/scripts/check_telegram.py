"""Diagnostic du bot Telegram AVEC VOTRE JETON : identité du bot, webhook, chats autorisés.

Usage (depuis backend/) : .venv\\Scripts\\python scripts\\check_telegram.py
Appels en lecture seule à la Bot API (getMe, getWebhookInfo) via python-telegram-bot : rien n'est modifié.
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from telegram import Bot  # noqa: E402

from app.config import get_settings  # noqa: E402


async def main() -> int:
    s = get_settings()
    token = s.telegram_bot_token.get_secret_value().strip() if s.telegram_bot_token else ""
    if not token:
        print("TELEGRAM_BOT_TOKEN absent ou vide dans le .env")
        return 1
    async with Bot(token) as bot:
        me = await bot.get_me()
        info = await bot.get_webhook_info()
    print(f"Bot : @{me.username} ({me.first_name}) — jeton valide")
    print(f"Chats autorisés (TELEGRAM_ALLOWED_CHAT_IDS du .env local) : {sorted(s.telegram_allowed_ids) or 'AUCUN'}")
    print(f"Secret du webhook dans le .env local : {'oui' if s.telegram_webhook_secret else 'NON'}")
    if info.url:
        print(f"Mode : WEBHOOK -> {info.url}")
        print(f"Mises à jour en attente : {info.pending_update_count}")
        if info.last_error_message:
            print(f"Dernière erreur de livraison : {info.last_error_message} (le {info.last_error_date})")
        else:
            print("Aucune erreur de livraison récente.")
    else:
        print("Mode : aucun webhook (le bot ne répond que si scripts/telegram_polling.py tourne)")
        print(f"Mises à jour en attente : {info.pending_update_count}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
