"""Protection des secrets dans les journaux.

Les clients HTTP (httpx/httpcore) journalisent l'URL complète des requêtes, clé API comprise
(les fournisseurs l'attendent dans l'URL : apikey=, token=, api_key=). Deux protections :
1. ces journaux sont limités aux avertissements ;
2. un filtre masque, dans TOUT message, les valeurs des secrets connus et les paramètres de clé.
"""
from __future__ import annotations

import logging
import re

from app.config import Settings

KEY_PARAMS = re.compile(r"((?:apikey|api_key|token|password)=)[^&\s\"']+", re.IGNORECASE)


class RedactSecretsFilter(logging.Filter):
    def __init__(self, secrets: list[str]):
        super().__init__()
        self._secrets = [s for s in secrets if len(s) >= 6]

    def redact(self, text: str) -> str:
        text = KEY_PARAMS.sub(r"\1***", text)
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
    values = []
    for field in ("twelvedata_api_key", "finnhub_api_key", "fred_api_key", "groq_api_key", "database_url"):
        value = getattr(settings, field, None)
        if value is not None:
            values.append(value.get_secret_value().strip())
    return values


def install_secret_redaction(settings: Settings) -> RedactSecretsFilter:
    for noisy in ("httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    redactor = RedactSecretsFilter(_secret_values(settings))
    for handler in logging.getLogger().handlers:
        handler.addFilter(redactor)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access", "finny"):
        logging.getLogger(name).addFilter(redactor)
    return redactor
