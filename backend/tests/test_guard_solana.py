"""Client Solana et routes /api/guard/decisions, avec un FAUX RPC (aucun réseau, aucune vraie transaction).

Le faux RPC décode et vérifie la transaction réellement signée ; sa décision est choisie par le test, pour prouver que
Finny affiche ce qui est relu sur la chaîne et non le résultat du moteur Python.
"""
import base64
import hashlib
import json
import struct
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient
from solders.keypair import Keypair
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.api.routes.chat import IpRateLimiter
from app.config import Settings
from app.db.models import Base, ChainState, GuardDecision
from app.main import app, build_solana
from app.services.guard.encoding import decision_hash, encode_allocations
from app.services.solana import risk_guard as rg
from app.services.solana.client import DEVNET_GENESIS, SolanaClient, parse_keypair
from tests.test_reports_auth import secured  # noqa: F401
from tests.test_risk_engine import ACCEPTED, REJECTED, alloc
from tests.test_simulator import _bigint_sqlite, _jsonb_sqlite  # noqa: F401  (types PostgreSQL -> SQLite)

PROGRAM = "4GgmfZyJiZEsjX3RJ1udKsLbZvEyP68nkLNKU7FJyT38"
KEY = Keypair.from_seed(bytes(range(32)))  # clé de test publique, sans fonds
BLOCKHASH = "4uQeVj5tqViQh7yWWGStvkEG1Zmhx6uasJtWCJziofM"


class FakeRpc:
    """Faux nœud Devnet."""

    def __init__(self):
        self.genesis = DEVNET_GENESIS
        self.deployed = True
        self.height = 100
        self.accounts: dict[str, bytes] = {}
        self.statuses: dict[str, dict] = {}
        self.sent: list[Transaction] = []
        self.chain_status = 1
        self.lose_answer = False     # la transaction passe, mais la réponse du nœud est perdue
        self.drop = False            # la transaction n'arrive jamais
        self.refuse = None           # refus explicite à l'envoi
        self.tamper_hash = False
        self.owner = PROGRAM

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        answer = getattr(self, "rpc_" + body["method"])(*body["params"])
        if isinstance(answer, httpx.Response):
            return answer
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, **answer})

    def rpc_getGenesisHash(self):
        return {"result": self.genesis}

    def rpc_getLatestBlockhash(self, _):
        return {"result": {"value": {"blockhash": BLOCKHASH, "lastValidBlockHeight": 150}}}

    def rpc_getBlockHeight(self, _):
        return {"result": self.height}

    def rpc_getAccountInfo(self, address, _):
        if address == PROGRAM:
            return {"result": {"value": {"executable": True, "owner": "x", "data": ["", "base64"]}
                               if self.deployed else None}}
        data = self.accounts.get(address)
        value = data and {"owner": self.owner, "executable": False,
                          "data": [base64.b64encode(data).decode(), "base64"]}
        return {"result": {"value": value}}

    def rpc_getSignatureStatuses(self, signatures, *_):
        return {"result": {"value": [self.statuses.get(signatures[0])]}}

    def rpc_sendTransaction(self, raw, _):
        if self.refuse:
            return {"error": {"code": -32002, "message": self.refuse}}
        tx = Transaction.from_bytes(base64.b64decode(raw))
        tx.verify()  # signature réellement valide
        self.sent.append(tx)
        if self.drop:
            return httpx.Response(503)
        self.execute(tx)
        self.statuses[str(tx.signatures[0])] = {"err": None, "confirmationStatus": "confirmed"}
        return httpx.Response(503) if self.lose_answer else {"result": str(tx.signatures[0])}

    def execute(self, tx):
        message = tx.message
        ix = message.instructions[0]
        keys = [message.account_keys[i] for i in ix.accounts]
        data = bytes(ix.data)
        assert str(message.account_keys[ix.program_id_index]) == PROGRAM and keys[0] == KEY.pubkey()
        assert data[:8] == rg.discriminator("global", "evaluate_and_record")
        nonce = struct.unpack_from("<Q", data, 8)[0]
        digest = bytes(32) if self.tamper_hash else hashlib.sha256(b"finny-risk-guard:v1" + data[16:]).digest()
        reasons = 0 if self.chain_status == 1 else 1 << 5
        self.accounts[str(keys[2])] = rg.discriminator("account", "Decision") + struct.pack(
            rg.DECISION_FORMAT, bytes(keys[1]), 1, 3000, nonce, digest, self.chain_status, reasons, 10_000, 4000,
            1_790_000_000, 255)


def policy_bytes(limit=3000):
    return rg.discriminator("account", "Policy") + struct.pack(rg.POLICY_FORMAT, bytes(KEY.pubkey()), limit, 1, 255)


