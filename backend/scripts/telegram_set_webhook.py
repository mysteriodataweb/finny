"""Enregistre le webhook Telegram de PRODUCTION (à lancer une fois après le déploiement du backend).

Usage : .venv/bin/python scripts/telegram_set_webhook.py https://<votre-backend>.onrender.com
Telegram enverra alors chaque message à <url>/api/telegram/webhook avec l'en-tête secret
X-Telegram-Bot-Api-Secret-Token = TELEGRAM_WEBHOOK_SECRET (vérifié par la route).
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from telegram import Bot  # noqa: E402

from app.config import get_settings  # noqa: E402


async def main(base_url: str) -> int:
    s = get_settings()
    if s.telegram_bot_token is None or s.telegram_webhook_secret is None:
        print("TELEGRAM_BOT_TOKEN et TELEGRAM_WEBHOOK_SECRET doivent être renseignés.")
        return 1
    if not base_url.startswith("https://"):
        print("L'URL doit commencer par https://")
        return 1
    url = base_url.rstrip("/") + "/api/telegram/webhook"
    async with Bot(s.telegram_bot_token.get_secret_value()) as bot:
        ok = await bot.set_webhook(url=url, secret_token=s.telegram_webhook_secret.get_secret_value(),
                                   allowed_updates=["message"], drop_pending_updates=True)
        info = await bot.get_webhook_info()
    print(f"Webhook enregistré : {ok} -> {info.url} (en attente : {info.pending_update_count})")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(asyncio.run(main(sys.argv[1])))
