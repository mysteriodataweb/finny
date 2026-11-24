"""Formatage français des nombres pour les textes (Telegram, rapports). Aucune donnée inventée : None -> « — »."""
from __future__ import annotations

from decimal import Decimal


def _fr(x: float, digits: int) -> str:
    s = f"{x:,.{digits}f}"
    return s.replace(",", " ").replace(".", ",")


def fmt_usd(x: float | Decimal | None, digits: int = 2) -> str:
    return "—" if x is None else f"{_fr(float(x), digits)} $"


def fmt_pct(x: float | Decimal | None, digits: int = 2) -> str:
    if x is None:
        return "—"
    v = float(x)
    return f"{'+' if v > 0 else ''}{_fr(v, digits)} %"


def fmt_num(x: float | Decimal | None, digits: int = 2) -> str:
    return "—" if x is None else _fr(float(x), digits)
