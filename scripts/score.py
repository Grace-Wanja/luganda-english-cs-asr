"""Print stratified WER for a hypotheses CSV (output of transcribe.py).

Kept so the old command still works; the same thing is `csasr score FILE`.
"""
import sys

from cs_asr.cli import main

sys.exit(main(["score", *sys.argv[1:]]))
