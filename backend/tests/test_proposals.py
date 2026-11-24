"""Tests de la Phase 6b : simulation assistée par l'IA (propositions d'ordres à CONFIRMER).

LLM simulé (réponses scriptées) et base SQLite en mémoire : aucune donnée réelle.
"""
import asyncio
import json
from contextlib import contextmanager
from decimal import Decimal as D

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.models import Base, DataSource, DecidedBy, OrderSide, OrderType
from app.services.ai.agent import FinnyAgent
from app.services.ai.llm import LLMReply, ToolCall
from app.services.ai.tools import ToolContext, execute_tool
from app.services.simulator import service as svc
from app.services.simulator.rules import Costs
from tests.test_agent import ScriptedLLM, _engine_with_quote
from tests.test_engine import NOW, engine_with
from tests.test_simulator import TABLES, quote_route  # noqa: F401  (enregistre aussi les adaptations SQLite)

VALID = {"symbol": "aapl", "side": "buy", "order_type": "limit", "amount": 20, "trigger_price": 95,
         "rationale": "Risque : forte volatilité récente. Achat limité, taille modeste."}


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def db_factory():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine, tables=TABLES)
    with Session(engine) as s, s.begin():
        s.add(DataSource(code="twelvedata", name="Twelve Data"))

    @contextmanager
    def scope():
        with Session(engine, expire_on_commit=False) as s, s.begin():
            yield s
    return scope


# ------------------------------------------------------------------ outil de proposition (sans effet)
def test_proposal_tool_returns_proposal_and_never_places_an_order(db_factory):
    ctx = ToolContext(_engine_with_quote(), None, db=db_factory)
    out = run(execute_tool(ctx, "propose_virtual_order", json.dumps(VALID)))
    assert out["ok"] is True and out["proposal"]["symbol"] == "AAPL" and out["proposal"]["amount"] == 20
    assert "Aucun ordre n'a été passé" in out["note"]
    with db_factory() as s:
        assert svc.orders(s, svc.list_portfolios(s)[0]) == []


@pytest.mark.parametrize("change", [
    {"side": "hold"},
    {"order_type": "stop_loss"},                       # stop loss à l'achat
    {"amount": None},                                  # ni quantité ni montant
    {"quantity": 1},                                   # les deux
    {"trigger_price": None},                           # limite sans prix
    {"rationale": "ok"},                               # justification absente
    {"amount": -5},
    {"symbol": "AAPL;DROP"},
])
def test_proposal_tool_validates(change):
    args = {**VALID, **change}
    out = run(execute_tool(ToolContext(_engine_with_quote(), None), "propose_virtual_order", json.dumps(args)))
    assert out["ok"] is False


def test_portfolio_tool_is_read_only_and_needs_db(db_factory):
    out = run(execute_tool(ToolContext(_engine_with_quote(), None), "get_virtual_portfolio", "{}"))
    assert out["ok"] is False and "base de données" in out["error"]
    ctx = ToolContext(_engine_with_quote(), None, db=db_factory)
    out = run(execute_tool(ctx, "get_virtual_portfolio", "{}"))
    assert out["ok"] is True and out["data"]["cash"] == 100.0 and out["data"]["positions"] == []


# ------------------------------------------------------------------ agent
def test_agent_returns_proposals_and_caps_them():
    calls = [ToolCall(f"c{i}", "propose_virtual_order", json.dumps(VALID)) for i in range(3)]
    llm = ScriptedLLM([LLMReply(None, calls, 10, 10), LLMReply("Voici une proposition à confirmer.", [])])
    out = run(FinnyAgent(llm, ToolContext(_engine_with_quote(), None)).answer("Propose-moi un achat"))
    assert len(out.proposals) == 2
    assert [t.ok for t in out.tools_used] == [True, True, True]  # la 3e est refusée côté LLM, pas en erreur d'outil
    third = json.loads(llm.calls[-1]["messages"][-1]["content"])
    assert third["ok"] is False and "Au plus 2" in third["error"]


def test_chat_route_exposes_proposals(monkeypatch):
    from app import main

    llm = ScriptedLLM([LLMReply(None, [ToolCall("c1", "propose_virtual_order", json.dumps(VALID))]),
                       LLMReply("Proposition prudente, à confirmer.", [])])
    monkeypatch.setattr(main, "build_llm", lambda s: llm)
    monkeypatch.setattr(main, "build_engine", lambda s: _engine_with_quote())
    with TestClient(main.app) as c:
        body = c.post("/api/chat", json={"message": "Que proposes-tu ?"}).json()
    assert body["proposals"][0]["order_type"] == "limit" and body["proposals"][0]["trigger_price"] == 95


# ------------------------------------------------------------------ confirmation par l'utilisateur
def test_confirmed_ai_order_keeps_origin_and_rationale(db_factory):
    eng = engine_with(td={"/quote": quote_route({"AAPL": 100})})
    with db_factory() as s:
        pid = svc.list_portfolios(s)[0].id
        req = svc.OrderRequest(symbol="AAPL", side=OrderSide.BUY, order_type=OrderType.LIMIT, amount=D("20"),
                               trigger_price=D("95"), decided_by=DecidedBy.AI, reason=VALID["rationale"])
        order = run(svc.place_order(s, eng, pid, req, Costs(), NOW))
        assert order.decided_by is DecidedBy.AI and order.reason.startswith("Risque")
