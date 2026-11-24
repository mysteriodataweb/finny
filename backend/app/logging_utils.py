"""Protection des secrets dans les journaux.

Les clients HTTP (httpx/httpcore) journalisent l'URL complète des requêtes, clé API comprise
(les fournisseurs l'attendent dans l'URL : apikey=, token=, api_key=). Deux protections :
1. ces journaux sont limités aux avertissements ;
2. un filtre masque, dans TOUT message, les valeurs des secrets connus et les paramètres de clé.
"""
from __future__ import annotations

import logging
import re

from pydantic import SecretStr

from app.config import Settings

KEY_PARAMS = re.compile(r"((?:apikey|api_key|token|password|key)=)[^&\s\"']+", re.IGNORECASE)
# URL de la Bot API Telegram : https://api.telegram.org/bot<id>:<jeton>/méthode (jeton dans le chemin).
TELEGRAM_TOKEN = re.compile(r"(/(?:file/)?bot)\d+:[A-Za-z0-9_-]+")


class RedactSecretsFilter(logging.Filter):
    def __init__(self, secrets: list[str]):
        super().__init__()
        self._secrets = [s for s in secrets if len(s) >= 6]

    def redact(self, text: str) -> str:
        text = KEY_PARAMS.sub(r"\1***", text)
        text = TELEGRAM_TOKEN.sub(r"\1***", text)
        for secret in self._secrets:
            text = text.replace(secret, "***")
        return text

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        clean = self.redact(message)
        if clean != message:
            record.msg, record.args = clean, ()
        return True


def _secret_values(settings: Settings) -> list[str]:
    """TOUS les champs secrets de la configuration (SecretStr), y compris ceux ajoutés plus tard."""
    values = []
    for name in type(settings).model_fields:
        value = getattr(settings, name, None)
        if isinstance(value, SecretStr) and value.get_secret_value().strip():
            values.append(value.get_secret_value().strip())
    return values


def install_secret_redaction(settings: Settings) -> RedactSecretsFilter:
    for noisy in ("httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    redactor = RedactSecretsFilter(_secret_values(settings))
    for handler in logging.getLogger().handlers:
        handler.addFilter(redactor)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access", "finny", "telegram", "google_genai"):
        logging.getLogger(name).addFilter(redactor)
    return redactor
