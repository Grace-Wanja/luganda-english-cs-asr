import io
import shutil
import subprocess
import wave

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from cs_asr import api  # noqa: E402


def wav_bytes(seconds=2.0, rate=16000, channels=1) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(seconds * rate) * channels)
    return buf.getvalue()


@pytest.fixture
def client():
    return TestClient(api.create_app(fake=True))


def post(client, data, model="mms", language="lug", name="clip.wav"):
    return client.post("/transcribe", files={"file": (name, data, "audio/wav")},
                       data={"model": model, "language": language})


def test_health_and_models(client):
    h = client.get("/health").json()
    assert h["status"] == "ok" and h["backend"] == "fake" and set(h["models"]) == {"mms", "sunbird-whisper"}
    m = {x["key"]: x for x in client.get("/models").json()}
    assert m["mms"]["languages"] == ["lug", "eng"]
    assert m["sunbird-whisper"]["languages"] == ["lug", "eng", "auto"]


def test_transcribe_returns_text_and_timing(client):
    r = post(client, wav_bytes(2.0))
    assert r.status_code == 200
    body = r.json()
    assert body["model"] == "mms" and body["language"] == "lug"
    assert body["audio_seconds"] == 2.0 and "fake transcript" in body["text"]
    assert client.get("/health").json()["models"]["mms"]["loaded"] is True


def test_whisper_auto_is_allowed_but_mms_auto_is_not(client):
    assert post(client, wav_bytes(), model="sunbird-whisper", language="auto").status_code == 200
    r = post(client, wav_bytes(), model="mms", language="auto")
    assert r.status_code == 400 and "does not support" in r.json()["detail"]


def test_unknown_model_and_language(client):
    assert post(client, wav_bytes(), model="gpt-4").status_code == 400
    assert post(client, wav_bytes(), language="fr").status_code == 400


def test_garbage_and_empty_uploads_are_rejected(client):
    assert post(client, b"this is not audio").status_code == 415
    assert post(client, wav_bytes(0.0)).status_code == 415


def test_too_long_and_too_large(client, monkeypatch):
    r = post(client, wav_bytes(31))
    assert r.status_code == 413 and "limit" in r.json()["detail"]
    monkeypatch.setenv("CS_ASR_MAX_BYTES", "1000")
    small = TestClient(api.create_app(fake=True))
    assert post(small, wav_bytes(2.0)).status_code == 413


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_other_formats_and_rates_go_through_ffmpeg(client):
    # 44.1 kHz stereo input, converted to Ogg by ffmpeg, like a phone recording
    ogg = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "wav", "-i", "pipe:0", "-f", "ogg", "pipe:1"],
        input=wav_bytes(1.5, rate=44100, channels=2), capture_output=True, check=True).stdout
    r = post(client, ogg, name="clip.ogg")
    assert r.status_code == 200 and abs(r.json()["audio_seconds"] - 1.5) < 0.1


def test_model_failure_gives_a_safe_message(monkeypatch):
    app = api.create_app(fake=False)

    def boom(_name):
        raise OSError("401 gated repo: token abc123")  # must not reach the client

    monkeypatch.setattr(api, "load_transcriber", boom)
    r = post(TestClient(app), wav_bytes())
    assert r.status_code == 503 and "abc123" not in r.text


def test_cors_allows_the_page_origin(monkeypatch):
    monkeypatch.setenv("CS_ASR_ALLOWED_ORIGINS", "https://grace-wanja.github.io")
    c = TestClient(api.create_app(fake=True))
    ok = c.get("/health", headers={"Origin": "https://grace-wanja.github.io"})
    assert ok.headers["access-control-allow-origin"] == "https://grace-wanja.github.io"
    other = c.get("/health", headers={"Origin": "https://example.com"})
    assert "access-control-allow-origin" not in other.headers
