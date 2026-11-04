# luganda-english-cs-asr

Final-year project: how well do pretrained speech models handle code-switched Luganda-English speech, and where do they fail?

Current plan and open items: [decisions.md](decisions.md)

Ordered steps to the working MVP and the final project: [docs/mvp-pipeline.md](docs/mvp-pipeline.md)

## Layout

    src/cs_asr/     the package: scoring (evaluate.py), manifest checks, model loading (asr.py), the csasr command (cli.py)
    scripts/        scripts/transcribe.py and scripts/score.py, thin wrappers kept for the old commands
    tests/          run with `pytest`
    docs/           MVP pipeline, manifest format, annotation rules, progress log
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

## The API

A small web service that takes a short clip (up to 30 seconds) and returns a transcript. The web page talks to this.

    pip install -e ".[api]"
    CS_ASR_BACKEND=fake uvicorn cs_asr.api:app --port 7860     # fake answers, no model needed
    curl -F file=@clip.wav -F model=mms -F language=lug http://localhost:7860/transcribe

- `GET /health` says whether it is running and which models are loaded. `GET /models` lists the models and their language settings.
- `POST /transcribe` takes `file`, `model` (`mms` or `sunbird-whisper`) and `language` (`lug`, `eng`, or `auto` for Whisper only). It returns the text, the audio length and the processing time.
- Audio is processed in memory and not stored or logged.
- Real models need `pip install -e ".[api,models]"`, a Hugging Face token in `HF_TOKEN` for the gated Sunbird model, and a GPU for acceptable speed. Settings are listed at the top of `src/cs_asr/api.py`.
- `Dockerfile` packages the API (written, not built yet).

## Rule

Audio, transcripts, consent forms and model files are never committed.
