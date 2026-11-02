"""Load a pretrained speech model and turn 16 kHz audio into text.

The csasr command line and the hosted API both use this file, so a clip gets
the same transcript in both places.

torch and transformers are imported only when a model is loaded. The scoring
and manifest tools therefore work on a laptop without them.

The MMS and Sunbird Whisper code below is the code that produced the baseline
results in decisions.md (notebooks/01_baseline.ipynb). Two things have NOT been
run yet: the English setting of Sunbird Whisper, and the CPU path of either model.
"""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np
import pandas as pd

SAMPLE_RATE = 16000
LANGUAGES = ("lug", "eng", "auto")

MODELS: dict[str, dict] = {
    "mms": {
        "label": "MMS-1B-All",
        "hf_id": "facebook/mms-1b-all",
        "languages": ("lug", "eng"),  # one language adapter at a time; no auto-detect
    },
    "sunbird-whisper": {
        "label": "Sunbird Whisper large-v3",
        "hf_id": "Sunbird/asr-whisper-large-v3-salt",  # gated: needs a Hugging Face token
        "languages": ("lug", "eng", "auto"),
    },
}


class UnsupportedLanguage(ValueError):
    """The chosen language setting is not available for this model."""


def resolve_model(name: str) -> str:
    """Accept a short key ('mms') or a Hugging Face id ('facebook/mms-1b-all')."""
    if name in MODELS or name == "fake":
        return name
    for key, spec in MODELS.items():
        if spec["hf_id"] == name:
            return key
    raise ValueError(f"unknown model '{name}'. Choose from: {', '.join(MODELS)}")


def check_language(model: str, language: str) -> None:
    if language not in LANGUAGES:
        raise UnsupportedLanguage(f"language must be one of {', '.join(LANGUAGES)}")
    allowed = LANGUAGES if model == "fake" else MODELS[model]["languages"]
    if language not in allowed:
        raise UnsupportedLanguage(
            f"{model} does not support '{language}'. Choose one of: {', '.join(allowed)}")


def read_wav(path: str | Path) -> np.ndarray:
    """Read a 16 kHz mono 16-bit WAV (the manifest format) as floats in [-1, 1]."""
    with wave.open(str(path), "rb") as w:
        if w.getframerate() != SAMPLE_RATE or w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise ValueError(f"{path}: need 16 kHz mono 16-bit WAV. Run `csasr check-manifest` first.")
        data = w.readframes(w.getnframes())
    return pcm16_to_float(data)


def pcm16_to_float(data: bytes) -> np.ndarray:
    return np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768.0


class Transcriber:
    """One loaded model. transcribe() takes a float waveform at 16 kHz."""

    name = ""

    def transcribe(self, wave_16k: np.ndarray, language: str) -> str:
        raise NotImplementedError


class FakeTranscriber(Transcriber):
    """Stands in for a model, for tests and for trying the pipeline without a GPU."""

    name = "fake"

    def transcribe(self, wave_16k: np.ndarray, language: str) -> str:
        return f"[fake transcript, {len(wave_16k) / SAMPLE_RATE:.1f} s, {language}]"


def _device(device: str | None) -> str:
    if device:
        return device
    import torch
    return "cuda" if torch.cuda.is_available() else "cpu"


class MMSTranscriber(Transcriber):
    name = "mms"

    def __init__(self, device: str | None = None):
        import torch
        from transformers import AutoProcessor, Wav2Vec2ForCTC

        self._torch = torch
        self.device = _device(device)
        hf_id = MODELS["mms"]["hf_id"]
        self.processor = AutoProcessor.from_pretrained(hf_id)
        self.model = Wav2Vec2ForCTC.from_pretrained(hf_id).to(self.device).eval()
        self._adapter: str | None = None

    def transcribe(self, wave_16k: np.ndarray, language: str) -> str:
        check_language("mms", language)
        if language != self._adapter:  # switch the language adapter only when it changes
            self.processor.tokenizer.set_target_lang(language)
            self.model.load_adapter(language)
            self._adapter = language
        inputs = self.processor(wave_16k, sampling_rate=SAMPLE_RATE, return_tensors="pt").to(self.device)
        with self._torch.no_grad():
            logits = self.model(**inputs).logits
        return self.processor.decode(self._torch.argmax(logits, dim=-1)[0])


class SunbirdWhisperTranscriber(Transcriber):
    name = "sunbird-whisper"
    LUG_TOKEN_ID = 50355  # decodes to '<|ba|>': the model reuses an old token slot for Luganda

    def __init__(self, device: str | None = None):
        import torch
        import transformers

        self._torch = torch
        self.device = _device(device)
        self.dtype = torch.float16 if self.device == "cuda" else torch.float32
        hf_id = MODELS["sunbird-whisper"]["hf_id"]
        self.processor = transformers.WhisperProcessor.from_pretrained(hf_id)
        self.model = transformers.WhisperForConditionalGeneration.from_pretrained(
            hf_id, torch_dtype=self.dtype).to(self.device).eval()
        self._lug = self.processor.tokenizer.decode(self.LUG_TOKEN_ID)

    def transcribe(self, wave_16k: np.ndarray, language: str) -> str:
        check_language("sunbird-whisper", language)
        feats = self.processor(wave_16k, sampling_rate=SAMPLE_RATE, return_tensors="pt").input_features
        feats = feats.to(self.device, dtype=self.dtype)
        kwargs: dict = {"forced_decoder_ids": None}
        if language == "lug":
            kwargs["language"] = self._lug
        elif language == "eng":
            kwargs["language"] = "en"  # not yet run against this model
        # 'auto': leave the language unset so the model detects it
        with self._torch.no_grad():
            ids = self.model.generate(feats, **kwargs)
        return self.processor.batch_decode(ids, skip_special_tokens=True)[0]


def load_transcriber(name: str, device: str | None = None) -> Transcriber:
    """Load one model by key. Downloads the weights on first use."""
    key = resolve_model(name)
    if key == "fake":
        return FakeTranscriber()
    try:
        if key == "mms":
            return MMSTranscriber(device)
        return SunbirdWhisperTranscriber(device)
    except ImportError as exc:
        raise RuntimeError(
            "Running a model needs torch and transformers: pip install -e \".[models]\"") from exc


def transcribe_manifest(manifest: str | Path, model: str = "mms", language: str = "lug",
                        data_root: str | Path = "data", out: str | Path = "hypotheses.csv",
                        transcriber: Transcriber | None = None) -> pd.DataFrame:
    """Transcribe every utterance in a manifest and write the table with a 'hypothesis' column."""
    key = resolve_model(model)
    check_language(key, language)  # fail before the slow model load
    df = pd.read_csv(manifest, dtype=str, keep_default_na=False)
    tr = transcriber or load_transcriber(key)
    root = Path(data_root)
    df["hypothesis"] = [tr.transcribe(read_wav(root / p), language) for p in df["audio_path"]]
    df["model"] = key
    df["language"] = language
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df
