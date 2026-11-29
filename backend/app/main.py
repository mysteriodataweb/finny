import logging
from contextlib import asynccontextmanager

import truststore

# Utilise le magasin de certificats du système (Windows avec Avast : sinon erreurs SSL).
truststore.inject_into_ssl()

from fastapi import Depends, FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from app.api.routes import alerts, auth, backtest, chat, guard, reports, telegram, health, intelligence, market, portfolios, speech, watchlist, web  # noqa: E402
from app.api.deps import require_auth  # noqa: E402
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


def build_speaker(s: Settings):
    """Synthèse vocale Gemini : active seulement si la clé, le modèle ET la voix sont configurés."""
    key = s.gemini_api_key.get_secret_value().strip() if s.gemini_api_key else ""
    if not (key and s.gemini_tts_model and s.gemini_tts_voice):
        return None
    from app.services.speech.tts import GeminiSpeaker

    return GeminiSpeaker(key, s.gemini_tts_model, s.gemini_tts_voice)


def build_solana(s: Settings):
    """Client Solana Devnet : actif si SOLANA_AUTHORITY_KEYPAIR est valide. Aucun appel réseau au démarrage."""
    key = s.solana_authority_keypair.get_secret_value().strip() if s.solana_authority_keypair else ""
    if not key:
        return None
    try:
        from app.services.solana.client import SolanaClient, parse_keypair

        return SolanaClient(s.solana_rpc_url.get_secret_value().strip(), s.solana_program_id.strip(), parse_keypair(key))
    except (ImportError, ValueError) as exc:  # Solana indisponible ne doit pas empêcher Finny de démarrer
        logging.getLogger("finny").error("Solana désactivé : %s", exc)
        return None


def build_telegram(s: Settings, state):
    """Bot Telegram : actif si TELEGRAM_BOT_TOKEN est renseigné. Aucun appel réseau au démarrage."""
    if s.telegram_bot_token is None or not s.telegram_bot_token.get_secret_value().strip():
        return None
    from telegram import Bot

    from app.services.telegram.bot import FinnyTelegram, TelegramDeps

    deps = TelegramDeps(engine=state.engine, agent=state.agent, transcriber=state.transcriber,
                        speaker=state.speaker, db=state.tools_ctx.db,
                        latest_report=getattr(state, "latest_report_text", None))
    limiter = chat.IpRateLimiter(s.chat_per_minute, s.chat_per_day)
    return FinnyTelegram(Bot(s.telegram_bot_token.get_secret_value().strip()), deps, s.telegram_allowed_ids, limiter)


def build_transcriber(s: Settings) -> GroqTranscriber | None:
    key = s.groq_api_key.get_secret_value().strip() if s.groq_api_key else ""
    return GroqTranscriber(key, s.groq_stt_model) if key else None


def _latest_report_text(db):
    async def latest_report_text() -> str | None:
        from app.services.reporting.daily import latest
        from app.services.telegram.bot import to_plain_text

        with db() as session:
            report = latest(session)
            if report is None:
                return None
            text = to_plain_text(report.content)
        return text if len(text) < 3800 else text[:3800] + "\n…\nRapport complet : page Reports du dashboard."
    return latest_report_text


def build_state(state, s: Settings | None = None):
    """Construit tous les composants (API, scripts Telegram et rapports) sur l'objet `state`."""
    from app.api.deps import session_scope

    s = s or settings  # lu à l'appel (et non à l'import) : réglages modifiables dans les tests et les scripts
    state.engine = build_engine(s)
    state.scrapling = build_scrapling_client(s)  # démarré au premier appel
    state.llm = build_llm(s)
    db = session_scope if s.database_url is not None else None
    state.tools_ctx = ToolContext(state.engine, state.scrapling, db=db)
    state.agent = FinnyAgent(state.llm, state.tools_ctx) if state.llm else None
    state.chat_limiter = chat.build_chat_limiter()
    state.transcriber = build_transcriber(s)
    state.speech_limiter = chat.IpRateLimiter(s.speech_per_minute, s.speech_per_day)
    state.speaker = build_speaker(s)
    state.tts_limiter = chat.IpRateLimiter(s.tts_per_minute, s.tts_per_day)
    state.latest_report_text = _latest_report_text(db) if db is not None else None
    state.report_running = False
    state.telegram = build_telegram(s, state)
    state.solana = build_solana(s)
    state.guard_limiter = chat.IpRateLimiter(s.guard_per_minute, s.guard_per_day)
    state.login_limiter = chat.IpRateLimiter(s.login_per_minute, s.login_per_day)
    return state


async def close_state(state) -> None:
    if state.telegram:
        await state.telegram.aclose()
    if state.transcriber:
        await state.transcriber.aclose()
    if state.llm:
        await state.llm.aclose()
    if state.solana:
        await state.solana.aclose()
    await state.scrapling.aclose()
    await state.engine.aclose()


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.services.auth import policy_from_settings

    if policy_from_settings().open_in_production:
        logging.getLogger("finny").warning(
            "API OUVERTE en production : FINNY_ACCESS_PASSWORD n'est pas configuré (authentification désactivée).")
    build_state(app.state)
    yield
    await close_state(app.state)


app = FastAPI(title=settings.app_name, version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
    expose_headers=["Retry-After"],
)

# Routes publiques : santé, connexion, webhook Telegram (secret propre), déclenchement des rapports (secret propre).
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(telegram.router)
app.include_router(reports.public)

# Routes privées (doc 10 : « Protéger les routes sensibles »).
PRIVATE = [Depends(require_auth)]
for private_router in (market.router, web.router, chat.router, speech.router, intelligence.router, alerts.router,
                       portfolios.router, backtest.router, watchlist.router, reports.router, guard.router):
    app.include_router(private_router, dependencies=PRIVATE)


@app.get("/")
def root() -> dict:
    return {"message": "Finny API", "docs": "/docs", "health": "/health"}
