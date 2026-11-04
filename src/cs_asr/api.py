"""Hosted transcription API: send a short clip, get a transcript.

    uvicorn cs_asr.api:app --port 7860

    curl -F file=@clip.wav -F model=mms -F language=lug http://localhost:7860/transcribe

Privacy: audio is read into memory, transcribed, and thrown away. Nothing is
written to disk and nothing from the audio or the transcript is logged.

Settings (environment variables):
    CS_ASR_BACKEND          'fake' answers without loading a model (tests, front-end work)
    CS_ASR_ALLOWED_ORIGINS  comma-separated web pages allowed to call the API (default: any)
    CS_ASR_PRELOAD          comma-separated model keys to load at start-up, e.g. mms
    CS_ASR_MAX_BYTES        largest upload accepted (default 5000000)
    HF_TOKEN                Hugging Face token, needed for the gated Sunbird model
"""
from __future__ import annotations

import io
import logging
import os
import shutil
import subprocess
import threading
import time
import wave
from contextlib import asynccontextmanager

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from . import __version__
from .asr import (MODELS, SAMPLE_RATE, FakeTranscriber, Transcriber, check_language,
                  load_transcriber, pcm16_to_float, resolve_model)

log = logging.getLogger("cs_asr.api")

MAX_SECONDS = 30.0  # Whisper reads at most 30 s; also keeps a shared demo from being tied up


def decode_audio(data: bytes) -> np.ndarray:
    """Return a 16 kHz mono float waveform from the uploaded bytes.

    A 16 kHz mono 16-bit WAV (what the web page sends) is read directly. Anything
    else goes through ffmpeg when it is installed.
    """
    try:
        with wave.open(io.BytesIO(data), "rb") as w:
            if w.getframerate() == SAMPLE_RATE and w.getnchannels() == 1 and w.getsampwidth() == 2:
                return pcm16_to_float(w.readframes(w.getnframes()))
    except (wave.Error, EOFError):
        pass  # not a plain WAV; try ffmpeg
    if shutil.which("ffmpeg") is None:
        raise ValueError("send a 16 kHz mono 16-bit WAV file")
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", "pipe:0", "-f", "s16le", "-acodec", "pcm_s16le",
         "-ac", "1", "-ar", str(SAMPLE_RATE), "pipe:1"],
        input=data, capture_output=True, timeout=30)
    if proc.returncode != 0 or not proc.stdout:
        raise ValueError("could not read this audio file")
    return pcm16_to_float(proc.stdout)


class Registry:
    """Loads each model on first use and runs one clip at a time per process."""

    def __init__(self, fake: bool):
        self.fake = fake
        self._models: dict[str, Transcriber] = {}
        self._load_lock = threading.Lock()
        self._run_lock = threading.Lock()  # one GPU, one clip at a time

    def loaded(self, key: str) -> bool:
        return key in self._models

    def get(self, key: str) -> Transcriber:
        with self._load_lock:
            if key not in self._models:
                self._models[key] = FakeTranscriber() if self.fake else load_transcriber(key)
                device = getattr(self._models[key], "device", "none")
                logging.getLogger("uvicorn.error").info("Loaded %s on %s", key, device)  # shows whether the GPU is used
            return self._models[key]

    def transcribe(self, key: str, wave_16k: np.ndarray, language: str) -> str:
        model = self.get(key)
        with self._run_lock:
            return model.transcribe(wave_16k, language)


def create_app(fake: bool | None = None) -> FastAPI:
    if fake is None:
        fake = os.environ.get("CS_ASR_BACKEND", "") == "fake"
    max_bytes = int(os.environ.get("CS_ASR_MAX_BYTES", "5000000"))
    origins = [o.strip() for o in os.environ.get("CS_ASR_ALLOWED_ORIGINS", "*").split(",") if o.strip()]
    registry = Registry(fake)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        for key in filter(None, (k.strip() for k in os.environ.get("CS_ASR_PRELOAD", "").split(","))):
            try:
                registry.get(resolve_model(key))
            except Exception:  # keep serving; the model is retried on the first request
                log.exception("could not preload %s", key)
        yield

    app = FastAPI(title="Luganda-English transcription API", version=__version__, lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"],
                       allow_headers=["*"])
    app.state.registry = registry

    @app.get("/")
    def root() -> dict:
        return {"name": app.title, "version": __version__, "docs": "/docs", "health": "/health"}

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "backend": "fake" if fake else "real",
                "models": {k: {"loaded": registry.loaded(k)} for k in MODELS}}

    @app.get("/models")
    def models() -> list[dict]:
        return [{"key": k, "label": v["label"], "languages": list(v["languages"])} for k, v in MODELS.items()]

    @app.post("/transcribe")
    def transcribe(file: UploadFile = File(...), model: str = Form("mms"),
                   language: str = Form("lug")) -> dict:
        try:
            key = resolve_model(model)
            check_language(key, language)
        except ValueError as exc:  # unknown model, or a language this model lacks
            raise HTTPException(400, str(exc))

        data = file.file.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise HTTPException(413, f"file is larger than {max_bytes // 1_000_000} MB")
        try:
            wave_16k = decode_audio(data)
        except (ValueError, subprocess.TimeoutExpired) as exc:
            raise HTTPException(415, str(exc))
        seconds = len(wave_16k) / SAMPLE_RATE
        if seconds == 0:
            raise HTTPException(415, "the audio is empty")
        if seconds > MAX_SECONDS:
            raise HTTPException(413, f"clip is {seconds:.0f} s; the limit is {MAX_SECONDS:.0f} s")

        start = time.perf_counter()
        try:
            text = registry.transcribe(key, wave_16k, language)
        except Exception:
            log.exception("transcription failed for model %s", key)  # no audio or text in the log
            raise HTTPException(503, "this model is not available right now")
        return {"text": text, "model": key, "language": language,
                "audio_seconds": round(seconds, 2),
                "processing_seconds": round(time.perf_counter() - start, 2)}

    return app


app = create_app()
