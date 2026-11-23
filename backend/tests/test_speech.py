"""Transcription vocale. Le service Groq est SIMULÉ (réponse scriptée) ; l'essai réel est documenté dans JOURNAL.md."""
import asyncio
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.services.speech.stt import MAX_BYTES, AudioRejected, GroqTranscriber, validate_audio


@pytest.mark.parametrize("name, size", [("voix.wav", 0), ("voix.wav", MAX_BYTES + 1), ("voix.exe", 100),
                                         ("sans_extension", 100), (None, 100)])
def test_rejected_files(name, size):
    with pytest.raises(AudioRejected):
        validate_audio(name, size)


@pytest.mark.parametrize("name", ["a.webm", "A.WAV", "note.m4a", "x.ogg", "x.mp3"])
def test_accepted_formats(name):
    assert validate_audio(name, 1000) in {"webm", "wav", "m4a", "ogg", "mp3"}


class FakeTranscriptions:
    def __init__(self, language="French", text=" Bonjour Finny. "):
        self.kwargs = None
        self.language, self.text = language, text

    async def create(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(text=self.text, model_extra={"language": self.language, "duration": 5.38})


def fake_client(**kw):
    t = FakeTranscriptions(**kw)

    async def close():
        return None

    return SimpleNamespace(audio=SimpleNamespace(transcriptions=t), close=close), t


def test_transcriber_maps_language_and_sends_vocabulary_prompt():
    client, calls = fake_client()
    tr = GroqTranscriber("k", "whisper-large-v3-turbo", client=client)
    out = asyncio.run(tr.transcribe(b"RIFF....", "voix.wav"))
    assert (out.text, out.language, out.duration_s) == ("Bonjour Finny.", "fr", 5.38)
    assert calls.kwargs["response_format"] == "verbose_json" and "Finny" in calls.kwargs["prompt"]
    assert calls.kwargs["model"] == "whisper-large-v3-turbo" and "language" not in calls.kwargs  # détection auto


def test_unknown_language_is_none_not_guessed():
    client, _ = fake_client(language="Spanish")
    out = asyncio.run(GroqTranscriber("k", "m", client=client).transcribe(b"x", "a.mp3"))
    assert out.language is None


def test_route(monkeypatch):
    from app import main

    client, _ = fake_client()
    monkeypatch.setattr(main, "build_transcriber", lambda s: GroqTranscriber("k", "m", client=client))
    with TestClient(main.app) as c:
        ok = c.post("/api/speech/transcribe", files={"audio": ("voix.webm", b"\x1aE\xdf\xa3data", "audio/webm")})
        assert ok.status_code == 200 and ok.json()["language"] == "fr"
        bad = c.post("/api/speech/transcribe", files={"audio": ("virus.exe", b"MZ", "application/octet-stream")})
        assert bad.status_code == 422


def test_route_empty_transcript_is_422(monkeypatch):
    from app import main

    client, _ = fake_client(text="   ")
    monkeypatch.setattr(main, "build_transcriber", lambda s: GroqTranscriber("k", "m", client=client))
    with TestClient(main.app) as c:
        r = c.post("/api/speech/transcribe", files={"audio": ("silence.wav", b"RIFF", "audio/wav")})
    assert r.status_code == 422


def test_route_not_configured_is_503(monkeypatch):
    from app import main

    monkeypatch.setattr(main, "build_transcriber", lambda s: None)
    with TestClient(main.app) as c:
        r = c.post("/api/speech/transcribe", files={"audio": ("v.wav", b"RIFF", "audio/wav")})
    assert r.status_code == 503
