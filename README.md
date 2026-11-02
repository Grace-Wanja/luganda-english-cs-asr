# luganda-english-cs-asr

Final-year project: how well do pretrained speech models handle code-switched Luganda-English speech, and where do they fail?

Current plan and open items: [decisions.md](decisions.md)

## Layout

    src/cs_asr/     the package: scoring (evaluate.py), manifest checks, model loading (asr.py), the csasr command (cli.py)
    scripts/        scripts/transcribe.py and scripts/score.py, thin wrappers kept for the old commands
    tests/          run with `pytest`
    docs/           manifest format, annotation rules, progress log
    data/           local only, ignored by Git
    results/        small result tables

## Quick start (Windows, VS Code, Python 3.12)

    python -m venv .venv
    .venv\Scripts\activate
    pip install -e ".[dev]"
    pytest

## The csasr command

    csasr check-manifest data/manifests/pilot.csv
    csasr transcribe --manifest data/manifests/pilot.csv --model mms --language lug --out results/mms_pilot.csv
    csasr score results/mms_pilot.csv

- `check-manifest` checks the CSV and the audio files (16 kHz mono WAV) against [docs/manifest_format.md](docs/manifest_format.md).
- `transcribe` runs a model. Models are `mms` and `sunbird-whisper`; languages are `lug`, `eng` and (Whisper only) `auto`. `--model fake` does a dry run with no model. Real models need `pip install -e ".[models]"` and a GPU, so use Google Colab for those.
- `score` prints WER, CER and cer_loose overall and per `utt_type`.

`requirements.txt` is kept for the Colab notebook. `pyproject.toml` is the source for the package.

## Rule

Audio, transcripts, consent forms and model files are never committed.
