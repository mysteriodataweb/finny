"""Client LLM (Groq). Le modèle vient de la configuration (.env), jamais d'une fonction métier."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

import groq

logger = logging.getLogger("finny.llm")


class LLMUnavailable(Exception):
    pass


class LLMRateLimited(Exception):
    def __init__(self, retry_after: float):
        super().__init__(f"Quota Groq atteint, réessayer dans {retry_after:.0f} s.")
        self.retry_after = retry_after


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str


@dataclass
class LLMReply:
    content: str | None
    tool_calls: list[ToolCall] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0


class GroqLLM:
    def __init__(self, api_key: str, model: str, *, reasoning_effort: str | None = "medium", timeout: float = 60.0,
                 max_output_tokens: int = 2500, client: groq.AsyncGroq | None = None):
        self.model = model
        self.max_output_tokens = max_output_tokens
        self.reasoning_effort = reasoning_effort
        self._client = client or groq.AsyncGroq(api_key=api_key, timeout=timeout, max_retries=1)

    async def aclose(self) -> None:
        await self._client.close()

    async def complete(self, messages: list[dict], tools: list[dict] | None = None, *, tool_choice: str = "auto",
                       temperature: float = 0.3, max_tokens: int | None = None) -> LLMReply:
        kwargs: dict[str, Any] = {"model": self.model, "messages": messages, "temperature": temperature,
                                  "max_completion_tokens": max_tokens or self.max_output_tokens}
        if tools:
            kwargs.update(tools=tools, tool_choice=tool_choice)
        if self.reasoning_effort and self.model.startswith("openai/gpt-oss"):
            kwargs["reasoning_effort"] = self.reasoning_effort
        try:
            response = await self._client.chat.completions.create(**kwargs)
        except groq.RateLimitError as exc:
            retry = exc.response.headers.get("retry-after") if exc.response is not None else None
            raise LLMRateLimited(float(retry) if retry and retry.replace(".", "", 1).isdigit() else 60.0) from exc
        except groq.BadRequestError as exc:
            # Doc Groq : appel d'outil mal formé -> 400 « failed_generation ». L'agent réessaie une fois.
            raise ValueError(f"Requête refusée par le modèle : {exc.message[:200]}") from exc
        except (groq.APIConnectionError, groq.APITimeoutError) as exc:
            raise LLMUnavailable("Service Groq injoignable.") from exc
        except groq.APIStatusError as exc:
            logger.warning("Groq HTTP %s", exc.status_code)
            raise LLMUnavailable(f"Service Groq en erreur (HTTP {exc.status_code}).") from exc

        message = response.choices[0].message
        calls = [ToolCall(c.id, c.function.name, c.function.arguments) for c in (message.tool_calls or [])]
        usage = response.usage
        return LLMReply(content=message.content, tool_calls=calls,
                        prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                        completion_tokens=getattr(usage, "completion_tokens", 0) or 0)
