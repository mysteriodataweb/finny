"""Tests de la Phase 8 : synthèse vocale (Gemini simulé) et bot Telegram (Bot simulé). Aucun appel réseau."""
import asyncio
import io
import json
import wave
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.services.ai.agent import FinnyAgent
from app.services.ai.llm import LLMReply, ToolCall
from app.services.ai.tools import ToolContext
from app.services.speech.stt import Transcript
from app.services.speech.tts import GeminiSpeaker, Speech, TTSRejected, clean_for_speech, parse_pcm_mime
from app.services.telegram.bot import FinnyTelegram, TelegramDeps, split_message, to_plain_text
from tests.test_agent import ScriptedLLM, _engine_with_quote

PCM = b"\x00\x01" * 2400  # 0,1 s à 24 kHz (fixture)


def run(coro):
    return asyncio.run(coro)


# ------------------------------------------------------------------ synthèse vocale
class FakeGenAI:
    """Imite client.aio.models.generate_content (SDK google-genai) : renvoie une réponse avec inline_data."""

    def __init__(self, mime="audio/L16;codec=pcm;rate=24000", data=PCM, error=None):
        self.calls = []
        blob = SimpleNamespace(data=data, mime_type=mime)
        self.response = SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(
            parts=[SimpleNamespace(inline_data=blob)]))])
        self.error = error
        self.aio = SimpleNamespace(models=SimpleNamespace(generate_content=self._generate))

    async def _generate(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        if self.error:
            raise self.error
        return self.response


def test_speaker_sends_voice_config_and_returns_wav():
    fake = FakeGenAI()
    speech = run(GeminiSpeaker("k", "modele-tts", "VoixTest", client=fake).synthesize("**Bonjour** le marché.", "fr"))
    call = fake.calls[0]
    assert call["model"] == "modele-tts"
    assert call["config"].response_modalities == ["AUDIO"]
    assert call["config"].speech_config.voice_config.prebuilt_voice_config.voice_name == "VoixTest"
    assert "calme" in call["contents"] and "**" not in call["contents"]
    with wave.open(io.BytesIO(speech.wav())) as w:
        assert w.getframerate() == 24000 and w.getnchannels() == 1 and w.getsampwidth() == 2
    assert speech.duration_s == pytest.approx(0.1)


def test_speaker_rejects_unexpected_audio_format():
    with pytest.raises(TTSRejected):
        run(GeminiSpeaker("k", "m", "v", client=FakeGenAI(mime="audio/mpeg")).synthesize("Bonjour", "fr"))


def test_speaker_requires_model_and_voice():
    with pytest.raises(ValueError):
        GeminiSpeaker("k", "", "v", client=FakeGenAI())


def test_mime_rate_is_read_not_assumed():
    assert parse_pcm_mime("audio/L16;codec=pcm;rate=16000") == 16000
    with pytest.raises(TTSRejected):
        parse_pcm_mime("audio/L16;codec=pcm")


def test_clean_for_speech_strips_markdown_and_truncates_on_sentence():
    text, truncated = clean_for_speech("# Titre\n| a | b |\n**Fait** : [source](http://x). " + "Phrase. " * 300)
    assert "#" not in text and "|" not in text and "http" not in text and truncated and text.endswith(".")


def test_mp3_encoding_for_telegram():
    mp3 = Speech(PCM, 24000, "m", "v", False).mp3()
    assert len(mp3) > 0  # lameenc installé (requirements.txt)


# ------------------------------------------------------------------ bot Telegram
class FakeFile:
    async def download_as_bytearray(self):
        return bytearray(b"OggS...")


class FakeBot:
    def __init__(self):
        self.sent, self.voices, self.actions = [], [], []

    async def initialize(self):
        pass

    async def send_message(self, chat_id, text):
        self.sent.append((chat_id, text))

    async def send_voice(self, chat_id, voice, duration=None, caption=None):
        self.voices.append((chat_id, len(voice), duration))

    async def send_chat_action(self, chat_id, action):
        self.actions.append(action)

    async def get_file(self, file_id):
        return FakeFile()


class FakeTranscriber:
    async def transcribe(self, data, filename, language=None):
        assert filename.endswith(".ogg") and data.startswith(b"OggS")
        return Transcript(text="Comment va le marché ?", language="fr", duration_s=2.0, model="whisper-test")


class FakeSpeaker:
    async def synthesize(self, text, language):
        return Speech(PCM, 24000, "m", "v", False)


def update(chat_id=42, text=None, voice=False, update_id=1):
    message = {"message_id": 1, "date": 1764000000, "chat": {"id": chat_id, "type": "private"}}
    if text is not None:
        message["text"] = text
    if voice:
        message["voice"] = {"file_id": "f1", "file_unique_id": "u1", "duration": 2, "file_size": 1000}
    return {"update_id": update_id, "message": message}


def make_bot(llm_replies=None, allowed=frozenset({42})):
    agent = FinnyAgent(ScriptedLLM(llm_replies or [LLMReply("Le **marché** est calme (données de test).", [])]),
                       ToolContext(_engine_with_quote(), None))
    deps = TelegramDeps(engine=_engine_with_quote(), agent=agent, transcriber=FakeTranscriber(), speaker=FakeSpeaker())
    fake = FakeBot()
    return FinnyTelegram(fake, deps, set(allowed)), fake


def test_unknown_chat_only_learns_its_id_and_costs_nothing():
    bot, fake = make_bot()
    run(bot.handle_update(update(chat_id=7, text="/start")))
    assert "Identifiant de ce chat : 7" in fake.sent[0][1]
    run(bot.handle_update(update(chat_id=7, text="Analyse NVDA", update_id=2)))
    assert len(fake.sent) == 1  # ignoré : aucun appel à l'IA


def test_text_question_answered_in_plain_text_with_disclaimer():
    bot, fake = make_bot()
    run(bot.handle_update(update(text="Comment va le marché ?")))
    reply = fake.sent[-1][1]
    assert "**" not in reply and "marché est calme" in reply and "pas un conseil" in reply
    assert fake.voices == []  # question écrite : réponse écrite


def test_voice_message_transcribed_then_answered_with_voice():
    bot, fake = make_bot()
    run(bot.handle_update(update(voice=True)))
    assert fake.sent[0][1].startswith("Transcription : « Comment va le marché ? »")
    assert len(fake.voices) == 1 and fake.voices[0][2] == 0


def test_duplicate_update_is_processed_once():
    bot, fake = make_bot([LLMReply("Réponse.", [])])
    run(bot.handle_update(update(text="Question")))
    run(bot.handle_update(update(text="Question")))
    assert len(fake.sent) == 1


def test_market_command_and_proposals_are_not_executable_from_telegram():
    proposal = {"symbol": "AAPL", "side": "buy", "order_type": "market", "amount": 10,
                "rationale": "Risques d'abord : test de proposition."}
    bot, fake = make_bot([LLMReply(None, [ToolCall("c1", "propose_virtual_order", json.dumps(proposal))]),
                          LLMReply("Proposition prudente.", [])])
    run(bot.handle_update(update(text="/market")))
    assert "ETF SPY" in fake.sent[0][1] and "différés" in fake.sent[0][1]
    run(bot.handle_update(update(text="Propose un achat", update_id=2)))
    assert "À confirmer dans l'application web" in fake.sent[-1][1]


def test_portfolio_without_database():
    bot, fake = make_bot()
    run(bot.handle_update(update(text="/portfolio")))
    assert "base de données non configurée" in fake.sent[0][1]


def test_split_and_plain_text_helpers():
    parts = split_message("a" * 5000)
    assert [len(p) for p in parts] == [4096, 904]
    assert to_plain_text("## Titre\n- **gras** [lien](http://x)") == "Titre\n• gras lien (http://x)"


# ------------------------------------------------------------------ routes
def test_webhook_requires_secret(monkeypatch):
    from app import config, main

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:TEST")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "s3cret")
    config.get_settings.cache_clear()
    try:
        monkeypatch.setattr(main, "settings", config.get_settings())
        monkeypatch.setattr(main, "build_engine", lambda s: _engine_with_quote())
        with TestClient(main.app) as c:
            handled = []

            async def fake_handle(u):
                handled.append(u)
            c.app.state.telegram.handle_update = fake_handle
            assert c.post("/api/telegram/webhook", json=update(text="hi")).status_code == 403
            r = c.post("/api/telegram/webhook", json=update(text="hi"),
                       headers={"X-Telegram-Bot-Api-Secret-Token": "s3cret"})
            assert r.status_code == 200 and handled and handled[0]["update_id"] == 1
    finally:
        config.get_settings.cache_clear()


def test_synthesize_route_not_configured_is_503(monkeypatch):
    from app import main

    monkeypatch.setattr(main, "build_engine", lambda s: _engine_with_quote())
    with TestClient(main.app) as c:
        assert c.post("/api/speech/synthesize", json={"text": "Bonjour"}).status_code == 503
        c.app.state.speaker = GeminiSpeaker("k", "m", "v", client=FakeGenAI())
        r = c.post("/api/speech/synthesize", json={"text": "Bonjour le marché"})
        assert r.status_code == 200 and r.headers["content-type"] == "audio/wav" and r.content[:4] == b"RIFF"
