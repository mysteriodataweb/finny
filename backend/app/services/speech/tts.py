"""Synthèse vocale Gemini (doc 6 : voix professionnelle, claire, calme ; français ou anglais).

Appel vérifié dans le SDK officiel `google-genai` 3.6.1 (README « audio / speech output » et tests) :
    client.aio.models.generate_content(model=..., contents=..., config=GenerateContentConfig(
        response_modalities=["AUDIO"], speech_config=SpeechConfig(voice_config=VoiceConfig(
            prebuilt_voice_config=PrebuiltVoiceConfig(voice_name=...)))))
L'audio revient dans `inline_data` (data + mime_type). Le format exact est LU dans `mime_type` (jamais supposé) :
PCM brut (« audio/L16 ; rate=24000 » par exemple) -> converti en WAV (navigateur) ou MP3 (Telegram, via lameenc).

Modèle et voix : GEMINI_TTS_MODEL et GEMINI_TTS_VOICE dans .env (aucune valeur codée dans le code métier).
`scripts/check_tts.py` liste les modèles réellement accessibles avec la clé et produit un échantillon à écouter.
"""
from __future__ import annotations

import io
import logging
import re
import wave
from dataclasses import dataclass

from app.services.ai.llm import LLMRateLimited, LLMUnavailable

logger = logging.getLogger("finny.tts")

MAX_TTS_CHARS = 1200  # au-delà, la voix lit un extrait ; la réponse complète reste écrite
STYLE = {
    "fr": "Lis le texte suivant en français, d'une voix calme, posée et professionnelle, avec une prononciation claire :",
    "en": "Read the following text in English in a calm, composed, professional voice with clear pronunciation:",
}


class TTSRejected(ValueError):
    pass


@dataclass
class Speech:
    pcm: bytes              # échantillons 16 bits signés, petit-boutiste, mono
    sample_rate: int
    model: str
    voice: str
    truncated: bool

    def wav(self) -> bytes:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(self.sample_rate)
            w.writeframes(self.pcm)
        return buf.getvalue()

    def mp3(self) -> bytes:
        """MP3 pour Telegram (sendVoice accepte OGG/OPUS, MP3 ou M4A). Nécessite le paquet `lameenc`."""
        import lameenc  # import tardif : optionnel en local (DLL bloquées sur certains Windows)

        enc = lameenc.Encoder()
        enc.set_bit_rate(48)
        enc.set_in_sample_rate(self.sample_rate)
        enc.set_channels(1)
        enc.set_quality(5)
        return bytes(enc.encode(self.pcm) + enc.flush())

    @property
    def duration_s(self) -> float:
        return len(self.pcm) / 2 / self.sample_rate


def clean_for_speech(text: str) -> tuple[str, bool]:
    """Retire la mise en forme Markdown (tableaux, titres, liens) et limite la longueur à une phrase complète."""
    t = re.sub(r"```.*?```", " ", text, flags=re.S)
    t = re.sub(r"^\s*\|.*\|\s*$", " ", t, flags=re.M)          # lignes de tableau
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)              # liens : garder le texte
    t = re.sub(r"[*_`#>]+", "", t)
    t = re.sub(r"^\s*[-•]\s+", "", t, flags=re.M)
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) <= MAX_TTS_CHARS:
        return t, False
    cut = t[:MAX_TTS_CHARS]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return (cut[:end + 1] if end > MAX_TTS_CHARS // 2 else cut).strip(), True


def parse_pcm_mime(mime: str | None) -> int:
    """Fréquence d'échantillonnage lue dans le type MIME (ex. « audio/L16;codec=pcm;rate=24000 »)."""
    m = (mime or "").lower()
    if not ("l16" in m or "pcm" in m):
        raise TTSRejected(f"Format audio inattendu : {mime!r} (attendu : PCM 16 bits).")
    rate = re.search(r"rate=(\d+)", m)
    if not rate:
        raise TTSRejected(f"Fréquence d'échantillonnage absente du type audio : {mime!r}.")
    return int(rate.group(1))


class GeminiSpeaker:
    def __init__(self, api_key: str, model: str, voice: str, *, client=None):
        if not model or not voice:
            raise ValueError("GEMINI_TTS_MODEL et GEMINI_TTS_VOICE doivent être renseignés (voir scripts/check_tts.py).")
        if client is None:
            from google import genai

            client = genai.Client(api_key=api_key)
        self._client = client
        self.model = model
        self.voice = voice

    async def synthesize(self, text: str, language: str | None = "fr") -> Speech:
        from google.genai import errors, types

        cleaned, truncated = clean_for_speech(text)
        if not cleaned:
            raise TTSRejected("Texte vide après nettoyage.")
        prompt = f"{STYLE.get(language or 'fr', STYLE['fr'])}\n{cleaned}"
        config = types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=self.voice))),
        )
        try:
            response = await self._client.aio.models.generate_content(model=self.model, contents=prompt, config=config)
        except errors.APIError as exc:
            if exc.code == 429:
                raise LLMRateLimited(60.0) from exc
            if exc.code in (400, 404):
                raise TTSRejected(f"Requête refusée par Gemini ({exc.code}) : modèle ou voix à vérifier.") from exc
            logger.warning("Gemini TTS en erreur : HTTP %s", exc.code)
            raise LLMUnavailable(f"Synthèse vocale indisponible (HTTP {exc.code}).") from exc
        except Exception as exc:  # noqa: BLE001 — erreur réseau du SDK
            logger.warning("Gemini TTS injoignable : %s", type(exc).__name__)
            raise LLMUnavailable("Synthèse vocale injoignable.") from exc

        for candidate in response.candidates or []:
            for part in (candidate.content.parts if candidate.content else None) or []:
                blob = part.inline_data
                if blob is not None and blob.data:
                    return Speech(pcm=bytes(blob.data), sample_rate=parse_pcm_mime(blob.mime_type), model=self.model,
                                  voice=self.voice, truncated=truncated)
        raise TTSRejected("Gemini n'a renvoyé aucun audio.")
