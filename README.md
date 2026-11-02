# luganda-english-cs-asr

Final-year project: how well do pretrained speech models handle code-switched Luganda-English speech, and where do they fail?

Current plan and open items: [decisions.md](decisions.md)

Ordered steps to the working MVP and the final project: [docs/mvp-pipeline.md](docs/mvp-pipeline.md)

## Layout

    src/cs_asr/     evaluation code (stratified WER)
    scripts/        transcribe.py (run a model), score.py (print WER by group)
    tests/          run with `pytest`
    docs/           MVP pipeline, manifest format, annotation rules, progress log
    data/           local only, ignored by Git
    results/        small result tables

## Quick start (Windows, VS Code, Python 3.12)

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    pytest

Model runs (`scripts/transcribe.py`) need a GPU, so use Google Colab for those.

## Rule

Audio, transcripts, consent forms and model files are never committed.
