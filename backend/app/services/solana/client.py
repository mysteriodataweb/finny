"""Client RPC Solana (Devnet uniquement) : prépare, signe, envoie, puis relit la décision enregistrée."""
from __future__ import annotations

import asyncio
import base64
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import httpx
from solders.hash import Hash
from solders.instruction import Instruction
from solders.keypair import Keypair
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction

from app.services.guard.encoding import decision_hash
from app.services.solana import risk_guard as rg

logger = logging.getLogger("finny.solana")

# Empreinte du premier bloc de Devnet : vérifiée avant tout envoi, donc jamais de transaction sur Mainnet.
DEVNET_GENESIS = "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
EXPLORER = "https://explorer.solana.com"

Lines = Sequence[tuple[str, int]]


class SolanaError(Exception):
    """Échec certain."""


class SolanaUnknown(SolanaError):
    """Résultat inconnu (réseau, délai) : la transaction a peut-être été enregistrée."""


@dataclass(frozen=True)
class Prepared:
    raw: bytes
    signature: str  # connue avant l'envoi : on peut l'enregistrer en base d'abord
    nonce: int
    decision: str
    last_valid_block_height: int


def explorer_tx(signature: str) -> str:
    return f"{EXPLORER}/tx/{signature}?cluster=devnet"


def explorer_address(address: str) -> str:
    return f"{EXPLORER}/address/{address}?cluster=devnet"


def parse_keypair(text: str) -> Keypair:
    """Format de la CLI Solana ([1,2,…], 64 nombres) ou base58."""
    text = text.strip()
    try:
        return Keypair.from_json(text) if text.startswith("[") else Keypair.from_base58_string(text)
    except BaseException:  # noqa: BLE001 — solders peut lever une « panic » Rust ; message sans détail : clé secrète
        raise ValueError("SOLANA_AUTHORITY_KEYPAIR illisible") from None


