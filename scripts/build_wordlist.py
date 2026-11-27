"""Build a Luganda spelling list for the transcription tool from SALT's Luganda text.

    pip install huggingface_hub pyarrow
    hf auth login                 # once, with your Hugging Face token (SALT is gated)
    python scripts/build_wordlist.py

Writes data/wordlist_lug.txt: one word and how often it appears, most common first.
It reads only the text column of SALT's Parquet files, so no audio is downloaded.
The test split is never used. Add your own Luganda text files with --extra a.txt b.txt.

A second source, the open English-Luganda dictionary pkyoyetera/luganda_english_dataset
(Apache-2.0, about 78,000 pairs), adds Luganda words SALT does not have, so the list does
not depend on SALT alone. Its English side is saved as data/wordlist_eng.txt, which lets
the transcription tool tell an English word from an unknown word. Skip it with --no-dictionary.
The dictionary is community made and has some mistakes, so a word being in the list does not
prove it is correct Luganda. Ask a Luganda speaker about the words you are unsure of.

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
DICT_REPO = "datasets/pkyoyetera/luganda_english_dataset"
DICT_LUG, DICT_ENG = "Luganda", "English"  # column names of that dataset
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


def dictionary_pairs(fs, root: str) -> tuple[list[str], list[str], list[str]]:
    """Luganda and English text from a dictionary dataset with Luganda and English columns."""
    import pyarrow.parquet as pq

    lug, eng, used = [], [], []
    for f in sorted(fs.glob(f"{root}/**/*.parquet")):
        try:
            with fs.open(f, "rb") as fh:
                pf = pq.ParquetFile(fh)
                names = pf.schema_arrow.names
                if DICT_LUG not in names or DICT_ENG not in names:
                    continue
                t = pf.read(columns=[DICT_LUG, DICT_ENG])
                for l, e in zip(t.column(DICT_LUG).to_pylist(), t.column(DICT_ENG).to_pylist()):
                    if isinstance(l, str) and isinstance(e, str):  # keep the two sides in step
                        lug.append(l)
                        eng.append(e)
                used.append(f)
        except Exception as exc:
            print(f"  skipped {f}: {str(exc)[:120]}")
    return lug, eng, used


def dictionary_words(lug_entries: list[str], eng_vocab: set[str], known: set[str]) -> tuple[Counter, int]:
    """Luganda words from dictionary entries, each counted once per entry.

    Entries sometimes hold English glosses or markers (v.i, n.i). One-letter words are dropped, and
    a word that is also an English word is kept only if SALT already has it.
    """
    out: Counter = Counter()
    dropped = 0
    for entry in lug_entries:
        for w in set(words_of(entry)):
            if len(w) < 2:
                continue
            if w in eng_vocab and w not in known:
                dropped += 1
                continue
            out[w] += 1
    return out, dropped


def write_list(path: Path, counts: Counter) -> int:
    words = counts.most_common()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{w}\t{c}\n" for w, c in words), encoding="utf-8")
    return len(words)


def write_pairs(path: Path, lug_entries: list[str], eng_entries: list[str]) -> int:
    """One dictionary entry per line: Luganda, a tab, English. Lets the tool search by word or meaning."""
    def one_line(x: str) -> str:
        return " ".join(x.split())
    rows = [(one_line(l), one_line(e)) for l, e in zip(lug_entries, eng_entries)]
    rows = [(l, e) for l, e in rows if l and e]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{l}\t{e}\n" for l, e in rows), encoding="utf-8")
    return len(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="data/wordlist_lug.txt")
    ap.add_argument("--extra", nargs="*", default=[], help="your own Luganda text files (UTF-8)")
    ap.add_argument("--eng-out", default="data/wordlist_eng.txt", help="English words from the dictionary")
    ap.add_argument("--dict-out", default="data/dictionary_lug_eng.tsv", help="dictionary pairs for the tool's look-up box")
    ap.add_argument("--no-dictionary", action="store_true", help="use SALT only")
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

    if not a.no_dictionary:
        print("Reading the English-Luganda dictionary (pkyoyetera/luganda_english_dataset)...")
        try:
            lug_entries, eng_entries, d_used = dictionary_pairs(HfFileSystem(), DICT_REPO)
        except Exception as exc:
            lug_entries, eng_entries, d_used = [], [], []
            print(f"  could not read it: {str(exc)[:150]}")
        if d_used:
            eng_counts: Counter = Counter()
            for e in eng_entries:
                eng_counts.update(words_of(e))
            added, dropped = dictionary_words(lug_entries, set(eng_counts), set(counts))
            new = [w for w in added if w not in counts]
            counts.update(added)
            n_eng = write_list(Path(a.eng_out), eng_counts)
            print(f"  {len(lug_entries):,} entries from {len(d_used)} file(s): {len(new):,} new Luganda words, "
                  f"{dropped:,} English-looking words left out")
            print(f"  Wrote {n_eng:,} English words to {a.eng_out}")
            n_pairs = write_pairs(Path(a.dict_out), lug_entries, eng_entries)
            print(f"  Wrote {n_pairs:,} dictionary entries to {a.dict_out}")
        else:
            print("  No dictionary data read. The list is SALT only.")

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
