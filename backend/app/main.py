import logging

import truststore

# Utilise le magasin de certificats du système (Windows avec Avast : sinon erreurs SSL).
truststore.inject_into_ssl()

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from app.api.routes import health  # noqa: E402
from app.config import get_settings  # noqa: E402

settings = get_settings()
logging.basicConfig(level=settings.log_level)

app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(health.router)


@app.get("/")
def root() -> dict:
    return {"message": "Finny API", "docs": "/docs", "health": "/health"}
