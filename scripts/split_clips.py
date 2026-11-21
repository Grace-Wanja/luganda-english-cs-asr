"""Cut recordings into short clips and start a draft manifest.

Two ways to use it (from the repo folder):

  A. Conversations (several people): label the turns in Audacity first.
     python scripts/split_clips.py data/raw/conv01 --labels
     For every recording, an Audacity label file with the same name and .txt
     (conv01.m4a -> conv01.txt) gives the start, end and speaker of each turn.
     Label text: the speaker code (spk02), plus the word "overlap" if someone
     talks over them (spk02 overlap). Unlabelled stretches are skipped.

  B. One speaker per folder: cut automatically at pauses.
     python scripts/split_clips.py data/raw/spk01 --speaker spk01

What mode B does, for every audio file in the folder:
  1. ffmpeg converts it to 16 kHz mono 16-bit WAV (the format both models need).
  2. It finds the quiet gaps between phrases.
  3. It joins phrases into clips of about 3 to 15 seconds, cutting only in gaps.
  4. It saves the clips to data/clips/<speaker>/ and adds one row per clip to
     data/manifests/pilot.csv, with reference and utt_type left empty for you.

It never edits your original recordings. Running it again for the same speaker
replaces that speaker's clips and rows, so you can re-run with other settings.
Clips longer than 15 s are marked LONG in the notes column: listen and cut by hand.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import librosa
import numpy as np
import pandas as pd
import soundfile as sf

SR = 16000
AUDIO = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".opus", ".flac", ".amr", ".3gp"}
COLUMNS = ["utt_id", "audio_path", "speaker_id", "reference", "utt_type",
           "source_file", "start_s", "end_s", "notes"]


def _is_16k_mono_wav(path: Path) -> bool:
    try:
        with wave.open(str(path), "rb") as w:
            return w.getframerate() == SR and w.getnchannels() == 1 and w.getsampwidth() == 2
    except (wave.Error, EOFError):
        return False


def to_16k_mono(src: Path, dst: Path) -> None:
    if _is_16k_mono_wav(src):  # already in the right format: no ffmpeg needed
        shutil.copyfile(src, dst)
        return
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg not found. Install it (see the steps) and open a new terminal.")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src),
                    "-ac", "1", "-ar", str(SR), "-sample_fmt", "s16", str(dst)], check=True)


def find_clips(y: np.ndarray, top_db: float, min_s: float, max_s: float) -> list[tuple[int, int]]:
    """Speech regions from librosa, joined so each clip is about min_s to max_s long."""
    regions = librosa.effects.split(y, top_db=top_db, frame_length=1024, hop_length=256)
    clips: list[list[int]] = []
    for start, end in regions:
        if clips:
            cur_len = (clips[-1][1] - clips[-1][0]) / SR
            joined_len = (end - clips[-1][0]) / SR
            if cur_len < min_s and joined_len <= max_s:
                clips[-1][1] = end  # too short on its own: join with the next phrase
                continue
        clips.append([start, end])
    if len(clips) > 1 and (clips[-1][1] - clips[-1][0]) / SR < min_s \
            and (clips[-1][1] - clips[-2][0]) / SR <= max_s:
        clips[-2][1] = clips.pop()[1]
    pad = int(0.15 * SR)  # keep a little silence so first and last sounds are not clipped
    return [(max(0, s - pad), min(len(y), e + pad)) for s, e in clips]


def read_labels(path: Path) -> list[tuple[float, float, str, bool]]:
    """Audacity label export: start<TAB>end<TAB>text. Returns (start, end, speaker, overlap)."""
    out = []
    for i, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        parts = line.split("\t")
        if len(parts) < 3 or parts[0].startswith("\\"):  # skip blank and frequency lines
            continue
        m = re.match(r"(spk\d{2,})\s*(.*)", parts[2].strip().lower())  # also accepts "spk03overlap"
        if not m:
            raise SystemExit(f"{path.name} line {i}: label '{parts[2]}' must start with a speaker code like spk02")
        out.append((float(parts[0]), float(parts[1]), m.group(1), "overlap" in m.group(2)))
    if not out:
        raise SystemExit(f"{path.name} has no labels")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("folder", help="folder of recordings, e.g. data/raw/conv01 or data/raw/spk01")
    ap.add_argument("--labels", action="store_true",
                    help="cut at the turns marked in Audacity label files (for conversations)")
    ap.add_argument("--speaker", help="mode B only: anonymous ID like spk01, never a name")
    ap.add_argument("--data-root", default="data")
    ap.add_argument("--manifest", default="data/manifests/pilot.csv")
    ap.add_argument("--top-db", type=float, default=35,
                    help="mode B: how quiet counts as a pause. Lower = more cuts. Try 30 to 40.")
    ap.add_argument("--min", type=float, default=3.0, dest="min_s")
    ap.add_argument("--max", type=float, default=15.0, dest="max_s")
    a = ap.parse_args()
    if not a.labels and not a.speaker:
        raise SystemExit("Give --labels (conversations) or --speaker spkNN (one speaker per folder).")
    if a.speaker and not re.fullmatch(r"spk\d{2,}", a.speaker):
        raise SystemExit("--speaker must be an anonymous code like spk01, never a name.")

    folder = Path(a.folder)
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in AUDIO)
    if not files:
        raise SystemExit(f"No audio files found in {folder}")
    group = folder.name if a.labels else a.speaker  # clip IDs start with this
    if a.labels:
        missing = [f.name for f in files if not f.with_suffix(".txt").is_file()]
        if missing:
            raise SystemExit("No Audacity label file for: " + ", ".join(missing)
                             + ". Export labels as <same name>.txt next to each recording.")
    root = Path(a.data_root)
    out_dir = root / "clips" / group

    man = Path(a.manifest)
    old = pd.read_csv(man, dtype=str, keep_default_na=False) if man.exists() else None
    if old is not None:
        mine = old["utt_id"].str.startswith(group + "_")
        if (old.loc[mine, "reference"] != "").any():
            raise SystemExit(f"{man} already has transcripts for {group}. "
                             "Re-cutting would lose them. Move that file aside first.")
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    rows, n, skipped = [], 0, []
    with tempfile.TemporaryDirectory() as tmp:
        for f in files:
            wav = Path(tmp) / "converted.wav"
            to_16k_mono(f, wav)
            y, _ = librosa.load(wav, sr=SR, mono=True)
            if a.labels:
                segs = [(int(st * SR), int(en * SR), spk, ov) for st, en, spk, ov in read_labels(f.with_suffix(".txt"))]
            else:
                segs = [(s, e, a.speaker, False) for s, e in find_clips(y, a.top_db, a.min_s, a.max_s)]
            for s, e, spk, overlap in segs:
                s, e = max(0, s), min(len(y), e)
                if e - s < 0.3 * SR:  # a point label (click, not drag) has no length
                    skipped.append(f"{f.name} at {s / SR:.1f} s ({spk})")
                    continue
                n += 1
                utt = f"{group}_{n:04d}"
                sf.write(out_dir / f"{utt}.wav", y[s:e], SR, subtype="PCM_16")
                dur = (e - s) / SR
                notes = []
                if overlap:
                    notes.append("overlap")
                if dur > 30:
                    notes.append("LONG: over 30 s, split it")
                elif dur > a.max_s:
                    notes.append("long: check")
                elif dur < 1.0:
                    notes.append("SHORT: check")
                rows.append({"utt_id": utt, "audio_path": f"clips/{group}/{utt}.wav",
                             "speaker_id": spk, "reference": "", "utt_type": "",
                             "source_file": f.name, "start_s": round(s / SR, 2),
                             "end_s": round(e / SR, 2), "notes": "; ".join(notes)})

    man.parent.mkdir(parents=True, exist_ok=True)
    new = pd.DataFrame(rows, columns=COLUMNS)
    if old is not None:
        new = pd.concat([old[~old["utt_id"].str.startswith(group + "_")], new], ignore_index=True)
    new.to_csv(man, index=False, encoding="utf-8")

    lengths = [r["end_s"] - r["start_s"] for r in rows]
    print(f"{group}: {len(files)} file(s) -> {len(rows)} clips, {sum(lengths) / 60:.1f} min")
    print(f"Clip length: shortest {min(lengths):.1f} s, longest {max(lengths):.1f} s")
    spk = pd.Series([r["speaker_id"] for r in rows]).value_counts()
    print("Clips per speaker: " + ", ".join(f"{k} {v}" for k, v in spk.items()))
    ov = sum("overlap" in r["notes"] for r in rows)
    if ov:
        print(f"Marked overlap: {ov} clip(s)")
    if skipped:
        print(f"Skipped {len(skipped)} label(s) with no length (drag over the speech, do not just click): "
              + "; ".join(skipped))
    print(f"Clips:    {out_dir}\nManifest: {man}")


if __name__ == "__main__":
    main()
