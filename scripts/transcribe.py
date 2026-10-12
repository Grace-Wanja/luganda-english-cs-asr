"""Run a pretrained CTC model over a manifest and write hypotheses.

    python scripts/transcribe.py --manifest data/manifests/test.csv \
        --model facebook/mms-1b-all --lang lug --out results/mms_test.csv

NOT YET RUN against a real model. First run it on ~20 clips in Colab (GPU).
For MMS, the Luganda adapter code is `lug`; if loading the adapter fails,
check the model card for the languages it actually covers.
"""
import argparse
import pandas as pd
import librosa
import torch
from transformers import AutoProcessor, Wav2Vec2ForCTC

p = argparse.ArgumentParser()
p.add_argument("--manifest", required=True)
p.add_argument("--model", default="facebook/mms-1b-all")
p.add_argument("--lang", default=None, help="adapter language code, e.g. lug")
p.add_argument("--data-root", default="data")
p.add_argument("--out", required=True)
a = p.parse_args()

device = "cuda" if torch.cuda.is_available() else "cpu"
processor = AutoProcessor.from_pretrained(a.model)
model = Wav2Vec2ForCTC.from_pretrained(a.model).to(device).eval()
if a.lang:
    processor.tokenizer.set_target_lang(a.lang)
    model.load_adapter(a.lang)

df = pd.read_csv(a.manifest)
hyps = []
for path in df["audio_path"]:
    audio, _ = librosa.load(f"{a.data_root}/{path}", sr=16000, mono=True)
    inputs = processor(audio, sampling_rate=16000, return_tensors="pt").to(device)
    with torch.no_grad():
        logits = model(**inputs).logits
    hyps.append(processor.decode(torch.argmax(logits, dim=-1)[0]))
df["hypothesis"] = hyps
df.to_csv(a.out, index=False)
print(f"wrote {a.out}")
