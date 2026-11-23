"""Speech-to-Text avec Groq Whisper (doc 6). Modèle lu dans la configuration (GROQ_STT_MODEL).

Vérifié le 2026-11-23 avec un vrai fichier audio : `response_format="verbose_json"` renvoie `text`,
`language` (nom complet, ex. « French ») et `duration` (secondes).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

import groq

from app.services.ai.llm import LLMRateLimited, LLMUnavailable

logger = logging.getLogger("finny.stt")

# Formats acceptés par Groq (doc officielle « Speech to Text »).
ALLOWED_EXTENSIONS = {"flac", "mp3", "mp4", "mpeg", "mpga", "m4a", "ogg", "wav", "webm"}
MAX_BYTES = 10 * 1024 * 1024  # 10 Mo (limite Groq gratuite : 25 Mo) : un message vocal dure rarement plus de 2 min

# Paramètre `prompt` de Whisper (≤ 224 tokens) : oriente le vocabulaire.
# Essai réel : sans lui, « Finny » était transcrit « Fini ».
VOCABULARY_PROMPT = ("Finny, assistant financier. NVIDIA, Apple, Microsoft, ETF, S&P 500, Nasdaq, Dow Jones, "
                     "SPY, QQQ, DIA, dividende, obligation, inflation, Fed, taux d'intérêt, volatilité.")

LANGUAGE_CODES = {"french": "fr", "english": "en", "fr": "fr", "en": "en"}


class AudioRejected(ValueError):
    """Fichier refusé avant tout appel (taille, format, vide)."""


@dataclass
class Transcript:
    text: str
    language: str | None      # « fr », « en » ou None (autre langue / non fournie)
    duration_s: float | None
    model: str


def validate_audio(filename: str | None, size: int) -> str:
    """Retourne l'extension normalisée ou lève AudioRejected."""
    if size <= 0:
        raise AudioRejected("Fichier audio vide.")
    if size > MAX_BYTES:
        raise AudioRejected(f"Fichier trop volumineux (max {MAX_BYTES // (1024 * 1024)} Mo).")
    name = filename or ""
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise AudioRejected(f"Format non pris en charge ({ext or 'inconnu'}). "
                            f"Formats : {', '.join(sorted(ALLOWED_EXTENSIONS))}.")
    return ext


class GroqTranscriber:
    def __init__(self, api_key: str, model: str, *, timeout: float = 60.0, client: groq.AsyncGroq | None = None):
        self.model = model
        self._client = client or groq.AsyncGroq(api_key=api_key, timeout=timeout, max_retries=1)

    async def aclose(self) -> None:
        await self._client.close()

    async def transcribe(self, data: bytes, filename: str, language: str | None = None) -> Transcript:
        ext = validate_audio(filename, len(data))
        kwargs = {"file": (f"audio.{ext}", data), "model": self.model, "response_format": "verbose_json",
                  "temperature": 0, "prompt": VOCABULARY_PROMPT}
        if language in ("fr", "en"):
            kwargs["language"] = language  # sinon : détection automatique par Whisper
        try:
            result = await self._client.audio.transcriptions.create(**kwargs)
        except groq.RateLimitError as exc:
            retry = exc.response.headers.get("retry-after") if exc.response is not None else None
            raise LLMRateLimited(float(retry) if retry and retry.replace(".", "", 1).isdigit() else 60.0) from exc
        except groq.BadRequestError as exc:
            raise AudioRejected(f"Audio refusé par le service de transcription : {exc.message[:160]}") from exc
        except (groq.APIConnectionError, groq.APITimeoutError) as exc:
            raise LLMUnavailable("Service de transcription injoignable.") from exc
        except groq.APIStatusError as exc:
            raise LLMUnavailable(f"Service de transcription en erreur (HTTP {exc.status_code}).") from exc

        extra = result.model_extra or {}
        lang = str(extra.get("language") or "").strip().lower()
        duration = extra.get("duration")
        return Transcript(text=(result.text or "").strip(), language=LANGUAGE_CODES.get(lang),
                          duration_s=float(duration) if isinstance(duration, (int, float)) else None, model=self.model)
