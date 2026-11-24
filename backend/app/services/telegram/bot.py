"""Bot Telegram de Finny (doc 7 §B) : conversation écrite et vocale, /start /portfolio /market /report.

Architecture (doc 7 : « Webhooks en production et Polling en développement local ») :
- `FinnyTelegram.handle_update(dict)` contient TOUTE la logique ; il est appelé
  * par la route webhook `POST /api/telegram/webhook` (production, Render) ;
  * par `scripts/telegram_polling.py` (développement local, getUpdates).
- Envoi et téléchargement via `python-telegram-bot` (classe `telegram.Bot`) : aucun endpoint écrit à la main.

Sécurité : seuls les chats listés dans TELEGRAM_ALLOWED_CHAT_IDS sont servis (sinon /start indique l'identifiant
du chat à ajouter, et tout le reste est ignoré : aucun quota consommé par un inconnu). Le token n'est jamais
renvoyé ni journalisé. Les ordres proposés par l'IA ne peuvent PAS être confirmés depuis Telegram : la confirmation
explicite se fait dans l'application web.
"""
from __future__ import annotations

import logging
import re
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.services.ai.agent import ChatTurn, FinnyAgent
from app.services.ai.llm import LLMRateLimited, LLMUnavailable
from app.services.market_data import ProviderError
from app.services.market_engine import EngineUnavailable, MarketDataEngine

logger = logging.getLogger("finny.telegram")

MAX_TEXT = 4096          # limite d'un message Telegram (constante MAX_TEXT_LENGTH de python-telegram-bot)
MAX_VOICE_BYTES = 10 * 1024 * 1024
HISTORY = 6
DISCLAIMER = "Contenu éducatif, pas un conseil en investissement. Portefeuille strictement virtuel."
HELP = (
    "Je suis Finny, votre assistant financier pédagogique.\n\n"
    "• Écrivez ou envoyez un message vocal pour poser une question.\n"
    "• /market : état des grands indices (via les ETF SPY, QQQ, DIA)\n"
    "• /portfolio : votre portefeuille virtuel\n"
    "• /report : dernier rapport quotidien (20 h, heure du Maroc)\n\n"
    f"{DISCLAIMER}"
)


