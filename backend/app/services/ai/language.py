"""Détection de la langue d'un message (doc 6 : répondre dans la langue de l'utilisateur).

Méthode déterministe et sans dépendance : score de mots-outils français / anglais + accents.
Retourne None si le message est trop court ou ambigu : le prompt demande alors au modèle
de répondre dans la langue du message, sans imposer de langue par défaut.
"""
from __future__ import annotations

import re

FR = {
    "le", "la", "les", "un", "une", "des", "du", "de", "et", "est", "sont", "que", "qui", "quoi", "quel", "quelle",
    "quels", "quelles", "pour", "avec", "dans", "sur", "pas", "ne", "je", "tu", "il", "elle", "nous", "vous", "ils",
    "mon", "ma", "mes", "ton", "ta", "ce", "cette", "ces", "comment", "pourquoi", "combien", "aujourd", "hui",
    "bourse", "action", "actions", "marché", "cours", "explique", "moi", "au", "aux", "ou", "où", "mais", "donc",
    # particules élidées (qu'un, l'action, d'achat, j'ai, c'est, n'est, s'il) après découpage sur l'apostrophe
    "qu", "l", "d", "j", "c", "n", "s", "m", "t",
}
EN = {
    "the", "a", "an", "and", "is", "are", "was", "were", "what", "which", "who", "how", "why", "when", "where",
    "for", "with", "in", "on", "not", "do", "does", "did", "i", "you", "he", "she", "we", "they", "my", "your",
    "this", "that", "these", "those", "of", "to", "stock", "stocks", "market", "price", "explain", "me", "today",
    "should", "can", "could", "would", "about", "it", "its", "or", "but",
}
WORD = re.compile(r"[a-zA-ZÀ-ÿ]+")  # apostrophes et traits d'union séparent les mots
ACCENTS = re.compile(r"[àâçéèêëîïôûùüÿœæ]", re.IGNORECASE)


def detect_language(text: str) -> str | None:
    words = [w.lower() for w in WORD.findall((text or "").replace("’", "'"))]
    if not words:
        return None
    fr = sum(w in FR for w in words) + 0.5 * len(ACCENTS.findall(text))
    en = sum(w in EN for w in words)
    if fr == en or max(fr, en) < 1:
        return None
    return "fr" if fr > en else "en"


LANGUAGE_NAMES = {"fr": "français", "en": "English"}
