# MVP pipeline

Last updated: 2026-11-03 (status table added)

The ordered path from where the project is now to a working, packaged MVP, and then to the full final-year project. Work top to bottom. Tick a step only when its "Done when" is true.

## The MVP in one sentence

A person opens a link on a phone, records or uploads 10 to 15 seconds of Luganda-English speech, picks a language setting, and sees the transcript from a pretrained model. Behind it, one command reproduces the pilot score table from our consented recordings.

## The picture

    phone / browser page  ->  hosted API  ->  MMS-1B-All, later Sunbird Whisper
    (GitHub Pages)            (FastAPI)       (weights pulled from Hugging Face)

    cs_asr package + CLI  ->  scores by utterance type  ->  results tables and report
    (same code, run from Colab or a laptop)

## Rules for every step

- One step at a time. Finish it before starting the next, unless it is marked parallel.
- Each step ends with a merged pull request and one line in the progress log (`scripts/log_progress.sh "what I did"`).
- Every commit is authored by Grace Wanja.
- Never commit audio, transcripts of recordings, consent forms, speaker details, model weights or tokens.
- Out of scope: logins, user accounts, databases, user history, training or fine-tuning a model, other languages, financial scoring.

Sizes are rough guesses: S is up to 1 hour, M is 2 to 3 hours, L is half a day or more.

## Where each step stands (3 Nov 2026)

| Step | State |
|------|-------|
| 0. Open facts | Consent confirmed for the first 4 speakers (4 Nov). Still open: submission date, Mr. Osolo's answer, whether fine-tuning is a stretch |
| 1. Package the toolkit | Built, PR #25 open. Not done until `requirements.txt` is pinned after a good Colab run |
| 2. Pilot data to a manifest | Yours to do. `csasr check-manifest` is ready to check it (in #25) |
| 3. First pilot score | Waits for step 2. Needs a Colab GPU run |
| 4. Inference API | Built and tested with a fake model, PR #26 open. No real model served yet. Dockerfile not built yet |
| 5. Host the API | Notes only, PR #28. Needs a host chosen and timed |
| 6. Front end | Built and browser-tested, PR #27 open. Not tried on a real phone or published yet |
| 7. Tag the MVP | After 1 to 6 are merged and the demo works end to end with a real model |

Merge order: #25, then #26, then #27 and #28. #26 is built on #25.

---

## Phase 0: Unblock

### Step 0. Fix the open facts (S)
- Do: confirm consent and ethics status for the recordings; write the submission date and weekly hours into `decisions.md`; send Mr. Osolo the one-line scope question (benchmark first, small demo app on top).
- Done when: those three items are in `decisions.md` with dates, and the Osolo reply, or the fact that none has come, is noted.
- In Git: `decisions.md` only.

---

## Phase 1: Walking skeleton (this is the MVP)

### Step 1. Package the toolkit (M)
- Do: add `pyproject.toml` so `pip install -e .` works; add a `csasr` command with `transcribe`, `score` and `check-manifest`; pin `requirements.txt` from a working Colab run; add a GitHub Actions workflow that runs `pytest`.
- Done when: `csasr --help` works on a clean install and the CI check is green on a pull request.
- In Git: `pyproject.toml`, `src/cs_asr/cli.py`, `.github/workflows/tests.yml`, tests.

### Step 2. Pilot data to a manifest (L, parallel with data collection)
- Do: put recordings under `data/raw/spkNN/`; convert to 16 kHz mono WAV (install ffmpeg, then `ffmpeg -i in.m4a -ar 16000 -ac 1 out.wav`); cut into 3 to 15 second utterances; write reference transcripts by listening, following `docs/annotation_rules_v0.md` (do not start from a model draft); build the manifest CSV from `docs/manifest_format.md`.
- Done when: `csasr check-manifest` passes on the pilot manifest and every utterance has a reference and an `utt_type`.
- In Git: nothing from `data/`. Note the counts (utterances, minutes, speakers) in the progress log.

### Step 3. First pilot score (M)
- Do: run MMS-1B-All (`--lang lug`) on the pilot manifest in Colab (remember File > Save a copy in Drive first); score it; write the aggregate numbers into `decisions.md`.
- Done when: WER and CER by utterance type (Luganda, English, mixed) for the pilot are recorded with the date.
- In Git: aggregate numbers only. No row-level CSV of our own recordings, because it contains participants' speech.

### Step 4. Inference API (M)
- Do: add `src/cs_asr/api.py`, a FastAPI app: `POST /transcribe` takes audio, `model` and `language`, and returns JSON with the transcript; `GET /health`; load the model on first request; add a `Dockerfile`.
- Done when: a `curl` call with a short clip returns a transcript on a local machine or in Colab.
- In Git: `src/cs_asr/api.py`, `Dockerfile`, tests using a fake model and a tiny synthetic audio file.

### Step 5. Host the API (L)
- Do: choose a host and deploy. First try a Hugging Face Space using the Docker app type; check its speed and limits before relying on it (not tested yet). Fallback for demo days: run the API in Colab behind a tunnel. Keep a few pre-computed examples ready in case the live service is slow. Load the weights from Hugging Face at start-up using a token stored as a secret.
- Done when: a public URL returns a transcript for a 10 second clip in an acceptable time (agree the limit with Mr. Osolo, for example under a minute) and `/health` answers.
- In Git: deployment notes in `docs/deploy.md`. No tokens, no weights.

### Step 6. Front end (M)
- Do: add `web/` with one static page: record or upload, choose model and language setting, show the transcript, show a line saying audio is processed in memory and not stored. Make it work on a phone and installable to the home screen (PWA). Publish with GitHub Pages.
- Done when: Mr. Osolo can open the link on his phone, speak, and get a transcript.
- In Git: `web/`.

### Step 7. Tag the MVP (S)
- Do: update `README.md` with the picture above, the live link and the one-command reproduction; tag `v0.1`.
- Done when: someone who has never seen the project can follow the README to the demo and to the pilot score table.
- In Git: `README.md`, tag.

---

## Phase 2: Deepen (after the MVP stands)

### Step 8. Second model and the language-setting test (M)
- Do: add Sunbird Whisper to the API and the page; run the Luganda, English and auto-detect settings on the pilot.
- Done when: the page offers both models and the pilot table has one row per model and setting.

### Step 9. Grow the benchmark (L, parallel from the start)
- Do: record toward 1 hour from 8 to 10 speakers (stretch 2 hours); have a native Luganda speaker check about 20% of the transcripts; revise the annotation rules to v1.
- Done when: the target amount is recorded, checked, and the disagreements are listed.

### Step 10. Full evaluation and error analysis (L)
- Do: stratified WER by language, switch point and loanword; `csasr report` produces the tables; write the findings.
- Done when: the results tables regenerate from one command.

### Step 11. Release v1.0 (M)
- Do: dataset card, licence, model notes, final report, demo script; tag `v1.0`.
- Done when: the checklist in "What done looks like" below is all true.

---

## Parallel track: data collection
Keep recording throughout. More speakers matters more than more minutes: 8 to 10 speakers is the target and the first two recordings are not enough on their own.

## What done looks like (v1.0)
- A public link where anyone can record or upload speech and see transcripts from both models.
- `pip install` plus one command reproduces every results table.
- Tests pass in CI.
- A README with the picture, how to run it, and what the data is and is not.
- A benchmark with annotation guide, dataset card and consent records kept off GitHub.
- A written error analysis.
