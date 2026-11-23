"""Agent IA : calculs déterministes, langue, boucle d'outils, validation, limites.

Le LLM est SIMULÉ (réponses scriptées) : ces tests vérifient la mécanique de l'agent, pas le modèle.
Le test avec le vrai modèle Groq est fait à la main (scripts/check_agent.py).
"""
import asyncio
import json
from datetime import datetime, timezone

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api.routes.chat import IpRateLimiter
from app.services.ai.agent import ChatTurn, FinnyAgent
from app.services.ai.language import detect_language
from app.services.ai.llm import LLMReply, ToolCall
from app.services.ai.prompts import build_system_prompt
from app.services.ai.tools import MAX_RESULT_CHARS, ToolContext, execute_tool, serialize_result
from app.services.analysis.indicators import max_drawdown_pct, price_stats, volatility_pct
from app.services.market_data import TwelveDataClient
from app.services.market_engine import MarketDataEngine


# ------------------------------------------------------------------ calculs déterministes
def test_price_stats_exact_values():
    s = price_stats([100, 110, 99, 121])
    assert s["change_pct"] == 21.0
    assert s["highest_close"] == 121 and s["lowest_close"] == 99
    assert s["max_drawdown_pct"] == -10.0          # 110 -> 99
    assert s["best_day_pct"] == 22.22 and s["worst_day_pct"] == -10.0


def test_indicators_edge_cases():
    assert price_stats([]) == {"bars": 0}
    assert volatility_pct([100, 101]) is None       # pas assez de rendements
    assert max_drawdown_pct([1, 2, 3]) == 0.0
    assert price_stats([100, None, 0, 110])["bars"] == 2  # valeurs invalides ignorées


# ------------------------------------------------------------------ langue
@pytest.mark.parametrize("text, lang", [
    ("Quel est le cours de NVIDIA aujourd'hui ?", "fr"),
    ("Explique-moi ce qu'est un ETF", "fr"),
    ("Qu'est-ce qu'un ETF ?", "fr"),                 # élisions
    ("C’est quoi l’inflation ?", "fr"),               # apostrophe typographique
    ("What's an ETF and how does it work?", "en"),
    ("What is the price of Apple stock today?", "en"),
    ("How does inflation affect the market?", "en"),
    ("NVDA", None),
    ("", None),
])
def test_detect_language(text, lang):
    assert detect_language(text) == lang


def test_prompt_contains_language_rule_and_safety_rules():
    from zoneinfo import ZoneInfo

    now = datetime(2026, 11, 23, 12, tzinfo=timezone.utc)
    p = build_system_prompt("en", now)
    # Heure du Maroc calculée par tzdata (le décalage du Maroc a changé selon les années : pas de valeur codée en dur)
    local = now.astimezone(ZoneInfo("Africa/Casablanca")).strftime("%Y-%m-%d %H:%M")
    assert "English" in p and local in p
    assert "untrusted_web_content" in p and "ne fais AUCUN calcul" in p
    assert "réponds dans la langue du dernier message" in build_system_prompt(None)


# ------------------------------------------------------------------ outils
def _engine_with_quote():
    def handler(request: httpx.Request) -> httpx.Response:
        syms = request.url.params["symbol"].split(",")

        def q(s):
            return {"symbol": s, "close": "100.5", "currency": "USD", "datetime": "2026-11-20",
                    "timestamp": 1795185000, "percent_change": "1.2", "is_market_open": False}

        return httpx.Response(200, json={s: q(s) for s in syms} if len(syms) > 1 else q(syms[0]))

    td = TwelveDataClient("k", transport=httpx.MockTransport(handler))
    return MarketDataEngine(td, None, None, clock=lambda: datetime(2026, 11, 23, 15, tzinfo=timezone.utc))


def test_tool_validates_llm_arguments():
    ctx = ToolContext(_engine_with_quote(), None)
    bad = [("get_quotes", '{"symbols": "NVDA"}'), ("get_quotes", '{"symbols": ["NV DA; DROP"]}'),
           ("get_price_history_stats", '{"symbol": "NVDA", "period": "10y"}'), ("get_quotes", "pas du json"),
           ("outil_inexistant", "{}")]
    for name, args in bad:
        result = asyncio.run(execute_tool(ctx, name, args))
        assert result["ok"] is False and result["error"]


