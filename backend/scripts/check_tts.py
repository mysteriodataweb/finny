"""Vérifie la synthèse vocale Gemini AVEC VOTRE CLÉ (doc 6 : vérifier les modèles réellement disponibles).

1. Liste les modèles accessibles dont le nom contient « tts » (appel models.list du SDK officiel google-genai).
2. Si GEMINI_TTS_MODEL et GEMINI_TTS_VOICE sont renseignés : génère `tts_sample_fr.wav` à écouter.

Usage (depuis backend/) : .venv/bin/python scripts/check_tts.py   (Windows : .venv\\Scripts\\python ...)
La liste des voix et leur caractère (masculine, posée…) est dans la documentation Google « Speech generation ».
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.services.speech.tts import GeminiSpeaker  # noqa: E402


async def main() -> int:
    s = get_settings()
    if s.gemini_api_key is None:
        print("GEMINI_API_KEY absente du .env")
        return 1
    from google import genai

    client = genai.Client(api_key=s.gemini_api_key.get_secret_value())
    names = [m.name for m in client.models.list() if m.name and "tts" in m.name.lower()]
    print("Modèles TTS accessibles avec cette clé :")
    for name in names:
        print("  -", name.removeprefix("models/"))
    if not names:
        print("  (aucun)")
    if not (s.gemini_tts_model and s.gemini_tts_voice):
        print("\nRenseignez GEMINI_TTS_MODEL (un nom ci-dessus) et GEMINI_TTS_VOICE dans .env, puis relancez.")
        return 0
    speaker = GeminiSpeaker(s.gemini_api_key.get_secret_value(), s.gemini_tts_model, s.gemini_tts_voice, client=client)
    speech = await speaker.synthesize("Bonjour, je suis Finny. Voici un essai de voix calme et posée.", "fr")
    out = Path("tts_sample_fr.wav")
    out.write_bytes(speech.wav())
    print(f"\nÉchantillon écrit : {out.resolve()} ({speech.duration_s:.1f} s, {speech.sample_rate} Hz)")
    try:
        speech.mp3()
        print("Encodage MP3 pour Telegram : OK (lameenc)")
    except ImportError:
        print("Encodage MP3 indisponible : installer lameenc (réponses vocales Telegram désactivées)")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
