"""Vérifie l'agent Finny avec le VRAI modèle Groq et les vraies données.

Usage (PowerShell) :
    cd D:\\projects\\finny\\backend
    .venv\\Scripts\\python scripts\\check_agent.py

Coût : 2 questions (~quelques milliers de tokens Groq, ~4 crédits Twelve Data). N'affiche aucune clé.
"""
from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

import truststore

truststore.inject_into_ssl()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app  # noqa: E402,F401
from app.config import get_settings  # noqa: E402
from app.main import build_engine, build_llm  # noqa: E402
from app.services.ai.agent import FinnyAgent  # noqa: E402
from app.services.ai.tools import ToolContext  # noqa: E402
from app.services.scrapling_client import build_scrapling_client  # noqa: E402

QUESTIONS = [
    "Comment se porte NVIDIA sur le dernier mois ? Donne-moi les chiffres clés et les risques.",
    "In simple terms, what is the difference between a stock and an ETF?",
]


async def main() -> int:
    settings = get_settings()
    llm = build_llm(settings)
    if llm is None:
        print("[ÉCHEC] GROQ_API_KEY absente")
        return 1
    engine = build_engine(settings)
    scrapling = build_scrapling_client(settings)
    agent = FinnyAgent(llm, ToolContext(engine, scrapling))
    print(f"Modèle : {llm.model} (raisonnement : {settings.groq_reasoning_effort})")
    try:
        for i, question in enumerate(QUESTIONS):
            if i:
                print("\n(pause de 30 s : quota gratuit de 8 000 tokens/minute)")
                await asyncio.sleep(30)
            start = time.time()
            out = await agent.answer(question)
            print(f"\n=== Q{i + 1} ({out.language or 'langue non détectée'}) : {question}")
            print(f"Durée {time.time() - start:.1f} s | tokens {out.prompt_tokens} entrée + {out.completion_tokens} sortie")
            for t in out.tools_used:
                print(f"  outil {t.name}({t.arguments}) -> {'ok' if t.ok else 'ÉCHEC'} [{t.source}] {t.error or ''}")
            print("--- réponse ---")
            print(out.answer)
    finally:
        await llm.aclose()
        await scrapling.aclose()
        await engine.aclose()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