class SolanaClient:
    def __init__(self, rpc_url: str, program_id: str, keypair: Keypair, *,
                 transport: httpx.AsyncBaseTransport | None = None, poll_s: float = 1.0, confirm_s: float = 25.0):
        self._program = Pubkey.from_string(program_id)
        self._key = keypair
        self._policy = rg.policy_address(keypair.pubkey(), self._program)
        self.program_id = program_id
        self.authority = str(keypair.pubkey())
        self.policy_address = str(self._policy)
        self._url = rpc_url
        self._http = httpx.AsyncClient(timeout=15, transport=transport)
        self._poll_s, self._confirm_s = poll_s, confirm_s
        self._devnet_ok = False

    async def aclose(self) -> None:
        await self._http.aclose()

    # ------------------------------------------------------------------ RPC
    async def _rpc(self, method: str, *params: Any) -> Any:
        try:
            response = await self._http.post(self._url, json={"jsonrpc": "2.0", "id": 1, "method": method,
                                                              "params": list(params)})
            response.raise_for_status()
            body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            # Sans l'URL : elle peut contenir la clé d'un fournisseur RPC.
            raise SolanaUnknown(f"RPC Solana injoignable ({type(exc).__name__}).") from None
        if "result" not in body:
            error = body.get("error") or {}
            raise SolanaError(f"RPC Solana : {str(error.get('message', 'réponse inattendue'))[:200]}")
        return body["result"]

    async def check_devnet(self) -> None:
        if not self._devnet_ok:
            if await self._rpc("getGenesisHash") != DEVNET_GENESIS:
                raise SolanaError("Le RPC configuré n'est pas Devnet : opération refusée.")
            self._devnet_ok = True

    async def _account(self, address: str) -> dict | None:
        result = await self._rpc("getAccountInfo", address, {"encoding": "base64", "commitment": "confirmed"})
        return result["value"]

    async def _program_account(self, address: str) -> bytes | None:
        account = await self._account(address)
        if account is None:
            return None
        if account["owner"] != self.program_id:
            raise SolanaError("Ce compte n'appartient pas au programme risk_guard.")
        return base64.b64decode(account["data"][0])

    # ------------------------------------------------------------------ lecture
    async def program_deployed(self) -> bool:
        account = await self._account(self.program_id)
        return bool(account and account["executable"])

    async def policy(self) -> rg.PolicyAccount | None:
        data = await self._program_account(self.policy_address)
        return rg.parse_policy(data) if data is not None else None

    async def balance_lamports(self) -> int:
        return (await self._rpc("getBalance", self.authority, {"commitment": "confirmed"}))["value"]

    async def finalized_block_height(self) -> int:
        return await self._rpc("getBlockHeight", {"commitment": "finalized"})

    async def transaction_error(self, signature: str) -> str | None:
        """Erreur d'exécution d'une transaction passée (None : aucune erreur connue)."""
        statuses = await self._rpc("getSignatureStatuses", [signature], {"searchTransactionHistory": True})
        status = statuses["value"][0]
        return str(status["err"])[:200] if status and status.get("err") else None

    async def verified_decision(self, address: str, nonce: int, lines: Lines) -> rg.DecisionAccount | None:
        """Décision relue sur la chaîne, en vérifiant qu'elle concerne bien cette allocation."""
        data = await self._program_account(address)
        if data is None:
            return None
        try:
            found = rg.parse_decision(data)
        except ValueError as exc:
            raise SolanaError(str(exc)) from exc
        if (found.decision_hash, found.nonce, found.policy) != (decision_hash(lines), nonce, self.policy_address):
            raise SolanaError("La décision on-chain ne correspond pas à l'allocation envoyée.")
        return found

    # ------------------------------------------------------------------ écriture
    async def _sign(self, instruction: Instruction) -> tuple[bytes, str, int]:
        await self.check_devnet()
        latest = (await self._rpc("getLatestBlockhash", {"commitment": "confirmed"}))["value"]
        blockhash = Hash.from_string(latest["blockhash"])
        message = Message.new_with_blockhash([instruction], self._key.pubkey(), blockhash)
        tx = Transaction([self._key], message, blockhash)
        return bytes(tx), str(tx.signatures[0]), latest["lastValidBlockHeight"]

    async def prepare_decision(self, nonce: int, lines: Lines) -> Prepared:
        ix = rg.evaluate_and_record(self._key.pubkey(), self._program, nonce, lines)
        raw, signature, last_valid = await self._sign(ix)
        return Prepared(raw, signature, nonce, str(rg.decision_address(self._policy, nonce, self._program)), last_valid)

    async def _send_and_confirm(self, raw: bytes, signature: str) -> None:
        try:
            # Le nœud simule d'abord la transaction (preflight) : une erreur évidente est refusée sans frais.
            await self._rpc("sendTransaction", base64.b64encode(raw).decode(),
                            {"encoding": "base64", "preflightCommitment": "confirmed"})
        except SolanaUnknown:
            logger.warning("Envoi Solana sans réponse, vérification du statut : %s", signature)
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self._confirm_s
        while True:
            try:
                status = (await self._rpc("getSignatureStatuses", [signature]))["value"][0]
            except SolanaError:
                status = None  # nouvel essai jusqu'au délai
            if status and status.get("err"):
                raise SolanaError(f"Transaction refusée par Solana : {str(status['err'])[:200]}")
            if status and status.get("confirmationStatus") in ("confirmed", "finalized"):
                return
            if loop.time() >= deadline:
                raise SolanaUnknown("Confirmation Solana non reçue dans le délai.")
            await asyncio.sleep(self._poll_s)

    async def submit(self, prepared: Prepared, lines: Lines) -> rg.DecisionAccount:
        await self._send_and_confirm(prepared.raw, prepared.signature)
        for _ in range(5):
            try:
                found = await self.verified_decision(prepared.decision, prepared.nonce, lines)
            except SolanaUnknown:
                found = None
            if found is not None:
                return found
            await asyncio.sleep(self._poll_s)
        raise SolanaUnknown("Transaction confirmée, mais la décision n'est pas encore lisible.")

    async def initialize_policy(self, max_asset_bps: int) -> str:
        raw, signature, _ = await self._sign(rg.initialize_policy(self._key.pubkey(), self._program, max_asset_bps))
        await self._send_and_confirm(raw, signature)
        return signature
