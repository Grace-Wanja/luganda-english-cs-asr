"""Build web/data/showcase.json from the result CSVs, for the Errors and Results pages.

    python scripts/build_showcase.py

The page then works with no server: it shows saved results. Re-run this after any
new results/*.csv. Words are shown the way they are scored (lower case, no punctuation).
"""
import json
import sys
from pathlib import Path

import jiwer
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cs_asr.evaluate import normalize, stratified_wer  # noqa: E402

RUNS = [
    {"key": "mms_fleurs", "model": "MMS-1B-All", "dataset": "FLEURS Luganda test",
     "file": "results/mms_fleurs_test_full.csv"},
    {"key": "mms_salt", "model": "MMS-1B-All", "dataset": "SALT Luganda test",
     "file": "results/mms_salt_lug.csv"},
    {"key": "whisper_salt", "model": "Sunbird Whisper large-v3", "dataset": "SALT Luganda test",
     "file": "results/whisper_salt_lug.csv"},
]
FEATURED = {
    "id": 4298,
    "english": "west nile press association",
    "note": "We marked them by hand for illustration; the final labels will follow the annotation rules.",
}


def align(ref: str, hyp: str) -> list[dict]:
    """Word-by-word alignment, the same one WER counts. Returns chunks t = = | s | d | i."""
    r, h = ref.split(), hyp.split()
    if not h:
        return [{"t": "d", "r": ref, "h": ""}] if r else []
    chunks = []
    for c in jiwer.process_words(ref, hyp).alignments[0]:
        t = {"equal": "=", "substitute": "s", "delete": "d", "insert": "i"}[c.type]
        chunks.append({"t": t, "r": " ".join(r[c.ref_start_idx:c.ref_end_idx]),
                       "h": " ".join(h[c.hyp_start_idx:c.hyp_end_idx])})
    return chunks


def clip_errors(chunks: list[dict], n_ref: int) -> float:
    wrong = sum(max(len(c["r"].split()), len(c["h"].split())) for c in chunks if c["t"] != "=")
    return round(wrong / n_ref, 3) if n_ref else 0.0


def main() -> None:
    summary, frames = [], {}
    for run in RUNS:
        df = pd.read_csv(ROOT / run["file"])
        frames[run["key"]] = df
        row = stratified_wer(df).query("group == 'all'").iloc[0]
        summary.append({**{k: run[k] for k in ("key", "model", "dataset")},
                        "clips": int(row.n_utts), "words": int(row.n_ref_words),
                        "wer": round(float(row.wer), 4), "cer": round(float(row.cer), 4),
                        "cer_loose": round(float(row.cer_loose), 4)})

    # The same sentence is read by several speakers, so a clip is (id, speaker).
    mms = frames["mms_salt"].set_index(["id", "speaker_id"])
    wh = frames["whisper_salt"].set_index(["id", "speaker_id"])
    clips = []
    for cid in mms.index.intersection(wh.index):
        ref = normalize(mms.loc[cid, "reference"])
        if not ref:
            continue
        item = {"id": int(cid[0]), "speaker": int(cid[1]), "ref": ref, "words": len(ref.split())}
        for key, df in (("mms", mms), ("whisper", wh)):
            hyp = normalize(df.loc[cid, "hypothesis"] if pd.notna(df.loc[cid, "hypothesis"]) else "")
            ops = align(ref, hyp)
            item[key] = {"ops": ops, "err": clip_errors(ops, item["words"])}
        clips.append(item)

    out = {"clips": clips, "runs": summary, "featured": FEATURED,
           "note": "SALT and FLEURS are not code-switched sets. They are the baseline before our own recordings."}
    path = ROOT / "web" / "data" / "showcase.json"
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)}: {len(clips)} clips, {path.stat().st_size // 1024} KB")
    for s in summary:
        print(f"  {s['model']:26} {s['dataset']:20} WER {s['wer']:.3f}  CER {s['cer']:.3f}")


if __name__ == "__main__":
    main()
