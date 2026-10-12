"""Stratified word error rate (WER) over a manifest + hypotheses.

WER = (substitutions + deletions + insertions) / words in the reference.
We report it overall and separately per utt_type (luganda / english / mixed),
because one overall number hides where a model breaks.
"""
import re
import pandas as pd
import jiwer


def normalize(text: str) -> str:
    """Lowercase, strip punctuation, collapse spaces.

    Keeps the apostrophe (used in Luganda) and ŋ. If the annotation rules
    change what counts as the same word, change it here, in one place.
    """
    text = str(text).lower()
    text = re.sub(r"[^\w\s'ŋ]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def stratified_wer(df: pd.DataFrame, ref_col="reference", hyp_col="hypothesis",
                   group_col="utt_type") -> pd.DataFrame:
    """Return one row per group plus an 'all' row: n_utts, n_ref_words, wer."""
    d = df.copy()
    d[ref_col] = d[ref_col].map(normalize)
    d[hyp_col] = d[hyp_col].fillna("").map(normalize)
    d = d[d[ref_col] != ""]  # jiwer cannot score an empty reference

    def score(sub: pd.DataFrame) -> dict:
        refs, hyps = sub[ref_col].tolist(), sub[hyp_col].tolist()
        return {
            "n_utts": len(sub),
            "n_ref_words": sum(len(r.split()) for r in refs),
            "wer": jiwer.wer(refs, hyps),
        }

    rows = [{"group": "all", **score(d)}]
    for name, sub in d.groupby(group_col):
        rows.append({"group": name, **score(sub)})
    return pd.DataFrame(rows)
