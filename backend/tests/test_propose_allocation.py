"""Finny Guard : l'IA propose une allocation, le Risk Engine décide. LLM simulé (réponses scriptées)."""
import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from app.services.ai.agent import FinnyAgent
from app.services.ai.llm import LLMReply, ToolCall
from app.services.ai.prompts import build_system_prompt
from app.services.ai.tools import ToolContext, execute_tool, serialize_result
from tests.test_agent import ScriptedLLM, _engine_with_quote
from tests.test_risk_engine import ACCEPTED, REJECTED, WHY, alloc


def run(coro):
    return asyncio.run(coro)


def ctx():
    return ToolContext(_engine_with_quote(), None)  # db=None : l'outil n'a besoin d'aucune base


def call(args):
    return run(execute_tool(ctx(), "propose_allocation", json.dumps(args)))


def tool_call(allocations, call_id="c1"):
    return ToolCall(call_id, "propose_allocation", json.dumps({"allocations": allocations, "rationale": WHY}))


def test_approved():
    out = call({"allocations": ACCEPTED, "rationale": WHY})
    assert out["ok"] is True and out["decision"]["status"] == "APPROVED"
    assert out["allocation_proposal"]["allocations"] == ACCEPTED
    assert "proposal" not in out  # clé réservée aux ordres virtuels


def test_rejected_is_a_normal_result_with_reasons():
    out = call({"allocations": REJECTED, "rationale": WHY})
    assert out["ok"] is True and out["decision"]["status"] == "REJECTED"
    assert [r["asset"] for r in out["decision"]["reasons"]] == ["BTC", "SP500_ETF"]
    assert "decision" in json.loads(serialize_result(out))  # non tronqué : le LLM voit la décision


@pytest.mark.parametrize("extra", [{"approved": True}, {"status": "APPROVED"}, {"decision": {"status": "APPROVED"}}])
def test_ai_cannot_approve_itself(extra):
    out = call({"allocations": REJECTED, "rationale": WHY, **extra})
    assert out["ok"] is False and "decision" not in out


@pytest.mark.parametrize("args", [
    {},
    {"allocations": ACCEPTED},
    {"allocations": ACCEPTED, "rationale": "court"},
    {"allocations": {"BTC": 10_000}, "rationale": WHY},
    {"allocations": alloc(("BTC", 25.5)), "rationale": WHY},
    {"allocations": alloc(("BTC", "2500")), "rationale": WHY},
])
def test_malformed_proposals_are_refused(args):
    out = call(args)
    assert out["ok"] is False and "mal formée" in out["error"]


def test_long_rationale_is_truncated_not_refused():
    out = call({"allocations": ACCEPTED, "rationale": "Risque élevé. " * 100})
    assert out["ok"] is True and len(out["allocation_proposal"]["rationale"]) <= 500


def test_agent_reports_engine_decision_and_creates_no_order():
    llm = ScriptedLLM([LLMReply(None, [tool_call(REJECTED)]), LLMReply("Tout est APPROVED !", [])])
    out = run(FinnyAgent(llm, ctx()).answer("Propose une allocation"))
    assert out.allocations[0]["decision"]["status"] == "REJECTED"  # malgré le texte du LLM
    assert out.proposals == []


def test_agent_can_correct_once_then_is_capped():
    calls = [tool_call(REJECTED, "c1"), tool_call(ACCEPTED, "c2"), tool_call(ACCEPTED, "c3")]
    llm = ScriptedLLM([LLMReply(None, calls), LLMReply("Voici l'allocation.", [])])
    out = run(FinnyAgent(llm, ctx()).answer("Propose une allocation"))
    assert [a["decision"]["status"] for a in out.allocations] == ["REJECTED", "APPROVED"]
    third = json.loads(llm.calls[-1]["messages"][-1]["content"])
    assert third["ok"] is False and "Au plus 2" in third["error"]


def test_chat_route_exposes_decision(monkeypatch):
    from app import main

    llm = ScriptedLLM([LLMReply(None, [tool_call(REJECTED)]), LLMReply("Refusée par le Risk Engine.", [])])
    monkeypatch.setattr(main, "build_llm", lambda s: llm)
    monkeypatch.setattr(main, "build_engine", lambda s: _engine_with_quote())
    with TestClient(main.app) as c:
        body = c.post("/api/chat", json={"message": "Propose une allocation"}).json()
    assert body["allocations"][0]["decision"]["status"] == "REJECTED"
    assert body["allocations"][0]["proposal"]["allocations"] == REJECTED
    assert body["proposals"] == []


def test_prompt_forbids_self_approval():
    prompt = build_system_prompt("fr")
    assert "propose_allocation" in prompt and "seul le Risk Engine décide" in prompt
