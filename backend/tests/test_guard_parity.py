"""Cas communs Python / Rust (solana/risk_cases.json) : les deux moteurs doivent décider la même chose."""
import json
from pathlib import Path

import pytest

from app.services.guard.encoding import ASSET_CODES, decision_hash, encode_allocations
from app.services.guard.risk_engine import ALLOWED_ASSETS, MAX_ASSET_BPS, evaluate

DATA = json.loads((Path(__file__).resolve().parents[2] / "solana" / "risk_cases.json").read_text(encoding="utf-8"))


def test_shared_constants():
    assert DATA["max_asset_bps"] == MAX_ASSET_BPS
    assert set(ASSET_CODES) == set(ALLOWED_ASSETS)
    assert DATA["asset_codes"] == ASSET_CODES


@pytest.mark.parametrize("case", DATA["cases"], ids=lambda c: c["name"])
def test_same_decision(case):
    d = evaluate([{"asset": a, "bps": b} for a, b in case["lines"]])
    assert d.status.value == case["status"]
    assert {r.code.value for r in d.reasons} == set(case["reasons"])
    if "total_bps" in case:
        assert d.total_bps == case["total_bps"]
    if "hash" in case:
        assert decision_hash(case["lines"]) == case["hash"]


def test_encoding_layout():
    assert encode_allocations([("CASH", -1)]) == bytes([1, 0, 0, 0, 3]) + b"\xff" * 8
