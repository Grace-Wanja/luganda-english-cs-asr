import wave
from pathlib import Path

import pandas as pd
import pytest


def write_wav(path: Path, seconds: float = 1.0, rate: int = 16000, channels: int = 1) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(seconds * rate) * channels)
    return path


@pytest.fixture
def pilot(tmp_path):
    """A tiny valid pilot: three utterances, two speakers, in tmp_path/data."""
    data = tmp_path / "data"
    rows = [
        ("spk01_0001", "raw/spk01/a.wav", "spk01", "ndi mu office", "mixed"),
        ("spk01_0002", "raw/spk01/b.wav", "spk01", "nsiima nnyo", "luganda"),
        ("spk02_0001", "raw/spk02/a.wav", "spk02", "see you tomorrow", "english"),
    ]
    for _, rel, *_ in rows:
        write_wav(data / rel, seconds=2.0)
    manifest = tmp_path / "pilot.csv"
    pd.DataFrame(rows, columns=["utt_id", "audio_path", "speaker_id", "reference", "utt_type"]).to_csv(
        manifest, index=False)
    return manifest, data
