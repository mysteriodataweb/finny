"""Connexion à Neon PostgreSQL via SQLAlchemy + pg8000 (pilote 100 % Python)."""
from __future__ import annotations

import ssl
from collections.abc import Iterator
from functools import lru_cache

import truststore
from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


def build_url(raw: str) -> URL:
    """Convertit l'URL fournie par Neon (`postgresql://…?sslmode=require&channel_binding=require`)
    en URL SQLAlchemy pour pg8000.

    pg8000 ne comprend pas les paramètres `sslmode`/`channel_binding` de libpq : on les retire
    et le chiffrement est imposé par le contexte SSL passé dans `connect_args`.
    """
    url = make_url(raw.strip())
    if url.get_backend_name() != "postgresql":
        raise ValueError("DATABASE_URL doit être une URL PostgreSQL")
    return url.set(drivername="postgresql+pg8000", query={})


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    if settings.database_url is None:
        raise RuntimeError("DATABASE_URL n'est pas configurée")
    return create_engine(
        build_url(settings.database_url.get_secret_value()),
        # TLS obligatoire, certificat vérifié avec le magasin du système.
        connect_args={"ssl_context": truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)},
        pool_pre_ping=True,  # Neon suspend la base après inactivité : on teste la connexion avant usage
        pool_size=5,
        max_overflow=5,
        pool_recycle=300,
    )


@lru_cache
def _session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """Dépendance FastAPI : une session par requête, fermée à la fin."""
    session = _session_factory()()
    try:
        yield session
    finally:
        session.close()
