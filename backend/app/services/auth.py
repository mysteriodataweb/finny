"""Authentification (doc 10 : « Prévoir une authentification avant le déploiement public »).

Application mono-utilisateur : un mot de passe (FINNY_ACCESS_PASSWORD) donne un JETON signé, valable
AUTH_TOKEN_DAYS jours, envoyé par le navigateur dans l'en-tête `Authorization: Bearer <jeton>`.

Jeton = « v1.<expiration unix>.<aléa>.<signature HMAC-SHA256> » (clé : FINNY_SECRET_KEY). Sans état côté serveur :
- vérification = recalcul de la signature (comparaison à temps constant) + expiration ;
- déconnexion = le navigateur oublie le jeton ; changer FINNY_SECRET_KEY invalide TOUS les jetons.
Pas de cookie : frontend (Vercel) et API (Render) sont sur des domaines différents, et les navigateurs bloquent de
plus en plus les cookies tiers.

Sûr par défaut : en production (APP_ENV=production) sans mot de passe configuré, les routes protégées répondent 503.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass


class AuthNotConfigured(Exception):
    pass


@dataclass(frozen=True)
class AuthPolicy:
    password: str | None
    secret_key: str | None
    production: bool
    token_days: int = 7

    @property
    def enabled(self) -> bool:
        return bool(self.password)

    @property
    def required(self) -> bool:
        """En production, l'authentification est TOUJOURS exigée (même si elle n'est pas configurée)."""
        return self.enabled or self.production

    def _key(self) -> bytes:
        if not self.secret_key or len(self.secret_key) < 32:
            raise AuthNotConfigured("FINNY_SECRET_KEY absente ou trop courte (32 caractères minimum).")
        return self.secret_key.encode()

    def _sign(self, payload: str) -> str:
        digest = hmac.new(self._key(), payload.encode(), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(digest).decode().rstrip("=")

    def check_password(self, candidate: str) -> bool:
        if not self.enabled:
            raise AuthNotConfigured("FINNY_ACCESS_PASSWORD n'est pas configuré.")
        return hmac.compare_digest(candidate.encode(), (self.password or "").encode())

    def issue(self, now: float | None = None) -> tuple[str, int]:
        expires = int((now or time.time()) + self.token_days * 86_400)
        payload = f"v1.{expires}.{secrets.token_urlsafe(12)}"
        return f"{payload}.{self._sign(payload)}", expires

    def verify(self, token: str | None, now: float | None = None) -> bool:
        if not token or token.count(".") != 3:
            return False
        payload, _, signature = token.rpartition(".")
        try:
            expected = self._sign(payload)
            expires = int(payload.split(".")[1])
        except (AuthNotConfigured, ValueError):
            return False
        return hmac.compare_digest(signature, expected) and expires > (now or time.time())


def policy_from_settings() -> AuthPolicy:
    from app.config import get_settings

    s = get_settings()
    password = s.finny_access_password.get_secret_value().strip() if s.finny_access_password else None
    key = s.finny_secret_key.get_secret_value().strip() if s.finny_secret_key else None
    return AuthPolicy(password=password or None, secret_key=key or None,
                      production=s.app_env.lower() == "production", token_days=s.auth_token_days)