@pytest.fixture
def env(monkeypatch):
    rpc = FakeRpc()
    solana = SolanaClient("https://rpc.test", PROGRAM, KEY, transport=httpx.MockTransport(rpc), poll_s=0, confirm_s=0)
    rpc.accounts[solana.policy_address] = policy_bytes()
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine, tables=[GuardDecision.__table__])
    with Session(engine, expire_on_commit=False) as db:
        app.dependency_overrides[get_db] = lambda: db
        monkeypatch.setattr(app.state, "solana", solana, raising=False)
        monkeypatch.setattr(app.state, "guard_limiter", IpRateLimiter(50, 50), raising=False)
        yield rpc, TestClient(app), db  # sans lifespan
    app.dependency_overrides.clear()


def submit(client, allocations, **extra):
    body = {"request_id": str(uuid.uuid4()), "allocations": allocations, "confirmed": True, **extra}
    return client.post("/api/guard/decisions", json=body)


# ------------------------------------------------------------------ formats
def test_account_layouts_match_rust_sizes():
    assert struct.calcsize(rg.POLICY_FORMAT) == 32 + 2 + 4 + 1
    assert struct.calcsize(rg.DECISION_FORMAT) == 32 + 4 + 2 + 8 + 32 + 1 + 2 + 8 + 8 + 8 + 1


def test_parsing_refuses_other_accounts():
    for bad in (b"", policy_bytes()[:-1], bytes(8) + policy_bytes()[8:]):
        with pytest.raises(ValueError):
            rg.parse_policy(bad)


def test_instruction_has_no_approval_field():
    lines = [("BTC", 2500), ("CASH", 7500)]
    ix = rg.evaluate_and_record(KEY.pubkey(), Pubkey.from_string(PROGRAM), 7, lines)
    assert bytes(ix.data)[8:] == struct.pack("<Q", 7) + encode_allocations(lines)
    assert [(a.is_signer, a.is_writable) for a in ix.accounts] == [
        (True, True), (False, False), (False, True), (False, False)]


def test_keypair_formats_and_errors_never_show_the_key():
    assert parse_keypair(KEY.to_json()).pubkey() == parse_keypair(str(KEY)).pubkey() == KEY.pubkey()
    for bad in ("[1,2,3]", "[999]", "pas-une-cle-0OIl", "", "[" + ",".join(["1"] * 64) + "]"):
        with pytest.raises(ValueError) as error:
            parse_keypair(bad)
        assert str(error.value) == "SOLANA_AUTHORITY_KEYPAIR illisible"


def test_bad_key_disables_solana_without_crashing():
    def build(key):
        return build_solana(Settings(_env_file=None, solana_authority_keypair=key))

    assert build(" ") is None and build("[1,2]") is None
    assert build(KEY.to_json()).authority == str(KEY.pubkey())


# ------------------------------------------------------------------ état de la chaîne
def test_chain_status(env):
    rpc, client, _ = env
    body = client.get("/api/guard/chain").json()
    assert body["ready"] and body["max_asset_bps"] == 3000 and body["policy_url"].endswith("?cluster=devnet")
    rpc.accounts.clear()
    assert "politique" in client.get("/api/guard/chain").json()["message"]
    rpc.deployed = False
    body = client.get("/api/guard/chain").json()
    assert not body["ready"] and "pas déployé" in body["message"]


def test_not_configured(env):
    _, client, _ = env
    app.state.solana = None
    assert client.get("/api/guard/chain").json()["configured"] is False
    assert submit(client, ACCEPTED).status_code == 503


# ------------------------------------------------------------------ envoi
def test_approved_and_rejected_are_both_recorded(env):
    rpc, client, _ = env
    ok = submit(client, ACCEPTED, rationale="Texte de l'IA").json()
    assert (ok["state"], ok["python_status"], ok["chain_status"]) == ("confirmed", "APPROVED", "APPROVED")
    assert ok["signature"] == str(rpc.sent[0].signatures[0]) and ok["signature"] in ok["transaction_url"]
    assert ok["decision_hash"] == decision_hash([(x["asset"], x["bps"]) for x in ACCEPTED])
    rpc.chain_status = 2
    ko = submit(client, REJECTED).json()
    assert (ko["state"], ko["python_status"], ko["chain_status"]) == ("confirmed", "REJECTED", "REJECTED")
    assert ko["chain_reasons"] == ["ASSET_LIMIT_EXCEEDED"]
    assert [x["id"] for x in client.get("/api/guard/decisions").json()] == [ko["id"], ok["id"]]


