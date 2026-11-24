"""Connexion par mot de passe (Phase 9). Routes publiques : elles délivrent le jeton."""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.api.routes.chat import _client_ip
from app.services.auth import AuthNotConfigured, policy_from_settings

router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = logging.getLogger("finny.auth")


class LoginRequest(BaseModel):
    password: str = Field(min_length=1, max_length=200)


class LoginResponse(BaseModel):
    token: str
    expires_at: int


class AuthStatus(BaseModel):
    auth_required: bool
    configured: bool
    authenticated: bool


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, request: Request):
    request.app.state.login_limiter.check(_client_ip(request))  # anti force brute
    policy = policy_from_settings()
    try:
        ok = policy.check_password(body.password)
        if not ok:
            logger.warning("Échec de connexion")
            raise HTTPException(401, detail="Mot de passe incorrect.")
        token, expires = policy.issue()
    except AuthNotConfigured as exc:
        raise HTTPException(503, detail=str(exc)) from exc
    logger.info("Connexion réussie")
    return LoginResponse(token=token, expires_at=expires)


@router.get("/status", response_model=AuthStatus)
def status(request: Request):
    policy = policy_from_settings()
    header = request.headers.get("authorization", "")
    token = header[7:].strip() if header.lower().startswith("bearer ") else None
    return AuthStatus(auth_required=policy.required, configured=policy.enabled,
                      authenticated=(not policy.required) or policy.verify(token))
