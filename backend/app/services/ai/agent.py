"""Agent central unique de Finny (doc 6 : pas d'architecture multi-agents).

Boucle : le LLM demande des outils -> le backend les exécute (validation, provenance) -> le LLM rédige.
Le LLM ne voit les données qu'à travers les outils et ne calcule rien lui-même.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Literal, Protocol

from .language import detect_language
from .llm import LLMReply
from .prompts import build_system_prompt
from .tools import ToolContext, execute_tool, serialize_result, tool_schemas

logger = logging.getLogger("finny.agent")

MAX_TOOL_ROUNDS = 5
MAX_HISTORY = 6            # derniers messages conservés (budget de tokens)
MAX_HISTORY_CHARS = 1500   # par message d'historique
MAX_PROPOSALS = 2          # propositions d'ordres virtuels par réponse
MAX_ALLOCATIONS = 2        # allocations Finny Guard par réponse (une correction possible après un REJECTED)


class LLM(Protocol):
    model: str

    async def complete(self, messages: list[dict], tools: list[dict] | None = None, *, tool_choice: str = "auto",
                       temperature: float = 0.3, max_tokens: int | None = None) -> LLMReply: ...


@dataclass
class ChatTurn:
    role: Literal["user", "assistant"]
    content: str


@dataclass
class ToolTrace:
    name: str
    arguments: dict
    ok: bool
    source: str | None
    error: str | None = None


@dataclass
class AgentAnswer:
    answer: str
    language: str | None
    model: str
    tools_used: list[ToolTrace] = field(default_factory=list)
    proposals: list[dict] = field(default_factory=list)  # ordres virtuels PROPOSÉS, à confirmer par l'utilisateur
    allocations: list[dict] = field(default_factory=list)  # {proposal, decision} : décision du Risk Engine
    prompt_tokens: int = 0
    completion_tokens: int = 0


def _source_of(result: dict) -> str | None:
    if result.get("source"):
        return str(result["source"])
    data = result.get("data")
    if isinstance(data, dict):
        return data.get("source")
    if isinstance(data, list) and data and isinstance(data[0], dict):
        return data[0].get("source")
    return None


def _safe_args(raw: str | None) -> dict:
    try:
        value = json.loads(raw or "{}")
        return value if isinstance(value, dict) else {}
    except ValueError:
        return {}


class FinnyAgent:
    def __init__(self, llm: LLM, tools_ctx: ToolContext):
        self.llm = llm
        self.ctx = tools_ctx

    async def _complete(self, messages: list[dict], **kwargs) -> LLMReply:
        try:
            return await self.llm.complete(messages, **kwargs)
        except ValueError:
            # Appel d'outil refusé (400 tool_use_failed) : un nouvel essai, plus déterministe.
            logger.info("Génération invalide, nouvel essai à température 0")
        try:
            return await self.llm.complete(messages, **{**kwargs, "temperature": 0.0})
        except ValueError:
            if kwargs.get("tool_choice") == "none":
                raise
            # Dernier recours : réponse sans outil, avec les données déjà obtenues (pas de plantage).
            logger.warning("Génération invalide deux fois : réponse finale sans outil")
            return await self.llm.complete(messages, **{**kwargs, "tool_choice": "none", "temperature": 0.0})

    async def answer(self, message: str, history: list[ChatTurn] | None = None) -> AgentAnswer:
        language = detect_language(message)
        messages: list[dict] = [{"role": "system", "content": build_system_prompt(language)}]
        for turn in (history or [])[-MAX_HISTORY:]:
            messages.append({"role": turn.role, "content": turn.content[:MAX_HISTORY_CHARS]})
        messages.append({"role": "user", "content": message})

        result = AgentAnswer(answer="", language=language, model=self.llm.model)
        tools = tool_schemas()
        for _round in range(MAX_TOOL_ROUNDS):
            reply = await self._complete(messages, tools=tools, tool_choice="auto")
            result.prompt_tokens += reply.prompt_tokens
            result.completion_tokens += reply.completion_tokens
            if not reply.tool_calls:
                result.answer = (reply.content or "").strip()
                break
            # Message de l'assistant avec ses appels d'outils (sans le raisonnement interne : économie de tokens).
            messages.append({"role": "assistant", "content": reply.content or "", "tool_calls": [
                {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
                for c in reply.tool_calls]})
            for call in reply.tool_calls:  # séquentiel : gpt-oss ne gère pas les appels parallèles
                outcome = await execute_tool(self.ctx, call.name, call.arguments)
                result.tools_used.append(ToolTrace(call.name, _safe_args(call.arguments), bool(outcome.get("ok")),
                                                   _source_of(outcome), outcome.get("error")))
                if outcome.get("ok") and isinstance(outcome.get("proposal"), dict):
                    if len(result.proposals) < MAX_PROPOSALS:
                        result.proposals.append(outcome["proposal"])
                    else:
                        outcome = {"ok": False, "error": f"Au plus {MAX_PROPOSALS} propositions par réponse."}
                if outcome.get("ok") and isinstance(outcome.get("allocation_proposal"), dict):
                    if len(result.allocations) < MAX_ALLOCATIONS:
                        result.allocations.append({"proposal": outcome["allocation_proposal"],
                                                   "decision": outcome["decision"]})
                    else:
                        outcome = {"ok": False, "error": f"Au plus {MAX_ALLOCATIONS} allocations par réponse."}
                messages.append({"role": "tool", "tool_call_id": call.id, "name": call.name,
                                 "content": serialize_result(outcome)})
        else:
            # Trop d'appels d'outils : on demande une réponse finale avec les données déjà obtenues.
            reply = await self._complete(messages, tools=tools, tool_choice="none")
            result.prompt_tokens += reply.prompt_tokens
            result.completion_tokens += reply.completion_tokens
            result.answer = (reply.content or "").strip()

        if not result.answer:
            result.answer = ("Je n'ai pas pu formuler de réponse fiable avec les données disponibles."
                             if language != "en" else "I could not produce a reliable answer with the available data.")
        return result
