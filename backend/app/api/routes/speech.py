"""Transcription des messages vocaux (Groq Whisper)."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, File, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field

from app.api.routes.chat import IpRateLimiter, _client_ip
from app.services.ai.llm import LLMRateLimited, LLMUnavailable
from app.services.ai.language import detect_language
from app.services.speech.stt import MAX_BYTES, AudioRejected, GroqTranscriber
from app.services.speech.tts import GeminiSpeaker, TTSRejected

router = APIRouter(prefix="/api/speech", tags=["speech"])


class TranscriptResponse(BaseModel):
    text: str
    language: str | None
    duration_s: float | None
    model: str


@router.post("/transcribe", response_model=TranscriptResponse)
async def transcribe(request: Request, audio: UploadFile = File(...)):
    transcriber: GroqTranscriber | None = request.app.state.transcriber
    if transcriber is None:
        raise HTTPException(503, detail="Transcription non configurée (GROQ_API_KEY absente).")
    limiter: IpRateLimiter = request.app.state.speech_limiter
    limiter.check(_client_ip(request))
    data = await audio.read(MAX_BYTES + 1)  # lecture bornée : on ne charge jamais plus que la limite
    try:
        t = await transcriber.transcribe(data, audio.filename or "")
    except AudioRejected as exc:
        raise HTTPException(422, detail=str(exc)) from exc
    except LLMRateLimited as exc:
        raise HTTPException(429, detail=str(exc), headers={"Retry-After": str(int(exc.retry_after) + 1)}) from exc
    except LLMUnavailable as exc:
        raise HTTPException(503, detail=str(exc)) from exc
    if not t.text:
        raise HTTPException(422, detail="Aucune parole détectée dans l'enregistrement.")
    return TranscriptResponse(text=t.text, language=t.language, duration_s=t.duration_s, model=t.model)


# --------------------------------------------------------------------------- synthèse vocale (Phase 8)
class SynthesizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=8000)
    language: Literal["fr", "en"] | None = None


@router.post("/synthesize", response_class=Response,
             responses={200: {"content": {"audio/wav": {}}, "description": "Audio WAV (PCM 16 bits mono)"}})
async def synthesize(body: SynthesizeRequest, request: Request):
    """Lit un texte avec la voix Gemini configurée. Le texte est nettoyé (Markdown) et limité à un extrait."""
    speaker: GeminiSpeaker | None = request.app.state.speaker
    if speaker is None:
        raise HTTPException(503, detail="Synthèse vocale non configurée (GEMINI_API_KEY, GEMINI_TTS_MODEL, GEMINI_TTS_VOICE).")
    request.app.state.tts_limiter.check(_client_ip(request))
    language = body.language or detect_language(body.text)
    try:
        speech = await speaker.synthesize(body.text, language)
    except TTSRejected as exc:
        raise HTTPException(422, detail=str(exc)) from exc
    except LLMRateLimited as exc:
        raise HTTPException(429, detail="Quota de synthèse vocale atteint.",
                            headers={"Retry-After": str(int(exc.retry_after) + 1)}) from exc
    except LLMUnavailable as exc:
        raise HTTPException(503, detail=str(exc)) from exc
    return Response(content=speech.wav(), media_type="audio/wav",
                    headers={"X-Finny-Truncated": "1" if speech.truncated else "0",
                             "X-Finny-Voice": speech.voice, "Cache-Control": "no-store"})
