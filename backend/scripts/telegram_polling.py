"""Bot Telegram en mode POLLING pour le développement local (doc 7 : polling en local, webhook en production).

Usage (depuis backend/) :
    .venv/bin/python scripts/telegram_polling.py          (Windows : .venv\\Scripts\\python ...)

Le webhook éventuel est supprimé d'abord (Telegram refuse getUpdates tant qu'un webhook est actif).
Après les tests locaux, réenregistrer le webhook de production : scripts/telegram_set_webhook.py.
"""
import asyncio
import logging
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.main import build_state, close_state  # noqa: E402


async def main() -> int:
    logging.basicConfig(level="INFO")
    state = build_state(SimpleNamespace())
    bot = state.telegram
    if bot is None:
        print("TELEGRAM_BOT_TOKEN absent du fichier .env")
        return 1
    if not get_settings().telegram_allowed_ids:
        print("Attention : TELEGRAM_ALLOWED_CHAT_IDS est vide. Envoyez /start au bot pour connaître votre "
              "identifiant de chat, ajoutez-le au .env puis relancez.")
    await bot.ready()
    await bot.bot.delete_webhook()
    print("Polling démarré (Ctrl+C pour arrêter).")
    offset = None
    try:
        while True:
            updates = await bot.bot.get_updates(offset=offset, timeout=30, allowed_updates=["message"])
            for update in updates:
                offset = update.update_id + 1
                await bot.handle_update(update.to_dict())
    except KeyboardInterrupt:
        pass
    finally:
        await close_state(state)
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
