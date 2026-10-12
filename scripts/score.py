"""Print stratified WER for a hypotheses CSV (output of transcribe.py)."""
import sys
import pandas as pd
from cs_asr.evaluate import stratified_wer

df = pd.read_csv(sys.argv[1])
print(stratified_wer(df).to_string(index=False, float_format=lambda x: f"{x:.3f}"))
