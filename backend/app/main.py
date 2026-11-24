import logging
from contextlib import asynccontextmanager

import truststore

# Utilise le magasin de certificats du système (Windows avec Avast : sinon erreurs SSL).
truststore.inject_into_ssl()

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from app.api.routes import alerts, backtest, chat, health, intelligence, market, portfolios, speech, watchlist, web  # noqa: E402
from app.config import Settings, get_settings  # noqa: E402
from app.logging_utils import install_secret_redaction  # noqa: E402
from app.services.market_data import FinnhubClient, FredClient, TwelveDataClient  # noqa: E402
from app.services.market_engine import MarketDataEngine  # noqa: E402
from app.services.ai.agent import FinnyAgent  # noqa: E402
from app.services.ai.llm import GroqLLM  # noqa: E402
from app.services.ai.tools import ToolContext  # noqa: E402
from app.services.scrapling_client import build_scrapling_client  # noqa: E402
from app.services.speech.stt import GroqTranscriber  # noqa: E402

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


def build_llm(s: Settings) -> GroqLLM | None:
    key = s.groq_api_key.get_secret_value().strip() if s.groq_api_key else ""
    return GroqLLM(key, s.groq_model, reasoning_effort=s.groq_reasoning_effort,
                   max_output_tokens=s.groq_max_output_tokens) if key else None


def build_transcriber(s: Settings) -> GroqTranscriber | None:
    key = s.groq_api_key.get_secret_value().strip() if s.groq_api_key else ""
    return GroqTranscriber(key, s.groq_stt_model) if key else None


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.engine = build_engine(settings)
    app.state.scrapling = build_scrapling_client(settings)  # démarré au premier appel
    llm = build_llm(settings)
    from app.api.deps import session_scope

    db = session_scope if settings.database_url is not None else None
    app.state.tools_ctx = ToolContext(app.state.engine, app.state.scrapling, db=db)
    app.state.agent = FinnyAgent(llm, app.state.tools_ctx) if llm else None
    app.state.chat_limiter = chat.build_chat_limiter()
    app.state.transcriber = build_transcriber(settings)
    app.state.speech_limiter = chat.IpRateLimiter(settings.speech_per_minute, settings.speech_per_day)
    yield
    if app.state.transcriber:
        await app.state.transcriber.aclose()
    if llm:
        await llm.aclose()
    await app.state.scrapling.aclose()
    await app.state.engine.aclose()


app = FastAPI(title=settings.app_name, version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
    expose_headers=["Retry-After"],
)

app.include_router(health.router)
app.include_router(market.router)
app.include_router(web.router)
app.include_router(chat.router)
app.include_router(speech.router)
app.include_router(intelligence.router)
app.include_router(alerts.router)
app.include_router(portfolios.router)
app.include_router(backtest.router)
app.include_router(watchlist.router)


@app.get("/")
def root() -> dict:
    return {"message": "Finny API", "docs": "/docs", "health": "/health"}
