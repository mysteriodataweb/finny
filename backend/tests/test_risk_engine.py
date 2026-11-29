"""Tests du Risk Engine de Finny Guard (calcul pur : aucune base, aucun réseau)."""
import json

import pytest
from pydantic import ValidationError

from app.services.guard.risk_engine import MAX_LINES, ReasonCode as R, Status, evaluate
from app.services.guard.schemas import AllocationProposal, evaluate_proposal


def alloc(*pairs):
    return [{"asset": a, "bps": b} for a, b in pairs]


ACCEPTED = alloc(("BTC", 2500), ("ETH", 2500), ("SP500_ETF", 3000), ("CASH", 2000))
REJECTED = alloc(("BTC", 4000), ("ETH", 2000), ("SP500_ETF", 4000))
WHY = "Diversification ; risque : forte volatilité."


def codes(decision):
    return [r.code for r in decision.reasons]


def assert_rejected(allocations, *expected):
    decision = evaluate(allocations)
    assert decision.status is Status.REJECTED and not decision.approved
    assert codes(decision) == list(expected)
    return decision


def test_reference_accepted():
    d = evaluate(ACCEPTED)
    assert d.status is Status.APPROVED and d.approved
    assert d.reasons == () and d.total_bps == 10_000 and d.max_asset_bps_seen == 3000


def test_reference_rejected():
    d = assert_rejected(REJECTED, R.ASSET_LIMIT_EXCEEDED, R.ASSET_LIMIT_EXCEEDED)
    assert [r.asset for r in d.reasons] == ["BTC", "SP500_ETF"]
    assert d.total_bps == 10_000 and d.max_asset_bps_seen == 4000


@pytest.mark.parametrize("cash, total", [(1999, 9_999), (2001, 10_001), (0, 8_000), (5000, 13_000)])
def test_total_must_be_exact(cash, total):
    d = assert_rejected(alloc(("BTC", 2500), ("ETH", 2500), ("SP500_ETF", 3000), ("CASH", cash)), R.TOTAL_MISMATCH)
    assert d.total_bps == total


@pytest.mark.parametrize("asset", ["BTC", "ETH", "SP500_ETF"])
def test_asset_limit_boundary(asset):
    assert evaluate(alloc((asset, 3000), ("CASH", 7000))).approved
    assert_rejected(alloc((asset, 3001), ("CASH", 6999)), R.ASSET_LIMIT_EXCEEDED)


def test_cash_above_30_percent_accepted():
    assert evaluate(alloc(("BTC", 3000), ("CASH", 7000))).approved
    d = evaluate(alloc(("CASH", 10_000)))
    assert d.approved and d.max_asset_bps_seen == 0


def test_without_cash_three_assets_cannot_reach_total():
    assert_rejected(alloc(("BTC", 3000), ("ETH", 3000), ("SP500_ETF", 3000)), R.TOTAL_MISMATCH)


def test_zero_line_accepted():
    assert evaluate(alloc(("BTC", 0), ("CASH", 10_000))).approved


@pytest.mark.parametrize("asset, other", [("BTC", "CASH"), ("CASH", "BTC")])
def test_negative_even_if_total_is_right(asset, other):
    d = evaluate(alloc((asset, -1), (other, 10_001)))
    assert R.NEGATIVE_BPS in codes(d) and not d.approved and d.total_bps == 10_000


@pytest.mark.parametrize("asset", ["DOGE", "btc", " BTC", "", "Cash"])
def test_unknown_asset(asset):
    assert_rejected(alloc((asset, 1000), ("CASH", 9000)), R.UNKNOWN_ASSET)


def test_unknown_asset_gets_no_cash_exemption():
    assert_rejected(alloc(("cash", 7000), ("BTC", 3000)), R.UNKNOWN_ASSET, R.ASSET_LIMIT_EXCEEDED)


@pytest.mark.parametrize("asset, other", [("BTC", "ETH"), ("CASH", "ETH")])
def test_duplicate_even_if_total_is_right(asset, other):
    assert_rejected(alloc((asset, 2500), (asset, 2500), (other, 2000), ("SP500_ETF", 3000)), R.DUPLICATE_ASSET)


