"""Finny Guard sur Solana Devnet : diagnostic (lecture seule) et création de la politique de risque.

Usage (depuis backend/) :
  .venv\\Scripts\\python scripts\\guard_solana.py            # diagnostic, aucun envoi
  .venv\\Scripts\\python scripts\\guard_solana.py --init     # crée la politique (30 % par actif), une seule fois
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.main import build_solana  # noqa: E402  (active aussi les certificats Windows)
from app.services.guard.risk_engine import MAX_ASSET_BPS  # noqa: E402
from app.services.solana.client import SolanaError, explorer_address, explorer_tx  # noqa: E402


async def main() -> int:
    client = build_solana(get_settings())
    if client is None:
        print("SOLANA_AUTHORITY_KEYPAIR absente ou illisible dans le .env")
        return 1
    try:
        await client.check_devnet()
        print("Réseau    : Devnet (vérifié)")
        print(f"Autorité  : {client.authority} ({await client.balance_lamports() / 1e9:.4f} SOL de test)")
        if not await client.program_deployed():
            print(f"Programme : {client.program_id} NON DÉPLOYÉ")
            return 1
        print(f"Programme : {explorer_address(client.program_id)}")
        policy = await client.policy()
        if policy is None and "--init" in sys.argv[1:]:
            print(f"Politique : créée -> {explorer_tx(await client.initialize_policy(MAX_ASSET_BPS))}")
            policy = await client.policy()
        if policy is None:
            print("Politique : pas encore créée (relancer avec --init)")
            return 1
        print(f"Politique : {explorer_address(client.policy_address)}")
        print(f"            limite {policy.max_asset_bps} bps, version {policy.version}")
        return 0
    except (SolanaError, ValueError) as exc:
        print(f"Erreur : {exc}")
        return 1
    finally:
        await client.aclose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
