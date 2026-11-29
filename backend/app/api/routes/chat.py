"""Route de conversation avec l'agent Finny."""
from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.config import get_settings
from app.services.ai.agent import ChatTurn, FinnyAgent
from app.services.ai.llm import LLMRateLimited, LLMUnavailable
from app.services.guard.schemas import AllocationProposal

router = APIRouter(prefix="/api", tags=["chat"])


class HistoryItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[HistoryItem] = Field(default_factory=list, max_length=20)


class ToolUsed(BaseModel):
    name: str
    ok: bool
    source: str | None
    error: str | None = None


class OrderProposal(BaseModel):
    """Ordre virtuel PROPOSÉ par l'agent : rien n'est exécuté tant que l'utilisateur ne confirme pas."""
    symbol: str
    side: Literal["buy", "sell"]
    order_type: Literal["market", "limit", "stop_loss", "take_profit"]
    quantity: float | None = None
    amount: float | None = None
    trigger_price: float | None = None
    rationale: str
    portfolio_id: int | None = None


class AllocationResult(BaseModel):
    """Allocation proposée par l'agent, avec la décision du Risk Engine (jamais celle du LLM)."""
    proposal: AllocationProposal
    decision: dict


class ChatResponse(BaseModel):
    answer: str
    language: str | None
    model: str
    tools_used: list[ToolUsed]
    proposals: list[OrderProposal] = Field(default_factory=list)
    allocations: list[AllocationResult] = Field(default_factory=list)
    disclaimer: str = "Contenu éducatif, pas un conseil en investissement. Aucune transaction réelle."


class IpRateLimiter:
    """Limite par adresse IP (mémoire) : protège le quota Groq gratuit tant qu'il n'y a pas d'authentification."""

    def __init__(self, per_minute: int, per_day: int, clock=time.monotonic):
        self.per_minute, self.per_day, self._clock = per_minute, per_day, clock
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = self._clock()
        hits = self._hits[key]
        while hits and now - hits[0] >= 86_400:
            hits.popleft()
        if len(hits) >= self.per_day:
            raise HTTPException(429, detail="Limite quotidienne de questions atteinte.",
                                headers={"Retry-After": str(int(86_400 - (now - hits[0])) + 1)})
        recent = [t for t in hits if now - t < 60]
        if len(recent) >= self.per_minute:
            raise HTTPException(429, detail="Trop de questions en une minute, patientez un instant.",
                                headers={"Retry-After": str(int(60 - (now - recent[0])) + 1)})
        hits.append(now)


def _client_ip(request: Request) -> str:
    # Render place l'IP réelle du visiteur dans X-Forwarded-For (premier élément).
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "inconnu")


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatRequest, request: Request):
    agent: FinnyAgent | None = request.app.state.agent
    if agent is None:
        raise HTTPException(503, detail="Agent IA non configuré (GROQ_API_KEY absente).")
    limiter: IpRateLimiter = request.app.state.chat_limiter
    limiter.check(_client_ip(request))
    try:
        result = await agent.answer(body.message, [ChatTurn(h.role, h.content) for h in body.history])
    except LLMRateLimited as exc:
        raise HTTPException(429, detail=str(exc), headers={"Retry-After": str(int(exc.retry_after) + 1)}) from exc
    except LLMUnavailable as exc:
        raise HTTPException(503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(502, detail="Le modèle n'a pas produit de réponse valide, réessayez.") from exc
    return ChatResponse(
        answer=result.answer, language=result.language, model=result.model,
        tools_used=[ToolUsed(name=t.name, ok=t.ok, source=t.source, error=t.error) for t in result.tools_used],
        proposals=[OrderProposal(**p) for p in result.proposals],
        allocations=[AllocationResult(**a) for a in result.allocations],
    )


def build_chat_limiter() -> IpRateLimiter:
    s = get_settings()
    return IpRateLimiter(s.chat_per_minute, s.chat_per_day)