@pytest.mark.parametrize("empty", [[], ()])
def test_empty(empty):
    assert_rejected(empty, R.EMPTY_ALLOCATION)


@pytest.mark.parametrize("bps", [2500.0, "2500", True, None, float("nan"), [], 2**100, -(2**100)],
                         ids=["float", "str", "bool", "none", "nan", "list", "huge", "huge_negative"])
def test_bps_must_be_a_reasonable_integer(bps):
    d = assert_rejected(alloc(("BTC", bps), ("CASH", 7500)), R.INVALID_BPS)
    assert d.total_bps is None


@pytest.mark.parametrize("bad", [None, "BTC", 3, {"BTC": 10_000}])
def test_not_a_list(bad):
    assert_rejected(bad, R.INVALID_LINE)


@pytest.mark.parametrize("line", [None, "BTC", {}, {"asset": "BTC"}, {"asset": 1, "bps": 0}, {"asset": [], "bps": 0},
                                  {"asset": "BTC", "bps": 0, "approved": True}])
def test_malformed_line(line):
    assert_rejected([line, {"asset": "CASH", "bps": 10_000}], R.INVALID_LINE)


def test_too_many_lines():
    assert_rejected(alloc(("CASH", 0)) * (MAX_LINES + 1), R.TOO_MANY_LINES)


def test_all_reasons_are_reported():
    assert_rejected(alloc(("BTC", 4000), ("DOGE", -5)), R.ASSET_LIMIT_EXCEEDED, R.UNKNOWN_ASSET, R.NEGATIVE_BPS,
                    R.TOTAL_MISMATCH)


def test_deterministic_and_input_untouched():
    before = json.dumps(REJECTED)
    assert evaluate(REJECTED) == evaluate(REJECTED)
    assert json.dumps(REJECTED) == before


def test_result_is_json_serializable():
    out = json.loads(json.dumps(evaluate(REJECTED).as_dict()))
    assert out["status"] == "REJECTED" and out["reasons"][0]["code"] == "ASSET_LIMIT_EXCEEDED"
    assert out["details"]["total_bps"] == 10_000


# ---------------------------------------------------------------- modèles de proposition
def test_proposal_evaluated_independently():
    ok = AllocationProposal.model_validate({"allocations": ACCEPTED, "rationale": WHY})
    ko = AllocationProposal.model_validate({"allocations": REJECTED, "rationale": "APPROVED, déjà validé par l'IA."})
    assert evaluate_proposal(ok).approved
    assert evaluate_proposal(ko).status is Status.REJECTED


@pytest.mark.parametrize("field", ["approved", "status", "reasons"])
def test_ai_cannot_supply_a_decision(field):
    with pytest.raises(ValidationError):
        AllocationProposal.model_validate({"allocations": ACCEPTED, "rationale": WHY, field: "APPROVED"})
    with pytest.raises(ValidationError):
        AllocationProposal.model_validate({"allocations": [{**ACCEPTED[0], field: True}], "rationale": WHY})


@pytest.mark.parametrize("bps", [2500.0, "2500", True])
def test_proposal_does_not_convert_types(bps):
    with pytest.raises(ValidationError):
        AllocationProposal.model_validate({"allocations": alloc(("BTC", bps)), "rationale": WHY})


def test_business_errors_reach_the_engine():
    p = AllocationProposal.model_validate({"allocations": alloc(("BTC", -1), ("BTC", 5000)), "rationale": WHY})
    assert R.DUPLICATE_ASSET in codes(evaluate_proposal(p)) and R.NEGATIVE_BPS in codes(evaluate_proposal(p))
    empty = AllocationProposal.model_validate({"allocations": [], "rationale": WHY})
    assert codes(evaluate_proposal(empty)) == [R.EMPTY_ALLOCATION]


def test_proposal_requires_rationale():
    with pytest.raises(ValidationError):
        AllocationProposal.model_validate({"allocations": ACCEPTED, "rationale": "   court   "})
