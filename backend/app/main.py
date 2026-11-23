import logging
from contextlib import asynccontextmanager

import truststore

# Utilise le magasin de certificats du système (Windows avec Avast : sinon erreurs SSL).
truststore.inject_into_ssl()

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from app.api.routes import health, market, web  # noqa: E402
from app.config import Settings, get_settings  # noqa: E402
from app.logging_utils import install_secret_redaction  # noqa: E402
from app.services.market_data import FinnhubClient, FredClient, TwelveDataClient  # noqa: E402
from app.services.market_engine import MarketDataEngine  # noqa: E402
from app.services.scrapling_client import build_scrapling_client  # noqa: E402

settings = get_settings()
logging.basicConfig(level=settings.log_level)
install_secret_redaction(settings)


def build_engine(s: Settings) -> MarketDataEngine:
    """Un seul client par fournisseur pour toute l'application : cache et limite de débit partagés."""

    def secret(value):
        return value.get_secret_value().strip() if value is not None and value.get_secret_value().strip() else None

    td, fh, fr = secret(s.twelvedata_api_key), secret(s.finnhub_api_key), secret(s.fred_api_key)
    return MarketDataEngine(
        twelvedata=TwelveDataClient(td) if td else None,
        finnhub=FinnhubClient(fh) if fh else None,
        fred=FredClient(fr) if fr else None,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.engine = build_engine(settings)
    app.state.scrapling = build_scrapling_client(settings)  # démarré au premier appel
    yield
    await app.state.scrapling.aclose()
    await app.state.engine.aclose()


app = FastAPI(title=settings.app_name, version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET"],
    allow_headers=["*"],
    expose_headers=["Retry-After"],
)

app.include_router(health.router)
app.include_router(market.router)
app.include_router(web.router)


@app.get("/")
def root() -> dict:
    return {"message": "Finny API", "docs": "/docs", "health": "/health"}
