"""Check a manifest CSV against docs/manifest_format.md before anything is scored.

A manifest has one row per utterance. This checks the columns, the labels and
the audio files, so a typo is caught here and not after a long model run.
Only the standard library reads the WAV headers, so no audio package is needed.
"""
from __future__ import annotations

import re
import wave
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

REQUIRED = ["utt_id", "audio_path", "speaker_id", "reference", "utt_type"]
UTT_TYPES = {"luganda", "english", "mixed"}
SPEAKER_ID = re.compile(r"^spk\d{2,}$")  # anonymous IDs only, never a name
MAX_SECONDS = 30.0  # Whisper reads at most 30 s; the plan is 3 to 15 s per utterance
MIN_SECONDS = 0.5
MAX_LISTED = 20


@dataclass
class ManifestReport:
    path: str
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    n_utts: int = 0
    n_speakers: int = 0
    minutes: float | None = None
    by_type: dict[str, int] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors

    def summary(self) -> str:
        lines = [f"Manifest: {self.path}"]
        if self.n_utts:
            audio = f"   Audio: {self.minutes:.1f} min" if self.minutes is not None else ""
            lines.append(f"Utterances: {self.n_utts}   Speakers: {self.n_speakers}{audio}")
            if self.by_type:
                lines.append("By type: " + ", ".join(f"{k} {v}" for k, v in sorted(self.by_type.items())))
        for label, items in (("ERROR", self.errors), ("WARNING", self.warnings)):
            for item in items[:MAX_LISTED]:
                lines.append(f"{label}: {item}")
            if len(items) > MAX_LISTED:
                lines.append(f"{label}: ... and {len(items) - MAX_LISTED} more")
        lines.append("OK" if self.ok else f"FAILED: {len(self.errors)} error(s)")
        return "\n".join(lines)


def _wav_info(path: Path) -> tuple[int, int, float]:
    """Return (sample rate, channels, seconds) from a WAV header."""
    with wave.open(str(path), "rb") as w:
        rate, channels, frames = w.getframerate(), w.getnchannels(), w.getnframes()
    return rate, channels, frames / rate if rate else 0.0


def check_manifest(path: str | Path, data_root: str | Path = "data",
                   check_audio: bool = True) -> ManifestReport:
    """Validate a manifest. Paths in audio_path are relative to data_root."""
    path = Path(path)
    report = ManifestReport(path=str(path))
    if not path.is_file():
        report.errors.append("manifest file not found")
        return report
    try:
        df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")
    except Exception as exc:  # unreadable or not CSV
        report.errors.append(f"cannot read the CSV as UTF-8: {exc}")
        return report

    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        report.errors.append(f"missing column(s): {', '.join(missing)}")
        return report
    if df.empty:
        report.errors.append("manifest has no rows")
        return report

    report.n_utts = len(df)
    report.n_speakers = df["speaker_id"].nunique()
    report.by_type = df["utt_type"].value_counts().to_dict()

    dup = df.loc[df["utt_id"].duplicated(), "utt_id"].unique()
    if len(dup):
        report.errors.append(f"duplicate utt_id: {', '.join(dup[:5])}")

    for i, row in df.iterrows():
        where = f"row {i + 2} ({row['utt_id'] or 'no utt_id'})"
        if not row["utt_id"].strip():
            report.errors.append(f"{where}: empty utt_id")
        unclear = "unclear" in str(row.get("notes", "")).lower()
        if unclear and not row["reference"].strip():
            report.warnings.append(f"{where}: marked unclear, left out of scoring")
        else:
            if not row["reference"].strip():
                report.errors.append(f"{where}: empty reference")
            if row["utt_type"] not in UTT_TYPES:
                report.errors.append(
                    f"{where}: utt_type '{row['utt_type']}' must be one of {', '.join(sorted(UTT_TYPES))}")
        if not SPEAKER_ID.match(row["speaker_id"]):
            report.warnings.append(
                f"{where}: speaker_id '{row['speaker_id']}' is not an anonymous ID like spk03. "
                "Never use a name.")

    if check_audio:
        root = Path(data_root)
        total = 0.0
        for i, row in df.iterrows():
            where = f"row {i + 2} ({row['utt_id']})"
            rel = Path(row["audio_path"])
            if rel.is_absolute() or ".." in rel.parts:
                report.errors.append(f"{where}: audio_path must be relative to the data folder, with no '..'")
                continue
            if rel.suffix.lower() != ".wav":
                report.errors.append(f"{where}: audio must be a .wav file (16 kHz mono)")
                continue
            file = root / rel
            if not file.is_file():
                report.errors.append(f"{where}: audio file not found: {file}")
                continue
            try:
                rate, channels, seconds = _wav_info(file)
            except (wave.Error, EOFError) as exc:
                report.errors.append(f"{where}: cannot read WAV ({exc})")
                continue
            if rate != 16000 or channels != 1:
                report.errors.append(f"{where}: audio is {rate} Hz, {channels} channel(s); need 16000 Hz mono")
            total += seconds
            if seconds > MAX_SECONDS:
                report.warnings.append(f"{where}: {seconds:.1f} s is longer than {MAX_SECONDS:.0f} s; split it")
            elif seconds < MIN_SECONDS:
                report.warnings.append(f"{where}: {seconds:.2f} s is very short")
        report.minutes = total / 60
    return report
