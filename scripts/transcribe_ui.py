"""Transcribe clips in your browser: play a clip, type what was said, pick the type, save.

    python scripts/transcribe_ui.py

Then open http://127.0.0.1:8765 (it opens by itself). Everything stays on your laptop:
no model, no internet. Each save writes the reference, utt_type and notes columns of
data/manifests/pilot.csv. A copy of the manifest as it was is kept as pilot.csv.bak.

Spelling suggestions come from data/wordlist_lug.txt (build it with
scripts/build_wordlist.py) and from words you have already typed, so the same word is
spelled the same way in every clip. The tool works without the word list too.

The box under the clip list looks up a word, a sentence or an English meaning. It shows whether
each word is confirmed, in the word list, or unknown, spellings that look similar (nnyo / nyo,
emere / emmere), and dictionary entries from data/dictionary_lug_eng.tsv. "Confirm" saves a spelling
to data/approved_spellings.tsv. Confirm a word only when a Luganda speaker or a dictionary you trust
agrees with it: the tool cannot decide what is correct, it only remembers what you decided.

The notes column is also filled in for you. When data/wordlist_eng.txt exists as well,
each save writes "check: word word" in notes, listing the words that are in neither the
Luganda nor the English list. Those are the words to ask a Luganda speaker about, so
the review can focus on them. The note is rewritten on every save.
"""
from __future__ import annotations

import argparse
import csv
import difflib
import json
import os
import re
import shutil
import threading
import webbrowser
from collections import Counter
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

UTT_TYPES = ("luganda", "english", "mixed")
FLAGS = ("unsure", "unclear")  # set by this tool; other notes (overlap, long) are kept
CHECK = "check:"  # notes starting with this are written by the tool and replaced on each save
MAX_CHECK = 8
PUNCT = re.compile(r"[.,!?;:\"()\[\]{}…“”«»/\\*_=+<>|~`^]")


def clean_reference(text: str) -> str:
    """Lower case, no punctuation, single spaces. Apostrophes and hyphens are kept."""
    text = text.replace("’", "'").replace("‘", "'").replace("—", " ").replace("–", " ")
    text = PUNCT.sub(" ", text.lower())
    return " ".join(text.split())


def words_of(text: str) -> list[str]:
    return [w.strip("'-") for w in re.findall(r"[^\W\d_]+(?:['-][^\W\d_]+)*", text.lower()) if w.strip("'-")]


def unknown_words(text: str, lug: Counter, eng: Counter) -> list[str]:
    """Words in neither word list, in the order they were said. Empty when a list is missing."""
    if not lug or not eng:
        return []
    out: list[str] = []
    for w in words_of(text):
        parts = [p for p in re.split(r"['-]", w) if len(p) > 1]  # n'abantu: the lone n is a Luganda "and"
        if w in lug or w in eng or all(p in lug or p in eng for p in parts):
            continue
        if w not in out:
            out.append(w)
    return out[:MAX_CHECK]


def set_flags(notes: str, unsure: bool, unclear: bool, unknown: list[str] | None = None) -> str:
    keep = [n.strip() for n in notes.split(";")
            if n.strip() and n.strip() not in FLAGS and not n.strip().startswith(CHECK)]
    extra = [f"{CHECK} {' '.join(unknown)}"] if unknown else []
    return "; ".join(keep + [f for f, on in (("unsure", unsure), ("unclear", unclear)) if on] + extra)


def is_done(row: dict) -> bool:
    if "unclear" in row.get("notes", ""):
        return True
    return bool(row.get("reference", "").strip()) and row.get("utt_type", "") in UTT_TYPES


