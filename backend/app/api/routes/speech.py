"""Transcription des messages vocaux (Groq Whisper)."""
from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from pydantic import BaseModel

from app.api.routes.chat import IpRateLimiter, _client_ip
from app.services.ai.llm import LLMRateLimited, LLMUnavailable
from app.services.speech.stt import MAX_BYTES, AudioRejected, GroqTranscriber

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