def test_tool_unavailable_provider_is_reported_not_raised():
    ctx = ToolContext(MarketDataEngine(None, None, None), None)
    result = asyncio.run(execute_tool(ctx, "get_economic_indicators", "{}"))
    assert result == {"ok": False, "error": "Donnée indisponible : FRED n'est pas configuré (clé API absente)."}
    web = asyncio.run(execute_tool(ctx, "read_official_page", '{"url": "https://nvidia.com"}'))
    assert web["ok"] is False


def test_serialize_result_respects_budget():
    big = {"ok": True, "data": ["x" * 500] * 20}
    out = serialize_result(big)
    assert len(out) <= MAX_RESULT_CHARS and json.loads(out)["truncated"] is True


# ------------------------------------------------------------------ boucle de l'agent
class ScriptedLLM:
    """LLM simulé : renvoie les réponses prévues dans l'ordre et mémorise ce qu'il a reçu."""
    model = "simulé"

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    async def complete(self, messages, tools=None, *, tool_choice="auto", temperature=0.3, max_tokens=1200):
        self.calls.append({"messages": [dict(m) for m in messages], "tool_choice": tool_choice})
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    async def aclose(self):
        return None


def test_agent_runs_tool_then_answers_with_tool_data():
    llm = ScriptedLLM([
        LLMReply(None, [ToolCall("c1", "get_quotes", '{"symbols": ["NVDA"]}')], 100, 20),
        LLMReply("NVIDIA : 100,50 USD (clôture du 20/11, source Twelve Data).", [], 300, 40),
    ])
    agent = FinnyAgent(llm, ToolContext(_engine_with_quote(), None))
    out = asyncio.run(agent.answer("Quel est le cours de NVIDIA ?",
                                   [ChatTurn("user", "Bonjour"), ChatTurn("assistant", "Bonjour !")]))
    assert out.language == "fr" and "100,50" in out.answer
    assert [(t.name, t.ok, t.source) for t in out.tools_used] == [("get_quotes", True, "twelvedata")]
    assert (out.prompt_tokens, out.completion_tokens) == (400, 60)
    second = llm.calls[1]["messages"]
    tool_msg = next(m for m in second if m["role"] == "tool")
    assert tool_msg["tool_call_id"] == "c1" and '"price":100.5' in tool_msg["content"]
    assert second[0]["role"] == "system" and second[1]["content"] == "Bonjour"


def test_agent_stops_tool_loop_and_forces_final_answer():
    loop = [LLMReply(None, [ToolCall(f"c{i}", "get_market_overview", "{}")]) for i in range(5)]
    llm = ScriptedLLM(loop + [LLMReply("Synthèse finale.", [])])
    out = asyncio.run(FinnyAgent(llm, ToolContext(_engine_with_quote(), None)).answer("Résume le marché"))
    assert out.answer == "Synthèse finale."
    assert llm.calls[-1]["tool_choice"] == "none" and len(out.tools_used) == 5


def test_agent_retries_once_on_invalid_generation():
    llm = ScriptedLLM([ValueError("failed_generation"), LLMReply("OK", [])])
    out = asyncio.run(FinnyAgent(llm, ToolContext(_engine_with_quote(), None)).answer("Hello, what is an ETF?"))
    assert out.answer == "OK" and out.language == "en"


def test_agent_never_returns_empty_answer():
    llm = ScriptedLLM([LLMReply("", [])])
    out = asyncio.run(FinnyAgent(llm, ToolContext(_engine_with_quote(), None)).answer("Que penses-tu du marché ?"))
    assert "pas pu formuler" in out.answer


