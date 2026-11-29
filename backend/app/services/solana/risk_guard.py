"""Programme risk_guard : adresses, instructions et lecture des comptes (voir solana/programs/risk_guard/src)."""
from __future__ import annotations

import hashlib
import struct
from collections.abc import Iterable
from dataclasses import dataclass

from solders.instruction import AccountMeta, Instruction
from solders.pubkey import Pubkey
from solders.system_program import ID as SYSTEM_PROGRAM

from app.services.guard.encoding import encode_allocations

STATUS = {1: "APPROVED", 2: "REJECTED"}
# Mêmes bits, dans le même ordre, que rules.rs.
REASON_BITS = ("EMPTY_ALLOCATION", "TOO_MANY_LINES", "UNKNOWN_ASSET", "DUPLICATE_ASSET", "NEGATIVE_BPS",
               "ASSET_LIMIT_EXCEEDED", "TOTAL_MISMATCH")


def discriminator(namespace: str, name: str) -> bytes:
    """Discriminateur Anchor : 8 premiers octets de sha256("espace:nom")."""
    return hashlib.sha256(f"{namespace}:{name}".encode()).digest()[:8]


def policy_address(authority: Pubkey, program: Pubkey) -> Pubkey:
    return Pubkey.find_program_address([b"policy", bytes(authority)], program)[0]


def decision_address(policy: Pubkey, nonce: int, program: Pubkey) -> Pubkey:
    return Pubkey.find_program_address([b"decision", bytes(policy), struct.pack("<Q", nonce)], program)[0]


def initialize_policy(authority: Pubkey, program: Pubkey, max_asset_bps: int) -> Instruction:
    data = discriminator("global", "initialize_policy") + struct.pack("<H", max_asset_bps)
    return Instruction(program, data, [
        AccountMeta(authority, True, True),
        AccountMeta(policy_address(authority, program), False, True),
        AccountMeta(SYSTEM_PROGRAM, False, False),
    ])


def evaluate_and_record(authority: Pubkey, program: Pubkey, nonce: int,
                        lines: Iterable[tuple[str, int]]) -> Instruction:
    """Aucun champ « approved » : le programme recalcule la décision."""
    policy = policy_address(authority, program)
    data = discriminator("global", "evaluate_and_record") + struct.pack("<Q", nonce) + encode_allocations(lines)
    return Instruction(program, data, [
        AccountMeta(authority, True, True),
        AccountMeta(policy, False, False),
        AccountMeta(decision_address(policy, nonce, program), False, True),
        AccountMeta(SYSTEM_PROGRAM, False, False),
    ])


@dataclass(frozen=True)
class PolicyAccount:
    authority: str
    max_asset_bps: int
    version: int


@dataclass(frozen=True)
class DecisionAccount:
    policy: str
    policy_version: int
    max_asset_bps: int
    nonce: int
    decision_hash: str
    status: str
    reasons: tuple[str, ...]
    total_bps: int
    max_asset_bps_seen: int
    timestamp: int


POLICY_FORMAT = "<32sHIB"
DECISION_FORMAT = "<32sIHQ32sBHqqqB"


def _unpack(fmt: str, name: str, data: bytes) -> tuple:
    if len(data) != 8 + struct.calcsize(fmt) or data[:8] != discriminator("account", name):
        raise ValueError(f"compte {name} inattendu")
    return struct.unpack(fmt, data[8:])


def parse_policy(data: bytes) -> PolicyAccount:
    authority, limit, version, _bump = _unpack(POLICY_FORMAT, "Policy", data)
    return PolicyAccount(str(Pubkey.from_bytes(authority)), limit, version)


def parse_decision(data: bytes) -> DecisionAccount:
    policy, version, limit, nonce, digest, status, bits, total, seen, ts, _bump = _unpack(
        DECISION_FORMAT, "Decision", data)
    if status not in STATUS:
        raise ValueError("statut on-chain inconnu")
    reasons = tuple(name for i, name in enumerate(REASON_BITS) if bits >> i & 1)
    return DecisionAccount(str(Pubkey.from_bytes(policy)), version, limit, nonce, digest.hex(), STATUS[status],
                           reasons, total, seen, ts)
