"""Build a Luganda spelling list for the transcription tool from SALT's Luganda text.

    pip install huggingface_hub pyarrow
    hf auth login                 # once, with your Hugging Face token (SALT is gated)
    python scripts/build_wordlist.py

Writes data/wordlist_lug.txt: one word and how often it appears, most common first.
It reads only the text column of SALT's Parquet files, so no audio is downloaded.
The test split is never used. Add your own Luganda text files with --extra a.txt b.txt.

The list helps you spell consistently. It is not a dictionary: it has no meanings,
and a word missing from it may still be correct (names, English, rare words).
"""
from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path

REPO = "datasets/Sunbird/salt"
LUG_CONFIGS = ("multispeaker-lug", "studio-lug")  # Luganda speech configs; their column "text" is Luganda
LUG_COLUMNS = re.compile(r"^(lug|lug_text|luganda)$")  # text-only configs name the Luganda column this way


def words_of(text: str) -> list[str]:
    text = text.lower().replace("’", "'").replace("‘", "'")
    return [w.strip("'-") for w in re.findall(r"[^\W\d_]+(?:['-][^\W\d_]+)*", text) if w.strip("'-")]


def is_test(path: str, root: str = "") -> bool:
    """True for files of the test split. Only the part of the path below root is looked at."""
    rel = path.replace("\\", "/")
    root = root.replace("\\", "/").split("@")[0].strip("/")
    if root and root in rel:
        rel = rel.split(root, 1)[1]
    parts = rel.lower().split("/")
    return any(p in ("test", "partial-test") or p.startswith("test-") or p.startswith("test_") or p.startswith("test.") for p in parts)


def pick_column(path: str, names: list[str]) -> str | None:
    lug = [n for n in names if LUG_COLUMNS.match(n.lower())]
    if lug:
        return lug[0]
    if "text" in names and any(c in path for c in LUG_CONFIGS):
        return "text"
    return None


def salt_text(fs, roots: list[str]) -> tuple[list[str], list[str]]:
    """Luganda sentences from every non-test Parquet file under the roots. Reads one column only."""
    import pyarrow.parquet as pq

    sentences, used = [], []
    for root in roots:
        try:
            files = sorted(f for f in fs.glob(f"{root}/**/*.parquet") if not is_test(f, root))
        except Exception as exc:  # branch missing, no access, offline
            print(f"  could not list {root}: {str(exc)[:120]}")
            continue
        for f in files:
            try:
                with fs.open(f, "rb") as fh:
                    pf = pq.ParquetFile(fh)
                    col = pick_column(f, pf.schema_arrow.names)
                    if not col:
                        continue
                    sentences += [s for s in pf.read(columns=[col]).column(col).to_pylist() if isinstance(s, str)]
                    used.append(f"{f} [{col}]")
            except Exception as exc:
                print(f"  skipped {f}: {str(exc)[:120]}")
        if used:
            break  # found the data on this branch; no need to try the next one
    return sentences, used


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="data/wordlist_lug.txt")
    ap.add_argument("--extra", nargs="*", default=[], help="your own Luganda text files (UTF-8)")
    ap.add_argument("--min-count", type=int, default=1, help="drop words seen fewer times than this")
    a = ap.parse_args()

    counts: Counter = Counter()
    try:
        from huggingface_hub import HfFileSystem
    except ImportError:
        raise SystemExit("Run: pip install huggingface_hub pyarrow")
    print("Reading SALT Luganda text (text column only)...")
    sentences, used = salt_text(HfFileSystem(), [REPO, f"{REPO}@refs/convert/parquet"])
    for s in sentences:
        counts.update(words_of(s))
    if used:
        print(f"  {len(sentences):,} sentences from {len(used)} file(s), e.g. {used[0]}")
    else:
        print("  No SALT text found. Check that you are logged in (hf auth login) and that your\n"
              "  account has access to Sunbird/salt on huggingface.co.")

    for extra in a.extra:
        text = Path(extra).read_text(encoding="utf-8-sig")
        n = len(words_of(text))
        counts.update(words_of(text))
        print(f"  {n:,} words from {extra}")

    words = [(w, c) for w, c in counts.most_common() if c >= a.min_count]
    if not words:
        raise SystemExit("No words collected, so nothing was written.")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(f"{w}\t{c}\n" for w, c in words), encoding="utf-8")
    print(f"Wrote {len(words):,} words to {out}")
    print("Most common: " + ", ".join(w for w, _ in words[:15]))


if __name__ == "__main__":
    main()