def test_chain_decision_is_never_copied_from_python(env):
    rpc, client, _ = env
    rpc.chain_status = 2
    body = submit(client, ACCEPTED).json()
    assert (body["python_status"], body["chain_status"]) == ("APPROVED", "REJECTED")


def test_explicit_confirmation_and_no_injected_decision(env):
    rpc, client, _ = env
    for extra in ({"confirmed": False}, {"approved": True}, {"status": "APPROVED"}, {"request_id": "x"}):
        assert submit(client, ACCEPTED, **extra).status_code == 422
    assert not rpc.sent


@pytest.mark.parametrize("bad", [[], None, alloc(("DOGE", 10_000)), alloc(("BTC", "2500")), alloc(("CASH", 2**70)),
                                 [{"asset": "CASH", "bps": 0}] * 21])
def test_allocations_that_cannot_be_encoded(env, bad):
    rpc, client, db = env
    assert submit(client, bad).status_code == 422
    assert not rpc.sent and db.query(GuardDecision).count() == 0


def test_same_request_is_sent_once(env):
    rpc, client, _ = env
    request_id = str(uuid.uuid4())
    first, second = submit(client, ACCEPTED, request_id=request_id), submit(client, ACCEPTED, request_id=request_id)
    assert first.json()["id"] == second.json()["id"] and len(rpc.sent) == 1


def test_rate_limit(env):
    _, client, _ = env
    app.state.guard_limiter = IpRateLimiter(1, 1)
    assert submit(client, ACCEPTED).status_code == 200
    assert submit(client, ACCEPTED).status_code == 429


def test_mainnet_is_refused(env):
    rpc, client, _ = env
    rpc.genesis = "autre-reseau"
    body = submit(client, ACCEPTED).json()
    assert body["state"] == "failed" and "Devnet" in body["error"] and body["signature"] is None
    assert not rpc.sent


def test_refused_transaction_shows_no_signature(env):
    rpc, client, _ = env
    rpc.refuse = "Transaction simulation failed"
    body = submit(client, ACCEPTED).json()
    assert body["state"] == "failed" and body["chain_status"] is None
    assert body["signature"] is body["transaction_url"] is body["decision_url"] is None


@pytest.mark.parametrize("change", [{"tamper_hash": True}, {"owner": "11111111111111111111111111111111"}])
def test_foreign_or_different_decision_is_not_accepted(env, change):
    rpc, client, _ = env
    for name, value in change.items():
        setattr(rpc, name, value)
    body = submit(client, ACCEPTED).json()
    assert body["state"] == "failed" and body["chain_status"] is None


# ------------------------------------------------------------------ résultat incertain
def test_lost_answer_is_resolved_by_signature(env):
    rpc, client, _ = env
    rpc.lose_answer = True
    assert submit(client, ACCEPTED).json()["state"] == "confirmed"


def test_dropped_transaction_stays_pending_then_expires(env):
    rpc, client, _ = env
    rpc.drop = True
    body = submit(client, ACCEPTED).json()
    assert body["state"] == "pending" and body["signature"] is None
    url = f"/api/guard/decisions/{body['id']}/refresh"
    assert client.post(url).json()["state"] == "pending"
    rpc.height = 151
    body = client.post(url).json()
    assert body["state"] == "failed" and "expirée" in body["error"]
    assert len(rpc.sent) == 1  # jamais renvoyée


def test_late_transaction_is_found_by_refresh(env):
    rpc, client, _ = env
    rpc.drop = True
    body = submit(client, ACCEPTED).json()
    rpc.execute(rpc.sent[0])
    rpc.height = 999
    body = client.post(f"/api/guard/decisions/{body['id']}/refresh").json()
    assert (body["state"], body["chain_status"]) == ("confirmed", "APPROVED")


def test_interrupted_before_signing(env):
    _, client, db = env
    row = GuardDecision(request_id="r", allocations=ACCEPTED, python_status="APPROVED", python_reasons=[],
                        state=ChainState.PENDING, program_id=PROGRAM, nonce="1",
                        policy_address=app.state.solana.policy_address, created_at=datetime.now(timezone.utc))
    db.add(row)
    db.commit()
    url = f"/api/guard/decisions/{row.id}/refresh"
    assert client.post(url).json()["state"] == "pending"
    row.created_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db.commit()
    assert client.post(url).json()["state"] == "failed"
    assert client.post("/api/guard/decisions/999/refresh").status_code == 404


def test_routes_are_private_when_auth_is_enabled(secured):  # noqa: F811
    with secured() as c:
        assert c.get("/api/guard/chain").status_code == 401
        assert c.get("/api/guard/decisions").status_code == 401
        assert submit(c, ACCEPTED).status_code == 401
