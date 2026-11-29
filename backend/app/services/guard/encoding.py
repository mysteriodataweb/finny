"""Encodage d'une allocation pour le programme Solana risk_guard (doit rester identique à solana/…/rules.rs)."""
from __future__ import annotations

import hashlib
import struct
from collections.abc import Iterable

# Codes on-chain : ne jamais réattribuer un code existant.
ASSET_CODES = {"BTC": 0, "ETH": 1, "SP500_ETF": 2, "CASH": 3}
HASH_DOMAIN = b"finny-risk-guard:v1"


def encode_allocations(lines: Iterable[tuple[str, int]]) -> bytes:
    """Format Borsh d'un Vec<AllocationLine> : longueur u32, puis (actif u8, bps i64) en petit-boutiste."""
    items = list(lines)
    return struct.pack("<I", len(items)) + b"".join(struct.pack("<Bq", ASSET_CODES[a], bps) for a, bps in items)


def decision_hash(lines: Iterable[tuple[str, int]]) -> str:
    """Empreinte SHA-256 (hexadécimal) que le programme recalcule lui-même."""
    return hashlib.sha256(HASH_DOMAIN + encode_allocations(lines)).hexdigest()
