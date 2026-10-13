"""Summaries over saved result CSVs (columns: reference, hypothesis, ...).

No GPU or model needed: this only reads the CSVs in results/.
"""
import re
import pandas as pd
import jiwer
from .evaluate import normalize, stratified_wer


def _collapse(text: str) -> str:
    """Squeeze repeated letters (kkooti -> kooti, aa -> a) to show how much
    of the error is only letter length."""
    return re.sub(r"(.)\1+", r"\1", text)


def summarise(paths: dict) -> pd.DataFrame:
    """One row per run: {run name: csv path}. Columns: utts, words, wer, cer,
    cer_loose, wer_no_double_letters, exact_sentences."""
    rows = []
    for name, path in paths.items():
        d = pd.read_csv(path)
        d["hypothesis"] = d["hypothesis"].fillna("")
        base = stratified_wer(d).iloc[0]
        r, h = d["reference"].map(normalize), d["hypothesis"].map(normalize)
        keep = r != ""
        r, h = r[keep].tolist(), h[keep].tolist()
        rows.append({
            "run": name,
            "utts": int(base["n_utts"]),
            "words": int(base["n_ref_words"]),
            "wer": base["wer"],
            "cer": base["cer"],
            "cer_loose": base["cer_loose"],
            "wer_no_double_letters": jiwer.wer([_collapse(x) for x in r],
                                               [_collapse(x) for x in h]),
            "exact_sentences": f"{sum(a == b for a, b in zip(r, h))}/{len(r)}",
        })
    return pd.DataFrame(rows)


def show_mistakes(path: str, n: int = 15) -> pd.DataFrame:
    """First n rows where the cleaned hypothesis differs from the reference."""
    d = pd.read_csv(path)
    d["hypothesis"] = d["hypothesis"].fillna("")
    diff = d["reference"].map(normalize) != d["hypothesis"].map(normalize)
    return d.loc[diff, ["id", "reference", "hypothesis"]].head(n)
