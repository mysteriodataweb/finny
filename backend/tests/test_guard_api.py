"""Routes /api/guard : le moteur décide, la requête ne peut pas contenir de décision."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.test_reports_auth import secured  # noqa: F401  (fixture réutilisée)
from tests.test_risk_engine import ACCEPTED, REJECTED, alloc

client = TestClient(app)  # sans lifespan : aucune base, aucun fournisseur


def evaluate(allocations, **extra):
    return client.post("/api/guard/evaluate", json={"allocations": allocations, **extra})


def test_policy():
    body = client.get("/api/guard/policy").json()
    assert body == {"assets": ["BTC", "ETH", "SP500_ETF", "CASH"], "cash_asset": "CASH", "total_bps": 10_000,
                    "max_asset_bps": 3_000, "initial_capital_usd": 1_000}


def test_reference_cases():
    ok, ko = evaluate(ACCEPTED), evaluate(REJECTED)
    assert ok.status_code == ko.status_code == 200
    assert ok.json()["status"] == "APPROVED" and ok.json()["reasons"] == []
    assert ko.json()["status"] == "REJECTED"
    assert [r["asset"] for r in ko.json()["reasons"]] == ["BTC", "SP500_ETF"]


@pytest.mark.parametrize("bad, code", [
    ([], "EMPTY_ALLOCATION"), (None, "INVALID_LINE"), ({"BTC": 10_000}, "INVALID_LINE"), (["BTC"], "INVALID_LINE"),
    (alloc(("BTC", "2500")), "INVALID_BPS"), (alloc(("CASH", 10_000.0)), "INVALID_BPS"),
    (alloc(("CASH", True)), "INVALID_BPS"), (alloc(("CASH", 2**70)), "INVALID_BPS"),
])
def test_bad_input_is_an_explained_rejection(bad, code):
    r = evaluate(bad)
    assert r.status_code == 200 and r.json()["status"] == "REJECTED"
    assert code in [x["code"] for x in r.json()["reasons"]]


@pytest.mark.parametrize("extra", [{"approved": True}, {"status": "APPROVED"}])
def test_request_cannot_carry_a_decision(extra):
    assert evaluate(REJECTED, **extra).status_code == 422


def test_invalid_unicode_does_not_crash():
    r = client.post("/api/guard/evaluate", headers={"Content-Type": "application/json"},
                    content=r'{"allocations": [{"asset": "\ud800", "bps": 10000}]}')
    assert r.status_code == 200 and r.json()["status"] == "REJECTED"


def test_routes_are_private_when_auth_is_enabled(secured):  # noqa: F811
    with secured() as c:
        assert c.get("/api/guard/policy").status_code == 401
        assert c.post("/api/guard/evaluate", json={"allocations": ACCEPTED}).status_code == 401