class Manifest:
    """The manifest in memory. Saves merge with the file on disk, in case it was edited elsewhere."""

    def __init__(self, path: Path, data_root: Path):
        self.path, self.data_root = path, data_root.resolve()
        self.lock = threading.Lock()
        self.backed_up = False
        self._load()

    def _load(self) -> None:
        with open(self.path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            self.fields = list(reader.fieldnames or [])
            self.rows = [dict(r) for r in reader]
        for col in ("reference", "utt_type", "notes"):
            if col not in self.fields:
                self.fields.append(col)
        for r in self.rows:
            for col in self.fields:
                r[col] = r.get(col) or ""
        self.mtime = self.path.stat().st_mtime

    def find(self, utt_id: str) -> dict | None:
        return next((r for r in self.rows if r["utt_id"] == utt_id), None)

    def audio_file(self, utt_id: str) -> Path | None:
        row = self.find(utt_id)
        if not row:
            return None
        file = (self.data_root / row["audio_path"]).resolve()
        return file if self.data_root in file.parents and file.is_file() else None

    def save(self, utt_id: str, reference: str, utt_type: str, unsure: bool, unclear: bool,
             unknown: list[str] | None = None) -> dict:
        with self.lock:
            if self.path.stat().st_mtime != self.mtime:
                self._load()  # changed on disk (e.g. Excel): start from that version
            row = self.find(utt_id)
            if row is None:
                raise KeyError(f"{utt_id} is not in the manifest")
            if utt_type not in UTT_TYPES + ("",):
                raise ValueError(f"utt_type must be one of {', '.join(UTT_TYPES)}")
            row["reference"] = "" if unclear else clean_reference(reference)
            row["utt_type"] = "" if unclear else utt_type
            row["notes"] = set_flags(row["notes"], unsure and not unclear, unclear, None if unclear else unknown)
            if not self.backed_up:
                shutil.copyfile(self.path, self.path.with_name(self.path.name + ".bak"))
                self.backed_up = True
            tmp = self.path.with_name(self.path.name + ".tmp")
            with open(tmp, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=self.fields)
                w.writeheader()
                w.writerows(self.rows)
            try:
                os.replace(tmp, self.path)
            except PermissionError:
                tmp.unlink(missing_ok=True)
                raise PermissionError("pilot.csv is open in another program (Excel?). Close it, then save again.")
            self.mtime = self.path.stat().st_mtime
            return row


def squash(w: str) -> str:
    """Spelling with doubled letters collapsed, so emere and emmere match."""
    return re.sub(r"(.)\1+", r"\1", w)


class Dictionary:
    """Luganda-English entries, searchable by a Luganda word or an English word."""

    def __init__(self, path: Path | None = None):
        self.rows: list[tuple[str, str]] = []
        self.by_lug: dict[str, list[int]] = {}
        self.by_eng: dict[str, list[int]] = {}
        if path and path.is_file():
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                lug, _, eng = line.partition("\t")
                if lug and eng:
                    self.add(lug, eng)

    def add(self, lug: str, eng: str) -> None:
        i = len(self.rows)
        self.rows.append((lug, eng))
        for w in set(words_of(lug)):
            self.by_lug.setdefault(w, []).append(i)
        for w in set(words_of(eng)):
            self.by_eng.setdefault(w, []).append(i)

    def __len__(self) -> int:
        return len(self.rows)


def load_approved(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            w, _, when = line.partition("\t")
            if w.strip():
                out[w.strip().lower()] = when.strip()
    return out


def lookup(query: str, lug: Counter, eng: Counter, dic: Dictionary, approved: dict[str, str],
           per_word: int = 5) -> list[dict]:
    """For each word in the query: how sure we can be of its spelling, look-alikes and dictionary entries."""
    by_first: dict[str, list[str]] = {}
    for w in lug:
        by_first.setdefault(w[:1], []).append(w)
    out = []
    for w in dict.fromkeys(words_of(query)):
        if w in approved:
            status = "confirmed"
        elif w in lug:
            status = "in word list"
        elif w in eng:
            status = "english word"
        else:
            status = "not found"
        key = squash(w)
        near = {x for x in by_first.get(w[:1], []) if x != w and squash(x) == key}
        pool = [x for x in by_first.get(w[:1], []) if abs(len(x) - len(w)) <= 2 and x != w]
        near.update(difflib.get_close_matches(w, pool, n=per_word, cutoff=0.8))
        if w in approved:
            near = set()  # a confirmed word needs no look-alikes
        similar = sorted(near, key=lambda x: (-lug[x], x))[:per_word]
        hits = dic.by_lug.get(w, [])[:per_word]
        meaning_of = [list(dic.rows[i]) for i in hits]
        from_english = [] if hits else [list(dic.rows[i]) for i in dic.by_eng.get(w, [])[:per_word]]
        out.append({"word": w, "status": status, "count": lug.get(w, 0),
                    "similar": [[x, lug[x], x in approved] for x in similar],
                    "entries": meaning_of, "from_english": from_english})
    return out


def load_wordlist(path: Path) -> Counter:
    counts: Counter = Counter()
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            parts = line.strip().split("\t")
            if parts and parts[0]:
                counts[parts[0].lower()] += int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 1
    return counts


def clip_seconds(file: Path) -> float:
    try:
        import wave
        with wave.open(str(file), "rb") as w:
            return round(w.getnframes() / w.getframerate(), 1)
    except Exception:
        return 0.0


def make_handler(m: Manifest, wordlist: Counter, page: bytes, eng_words: Counter | None = None,
                 dictionary: Dictionary | None = None, approved_path: Path | None = None):
    dictionary = dictionary or Dictionary()
    eng_words = eng_words if eng_words is not None else Counter()
    approved = load_approved(approved_path) if approved_path else {}
    for w in approved:
        wordlist[w] += 50  # confirmed spellings rank first and are never listed as unknown

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep the terminal quiet
            pass

        def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code: int = 200):
            self._send(code, json.dumps(obj).encode("utf-8"), "application/json; charset=utf-8")

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/":
                return self._send(200, page, "text/html; charset=utf-8")
            if path == "/favicon.ico":
                return self._send(204, b"", "image/x-icon")
            if path == "/api/state":
                clips = []
                for r in m.rows:
                    f = m.audio_file(r["utt_id"])
                    clips.append({k: r.get(k, "") for k in ("utt_id", "speaker_id", "reference", "utt_type",
                                                              "notes", "source_file", "start_s", "end_s")}
                                 | {"seconds": clip_seconds(f) if f else 0.0, "missing": f is None,
                                    "done": is_done(r)})
                return self._json({"manifest": str(m.path), "clips": clips})
            if path == "/api/words":
                mine: Counter = Counter()
                for r in m.rows:
                    mine.update(words_of(r["reference"]))
                return self._json({"list": len(wordlist), "mine": len(mine),
                                   "words": [[w, c, 1 if w in mine else 0]
                                             for w, c in (wordlist + Counter({w: c * 5 for w, c in mine.items()})).most_common()]})
            if path == "/api/lookup":
                q = parse_qs(urlparse(self.path).query).get("q", [""])[0][:300]
                return self._json({"results": lookup(q, wordlist, eng_words, dictionary, approved),
                                   "dictionary": len(dictionary)})
            if path.startswith("/audio/"):
                file = m.audio_file(unquote(path[len("/audio/"):]))
                if not file:
                    return self._send(404, b"clip not found", "text/plain")
                data = file.read_bytes()
                rng = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
                if rng and (rng.group(1) or rng.group(2)):
                    start = int(rng.group(1)) if rng.group(1) else max(0, len(data) - int(rng.group(2)))
                    end = int(rng.group(2)) if rng.group(1) and rng.group(2) else len(data) - 1
                    end = min(end, len(data) - 1)
                    return self._send(206, data[start:end + 1], "audio/wav",
                                      {"Accept-Ranges": "bytes", "Content-Range": f"bytes {start}-{end}/{len(data)}"})
                return self._send(200, data, "audio/wav", {"Accept-Ranges": "bytes"})
            self._send(404, b"not found", "text/plain")

        def do_POST(self):
            if urlparse(self.path).path == "/api/approve":
                try:
                    body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                    ws = words_of(str(body.get("word", "")))
                    if len(ws) != 1 or approved_path is None:
                        raise ValueError("Confirm one word at a time.")
                    w = ws[0]
                    if w not in approved:
                        approved[w] = date.today().isoformat()
                        wordlist[w] += 50
                        with open(approved_path, "a", encoding="utf-8", newline="") as f:
                            f.write(f"{w}\t{approved[w]}\n")
                    return self._json({"ok": True, "word": w})
                except (ValueError, OSError) as e:
                    return self._json({"ok": False, "error": str(e)}, 400)
            if urlparse(self.path).path != "/api/save":
                return self._send(404, b"not found", "text/plain")
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                row = m.save(str(body.get("utt_id", "")), str(body.get("reference", "")),
                             str(body.get("utt_type", "")), bool(body.get("unsure")), bool(body.get("unclear")),
                             unknown_words(clean_reference(str(body.get("reference", ""))), wordlist, eng_words or Counter()))
                self._json({"ok": True, "reference": row["reference"], "utt_type": row["utt_type"],
                            "notes": row["notes"], "done": is_done(row)})
            except (KeyError, ValueError, PermissionError) as e:
                self._json({"ok": False, "error": str(e).strip("'\"")}, 400)

    return Handler


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--manifest", default="data/manifests/pilot.csv")
    ap.add_argument("--data-root", default="data")
    ap.add_argument("--wordlist", default="data/wordlist_lug.txt")
    ap.add_argument("--eng-wordlist", default="data/wordlist_eng.txt")
    ap.add_argument("--dictionary", default="data/dictionary_lug_eng.tsv")
    ap.add_argument("--approved", default="data/approved_spellings.tsv")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()

    man = Path(a.manifest)
    if not man.is_file():
        raise SystemExit(f"{man} not found. Cut the clips first: python scripts/split_clips.py ...")
    m = Manifest(man, Path(a.data_root))
    words = load_wordlist(Path(a.wordlist))
    eng_words = load_wordlist(Path(a.eng_wordlist))
    page = (Path(__file__).with_name("transcribe_ui.html")).read_bytes()
    server = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(m, words, page, eng_words, Dictionary(Path(a.dictionary)), Path(a.approved)))
    url = f"http://127.0.0.1:{a.port}"
    done = sum(is_done(r) for r in m.rows)
    print(f"{len(m.rows)} clips in {man}, {done} done.")
    print(f"Word list: {len(words)} words" if words else
          f"No word list at {a.wordlist}: suggestions will come from what you type (see scripts/build_wordlist.py).")
    print("Notes: will list unknown words as 'check: ...'" if words and eng_words else
          "Notes: only unsure and unclear for now. Run scripts/build_wordlist.py to get 'check:' notes.")
    print(f"Open {url}   (press Ctrl+C here to stop)")
    if not a.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped. Your work is saved in", man)


if __name__ == "__main__":
    main()
