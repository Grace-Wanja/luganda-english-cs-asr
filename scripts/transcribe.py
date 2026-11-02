"""Run a pretrained model over a manifest and write hypotheses.

Kept so the old command still works. It now calls the same code as `csasr transcribe`:

    python scripts/transcribe.py --manifest data/manifests/test.csv \
        --model facebook/mms-1b-all --lang lug --out results/mms_test.csv

Needs `pip install -e ".[models]"` and a GPU (use Google Colab).
"""
import argparse
import sys

from cs_asr.asr import transcribe_manifest

p = argparse.ArgumentParser()
p.add_argument("--manifest", required=True)
p.add_argument("--model", default="facebook/mms-1b-all")
p.add_argument("--lang", default="lug", help="lug, eng or auto")
p.add_argument("--data-root", default="data")
p.add_argument("--out", required=True)
a = p.parse_args()

try:
    transcribe_manifest(a.manifest, model=a.model, language=a.lang, data_root=a.data_root, out=a.out)
except (ValueError, RuntimeError, FileNotFoundError) as exc:
    sys.exit(f"error: {exc}")
print(f"wrote {a.out}")