def to_plain_text(markdown: str) -> str:
    """Telegram reçoit du texte brut (le Markdown mal formé ferait échouer l'envoi)."""
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", markdown)
    t = re.sub(r"(?m)^#{1,6}\s*", "", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", t)
    t = re.sub(r"(?m)^\s*[-*]\s+", "• ", t)
    t = t.replace("`", "")
    return t.strip()


def split_message(text: str, limit: int = MAX_TEXT) -> list[str]:
    """Découpe en morceaux ≤ limit, de préférence sur des fins de paragraphe ou de ligne."""
    chunks: list[str] = []
    while len(text) > limit:
        cut = text.rfind("\n\n", 0, limit)
        cut = cut if cut > limit // 2 else text.rfind("\n", 0, limit)
        cut = cut if cut > limit // 2 else limit
        chunks.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    if text:
        chunks.append(text)
    return chunks


@dataclass
class TelegramDeps:
    engine: MarketDataEngine
    agent: FinnyAgent | None
    transcriber: object | None = None      # GroqTranscriber
    speaker: object | None = None          # GeminiSpeaker
    db: Callable | None = None             # fabrique de sessions (contextmanager)
    latest_report: Callable[[], Awaitable[str | None]] | None = None


class FinnyTelegram:
    def __init__(self, bot, deps: TelegramDeps, allowed_chat_ids: set[int], limiter=None):
        self.bot = bot
        self.deps = deps
        self.allowed = allowed_chat_ids
        self.limiter = limiter
        self._history: dict[int, deque[ChatTurn]] = defaultdict(lambda: deque(maxlen=HISTORY))
        self._seen: deque[int] = deque(maxlen=500)   # webhook : Telegram peut renvoyer une mise à jour
        self._ready = False

    async def ready(self) -> None:
        """python-telegram-bot exige `initialize()` avant le premier appel ; fait au premier besoin seulement
        (le démarrage de l'API ne dépend donc jamais de Telegram)."""
        if not self._ready and hasattr(self.bot, "initialize"):
            await self.bot.initialize()
        self._ready = True

    async def aclose(self) -> None:
        if self._ready and hasattr(self.bot, "shutdown"):
            await self.bot.shutdown()

    # ------------------------------------------------------------------ envoi
    async def send_text(self, chat_id: int, text: str) -> None:
        await self.ready()
        for chunk in split_message(text):
            await self.bot.send_message(chat_id=chat_id, text=chunk)

    async def _send_voice(self, chat_id: int, text: str, language: str | None) -> None:
        speaker = self.deps.speaker
        if speaker is None:
            return
        try:
            speech = await speaker.synthesize(text, language)
            audio = speech.mp3()
        except ImportError:
            logger.warning("lameenc absent : réponse vocale désactivée")
            return
        except Exception as exc:  # noqa: BLE001 — la réponse écrite a déjà été envoyée
            logger.warning("Réponse vocale impossible : %s", exc)
            return
        await self.bot.send_voice(chat_id=chat_id, voice=audio, duration=int(speech.duration_s),
                                  caption="Extrait lu à voix haute" if speech.truncated else None)

    # ------------------------------------------------------------------ point d'entrée
    async def handle_update(self, data: dict) -> None:
        from telegram import Update

        update = Update.de_json(data, None)
        if update is None or update.update_id in self._seen:
            return
        self._seen.append(update.update_id)
        message = update.message
        if message is None or message.chat is None:
            return
        chat_id = message.chat.id
        text = (message.text or "").strip()

        if chat_id not in self.allowed:
            if text.startswith("/start"):
                await self.send_text(chat_id, "Accès non autorisé : ce bot est privé.\n"
                                              f"Identifiant de ce chat : {chat_id}\n"
                                              "Le propriétaire peut l'ajouter à TELEGRAM_ALLOWED_CHAT_IDS.")
            logger.info("Message ignoré d'un chat non autorisé")
            return

        try:
            if text.startswith("/"):
                await self._command(chat_id, text.split()[0].split("@")[0].lower())
            elif message.voice is not None:
                await self._voice(chat_id, message.voice)
            elif text:
                await self._ask(chat_id, text, voice_reply=False)
        except Exception:  # noqa: BLE001 — l'utilisateur reçoit toujours une réponse
            logger.exception("Traitement Telegram en échec")
            await self.send_text(chat_id, "Une erreur est survenue, réessayez dans un instant.")

    # ------------------------------------------------------------------ commandes
    async def _command(self, chat_id: int, command: str) -> None:
        if command in ("/start", "/help"):
            await self.send_text(chat_id, HELP)
        elif command == "/market":
            await self.send_text(chat_id, await self.market_text())
        elif command == "/portfolio":
            await self.send_text(chat_id, await self.portfolio_text())
        elif command == "/report":
            report = await self.deps.latest_report() if self.deps.latest_report else None
            await self.send_text(chat_id, report or "Aucun rapport quotidien disponible pour le moment.")
        else:
            await self.send_text(chat_id, "Commande inconnue. /help pour la liste.")

    async def market_text(self) -> str:
        from app.services.formatting import fmt_pct, fmt_usd

        try:
            quotes = await self.deps.engine.overview()
        except (ProviderError, EngineUnavailable) as exc:
            return f"Cours indisponibles : {exc}"
        lines = ["Grands indices (via les ETF qui les répliquent) :"]
        for q in quotes:
            if q.price is None:
                lines.append(f"• {q.tracks_index or q.symbol} ({q.symbol}) : indisponible")
                continue
            day = q.trading_day.strftime("%d/%m") if q.trading_day else "?"
            state = "clôture" if q.market_open is False else "séance"
            lines.append(f"• {q.tracks_index or q.symbol} (ETF {q.symbol}) : {fmt_usd(q.price)} "
                         f"({fmt_pct(q.change_percent)}) — {state} du {day}")
        lines.append("Cours différés (Twelve Data), jamais en temps réel.")
        return "\n".join(lines)

    async def portfolio_text(self) -> str:
        from app.services.formatting import fmt_pct, fmt_usd
        from app.services.simulator import service as sim

        if self.deps.db is None:
            return "Portefeuille indisponible : base de données non configurée."
        with self.deps.db() as session:
            pid = sim.list_portfolios(session)[0].id
            v = await sim.valuate(session, self.deps.engine, pid, sim.costs_from_settings(), self.deps.engine.now())
            lines = [f"Portefeuille virtuel « {v.portfolio.name} »",
                     f"• Valeur totale : {fmt_usd(v.total_value)} ({fmt_pct(v.return_pct)} depuis la création)",
                     f"• Liquidités : {fmt_usd(v.cash)}"]
            for p in v.positions:
                lines.append(f"• {p.symbol} : {p.quantity.normalize():f} × {fmt_usd(p.price)} = {fmt_usd(p.market_value)}"
                             f" (latent {fmt_usd(p.unrealized_pnl)})")
            if v.benchmark and v.benchmark.get("benchmark_return_pct") is not None:
                lines.append(f"• Comparaison : portefeuille {fmt_pct(v.benchmark['portfolio_return_pct'])} "
                             f"vs S&P 500 (SPY) {fmt_pct(v.benchmark['benchmark_return_pct'])}")
            lines += v.notes
        lines.append(DISCLAIMER)
        return "\n".join(lines)

    # ------------------------------------------------------------------ conversation
    async def _ask(self, chat_id: int, question: str, *, voice_reply: bool) -> None:
        from telegram.constants import ChatAction

        if self.deps.agent is None:
            await self.send_text(chat_id, "L'assistant n'est pas configuré (GROQ_API_KEY absente).")
            return
        if self.limiter is not None:
            try:
                self.limiter.check(f"telegram:{chat_id}")
            except Exception as exc:  # HTTPException 429 de la limite par utilisateur
                await self.send_text(chat_id, getattr(exc, "detail", "Limite atteinte, patientez."))
                return
        await self.bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)
        try:
            answer = await self.deps.agent.answer(question, list(self._history[chat_id]))
        except LLMRateLimited as exc:
            await self.send_text(chat_id, f"Quota de l'IA atteint : réessayez dans {int(exc.retry_after) + 1} s.")
            return
        except LLMUnavailable as exc:
            await self.send_text(chat_id, f"Assistant indisponible : {exc}")
            return
        self._history[chat_id].extend([ChatTurn("user", question), ChatTurn("assistant", answer.answer)])
        text = to_plain_text(answer.answer)
        for p in answer.proposals:
            size = f"{p['amount']} USD" if p.get("amount") else f"{p.get('quantity')} action(s)"
            price = f" à {p['trigger_price']} USD" if p.get("trigger_price") else ""
            text += (f"\n\nProposition d'ordre VIRTUEL : {'acheter' if p['side'] == 'buy' else 'vendre'} {size} de "
                     f"{p['symbol']} ({p['order_type']}{price}). À confirmer dans l'application web "
                     "(page Market Intelligence) : rien n'est exécuté depuis Telegram.")
        await self.send_text(chat_id, f"{text}\n\n{DISCLAIMER}")
        if voice_reply:
            await self.bot.send_chat_action(chat_id=chat_id, action=ChatAction.RECORD_VOICE)
            await self._send_voice(chat_id, answer.answer, answer.language)

    async def _voice(self, chat_id: int, voice) -> None:
        if self.deps.transcriber is None:
            await self.send_text(chat_id, "Messages vocaux indisponibles (GROQ_API_KEY absente).")
            return
        if voice.file_size and voice.file_size > MAX_VOICE_BYTES:
            await self.send_text(chat_id, "Message vocal trop long (10 Mo maximum).")
            return
        file = await self.bot.get_file(voice.file_id)
        data = bytes(await file.download_as_bytearray())
        try:
            transcript = await self.deps.transcriber.transcribe(data, "voice.ogg")
        except Exception as exc:  # noqa: BLE001
            await self.send_text(chat_id, f"Transcription impossible : {exc}")
            return
        if not transcript.text.strip():
            await self.send_text(chat_id, "Je n'ai rien compris dans ce message vocal.")
            return
        await self.send_text(chat_id, f"Transcription : « {transcript.text.strip()} »")
        await self._ask(chat_id, transcript.text.strip(), voice_reply=True)
