"""Score the pilot recordings: pick the clips that count, score every model setting, add uncertainty.

Used by notebooks/03_pilot_eval.ipynb. Kept here, not in the notebook, so it can be tested.

Only the numbers leave the private data folder: this module writes no transcript text to the summary.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .evaluate import loose, normalize, stratified_wer
import jiwer

UTT_TYPES = ("luganda", "english", "mixed")
SMALL_N = 10  # below this many clips an interval says very little; the table flags it


def select_scored(df: pd.DataFrame) -> pd.DataFrame:
    """Clips that count: a typed reference, a valid type, and not marked unclear."""
    d = df.copy()
    d["reference"] = d["reference"].fillna("").astype(str)
    d["notes"] = d["notes"].fillna("").astype(str) if "notes" in d else ""
    keep = (d["reference"].str.strip() != "") & d["utt_type"].isin(UTT_TYPES) & ~d["notes"].str.contains("unclear")
    return d[keep].reset_index(drop=True)


def bootstrap_wer(df: pd.DataFrame, n: int = 1000, seed: int = 0) -> tuple[float, float]:
    """95% interval for WER by resampling clips with replacement."""
    refs = [normalize(r) for r in df["reference"]]
    hyps = [normalize(h) for h in df["hypothesis"].fillna("")]
    if len(refs) < 2:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        idx = rng.integers(0, len(refs), len(refs))
        out.append(jiwer.wer([refs[i] for i in idx], [hyps[i] for i in idx]))
    lo, hi = np.percentile(out, [2.5, 97.5])
    return (float(lo), float(hi))


def summarise_run(hyp: pd.DataFrame, model: str, language: str, n_boot: int = 1000) -> pd.DataFrame:
    """One row per group (all, each clip type, overlap clips) for one model setting."""
    d = select_scored(hyp)
    if d.empty:
        return pd.DataFrame()
    table = stratified_wer(d)
    ov = d[d["notes"].str.contains("overlap")]
    if len(ov):
        extra = stratified_wer(ov.assign(utt_type="overlap clips")).query("group == 'overlap clips'")
        table = pd.concat([table, extra], ignore_index=True)
    subsets = {"all": d, **{t: d[d["utt_type"] == t] for t in UTT_TYPES}, "overlap clips": ov}
    cis = {g: bootstrap_wer(s, n_boot) for g, s in subsets.items() if len(s)}
    table["wer_low"] = table["group"].map(lambda g: cis.get(g, (np.nan, np.nan))[0])
    table["wer_high"] = table["group"].map(lambda g: cis.get(g, (np.nan, np.nan))[1])
    table["small_n"] = table["n_utts"] < SMALL_N
    table.insert(0, "language", language)
    table.insert(0, "model", model)
    return table