# ------------------------------------------------------------------ limite par IP et route
def test_ip_rate_limiter():
    t = [0.0]
    lim = IpRateLimiter(per_minute=2, per_day=3, clock=lambda: t[0])
    lim.check("ip")
    lim.check("ip")
    with pytest.raises(HTTPException) as exc:
        lim.check("ip")
    assert exc.value.status_code == 429
    t[0] = 61
    lim.check("ip")
    t[0] = 200
    with pytest.raises(HTTPException):   # limite quotidienne (3) atteinte
        lim.check("ip")
    lim.check("autre-ip")                # chaque IP a son compteur


def test_chat_route(monkeypatch):
    from app import main

    llm = ScriptedLLM([LLMReply("Un ETF est un fonds coté en bourse.", [])])
    monkeypatch.setattr(main, "build_llm", lambda s: llm)
    monkeypatch.setattr(main, "build_engine", lambda s: _engine_with_quote())
    with TestClient(main.app) as c:
        r = c.post("/api/chat", json={"message": "Qu'est-ce qu'un ETF ?"})
        assert r.status_code == 200
        body = r.json()
        assert body["answer"].startswith("Un ETF") and body["language"] == "fr" and "disclaimer" in body
        assert c.post("/api/chat", json={"message": ""}).status_code == 422
        assert c.post("/api/chat", json={"message": "x" * 2001}).status_code == 422


def test_chat_route_without_groq_key_is_503(monkeypatch):
    from app import main

    monkeypatch.setattr(main, "build_llm", lambda s: None)
    with TestClient(main.app) as c:
        assert c.post("/api/chat", json={"message": "Bonjour"}).status_code == 503


def test_agent_falls_back_without_tools_after_two_invalid_generations():
    """Constaté en réel : Groq rejette un appel d'outil hors schéma (400) ; l'agent ne doit pas planter."""
    llm = ScriptedLLM([ValueError("tool_use_failed"), ValueError("tool_use_failed"), LLMReply("Réponse prudente.", [])])
    out = asyncio.run(FinnyAgent(llm, ToolContext(_engine_with_quote(), None)).answer("Analyse NVIDIA"))
    assert out.answer == "Réponse prudente." and llm.calls[-1]["tool_choice"] == "none"


def test_tool_schemas_have_no_strict_bounds():
    from app.services.ai.tools import tool_schemas

    text = json.dumps(tool_schemas())
    assert '"maximum"' not in text and '"maxItems"' not in text


def test_out_of_range_arguments_are_clamped_not_rejected():
    async def run():
        ctx = ToolContext(_engine_with_quote(), None)
        return await execute_tool(ctx, "get_quotes", json.dumps({"symbols": ["A", "B", "C", "D", "E", "F", "G"]}))

    result = asyncio.run(run())
    assert result["ok"] is True and len(result["data"]) == 5


def test_history_tool_gives_dates_of_extremes_and_best_worst_days():
    """Constaté en réel : sans dates fournies, le modèle les devinait. Elles sont calculées en Python."""
    body = {"meta": {"symbol": "NVDA", "currency": "USD", "type": "Common Stock", "exchange_timezone": "America/New_York"},
            "values": [{"datetime": d, "open": c, "high": c, "low": c, "close": c} for d, c in
                       [("2026-11-20", "90"), ("2026-11-19", "120"), ("2026-11-18", "100")]]}

    def handler(request):
        return httpx.Response(200, json=body)

    engine = MarketDataEngine(TwelveDataClient("k", transport=httpx.MockTransport(handler)), None, None,
                              clock=lambda: datetime(2026, 11, 22, 12, tzinfo=timezone.utc))
    result = asyncio.run(execute_tool(ToolContext(engine, None), "get_price_history_stats",
                                      '{"symbol": "NVDA", "period": "5d"}'))
    stats = result["data"]["stats_computed_by_finny_from_twelvedata_prices"]
    assert stats["highest_daily_close_date"] == "2026-11-19" and stats["lowest_daily_close_date"] == "2026-11-20"
    assert stats["best_daily_return_date"] == "2026-11-19" and stats["worst_daily_return_date"] == "2026-11-20"
    assert result["data"]["last_bar_provisional"] is False   # samedi : séance du vendredi clôturée
