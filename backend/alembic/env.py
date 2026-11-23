"""Configuration Alembic de Finny.

L'URL de la base vient de `app.config` (variable DATABASE_URL, fichier .env) :
elle n'est jamais écrite dans alembic.ini ni dans les migrations.
"""
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context

# Permet `import app` quand Alembic est lancé depuis backend/.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app  # noqa: E402,F401  (active le mode 100 % Python de SQLAlchemy sous Windows)
from app.config import get_settings  # noqa: E402
from app.db.models import Base  # noqa: E402
from app.db.session import build_url, get_engine  # noqa: E402

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Génère le SQL sans se connecter (`alembic upgrade head --sql`)."""
    settings = get_settings()
    url = build_url(settings.database_url.get_secret_value()) if settings.database_url else "postgresql+pg8000://"
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Applique les migrations sur Neon (connexion TLS vérifiée, cf. app/db/session.py)."""
    with get_engine().connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
