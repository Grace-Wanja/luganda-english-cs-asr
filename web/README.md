# web/

A static page, no build step: record or upload a clip, pick the language setting and model, and see the transcript. It talks to the transcription API (`src/cs_asr/api.py`).

## Run it on your computer

    python -m http.server 8000 --directory web

Open `http://localhost:8000/?api=http://localhost:7860` with the API running (for example `CS_ASR_BACKEND=fake uvicorn cs_asr.api:app --port 7860` for fake answers). The microphone works on `localhost` and on https pages only.

## Where the page finds the service

In this order: the `?api=` address in the link (it is remembered in the browser), the address saved under **Connection** on the page, then `config.js`. Once the service is hosted, put its address in `config.js`. On a demo day, if the host is slow or down, paste a different address under **Connection** (for example a Colab tunnel) without changing any code.

## What it does

- Records up to 30 seconds with the microphone, or takes an uploaded audio file.
- Converts the audio to 16 kHz mono WAV inside the browser before sending it, so phone recordings in any format work.
- Disables Auto-detect when only MMS is chosen, because MMS has no such setting.
- "Compare both" sends the same clip to both models and shows the transcripts one under the other.
- Shows a yellow notice when the service is in test mode (placeholder answers).
- Can be installed to the home screen (web manifest and a service worker that keeps the page, never the audio or transcripts).

## Publish it

One time: repository Settings > Pages > Source: GitHub Actions. Then Actions > pages > Run workflow. The workflow publishes this folder.

## Tests

`tests/test_web_page.py` drives the page in a real browser with a fake microphone. It is skipped unless Playwright is installed (`pip install playwright`, then `playwright install chromium`). To use a Chromium you already have, set `CHROMIUM_PATH` to its executable.

## Pages

The page has five views, switched by the address after `#`: Overview, Try it (`#/try`), Errors, Results and About. Overview, Errors and Results need no service. They read `data/showcase.json`, so a hosted copy always has something to show.

On Try it, after a transcript appears, a box asks what the person actually said and marks each model's mistakes with the same marks as the Errors page. The comparison runs in the browser (`align()` in `showcase.js`, same normalising rules as `cs_asr.evaluate.normalize`) and the typed sentence is not sent anywhere.

The order follows the story: Overview (a four-chapter tour), Results, Errors, Try it, About. Each page ends with a link to the next one. The colours are defined once at the top of `style.css` (warm palette: deep brown, amber, wheat, dusty sky blue) with a dark version below it. If you change the accent colour, regenerate the PNG icons in `icons/` and the colours in `manifest.webmanifest`. After changing any file in this folder, bump the cache name in `sw.js` so phones fetch the new version.

To refresh that file after new results land in `results/`:

    python scripts/build_showcase.py

Words on the Errors page are shown the way they are scored (lower case, no punctuation), and the marks come from the same word alignment that WER counts.
