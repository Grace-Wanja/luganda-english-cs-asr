# Hosting the API (Step 5)

Status: notes only. Nothing here has been deployed or timed yet. The facts about each host (free limits, sleep rules, GPU access) were not checked, so verify them on the host's own documentation before choosing.

## What has to be hosted

The web page is a static folder (`web/`) and costs nothing on GitHub Pages. The part that needs a real machine is the API (`src/cs_asr/api.py`), because MMS-1B-All and Sunbird Whisper large-v3 are several GB each and slow on a plain CPU.

## Decide with a measurement, not a guess

Pick the host by timing it. On each candidate:

1. Start the API with `CS_ASR_PRELOAD=mms` and note the start-up time.
2. Send the same 10 second clip to `/transcribe` three times for each model and note the seconds taken (the response has `processing_seconds`).
3. Note whether the host sleeps when idle and how long it takes to wake.
4. Agree the acceptable time with Mr. Osolo first, for example under one minute for a 10 second clip, and write it in `decisions.md`.

Choose the cheapest host that meets that time on the models you plan to show.

## Plan A: a Hugging Face Space (Docker)

Why first: the models already live on Hugging Face, so weights download fast, and the Space can keep the gated Sunbird token as a secret.

Check in the Spaces documentation before relying on it:
- The free CPU limits (memory, disk, idle sleep). Large models may not fit or may be too slow.
- Whether GPU hardware is free, paid, or limited, and whether it works with a Docker Space.
- Whether the Space can be private while you test.

Setup outline (confirm the exact steps in the Spaces docs):
1. Create a new Space, choose the Docker SDK.
2. Put these lines at the top of the Space's `README.md`: `sdk: docker` and `app_port: 7860`, between `---` lines.
3. Push this repository's `Dockerfile`, `pyproject.toml`, `README.md` and `src/` to the Space.
4. In the Space settings add the secret `HF_TOKEN` (a read token from an account that has access to the Sunbird model) and the variable `CS_ASR_ALLOWED_ORIGINS` set to your page address, for example `https://grace-wanja.github.io`.
5. Optionally set `CS_ASR_PRELOAD=mms` so the model loads when the container starts, not on the first request.
6. Put the Space's address in `web/config.js`.

The `Dockerfile` has not been built yet. Build and run it once locally (`docker build -t cs-asr .`) before pushing it.

## Plan B: Colab behind a tunnel (for a demo day)

Use this if Plan A is too slow or down. The GPU is free but the address changes every time and the session ends when Colab disconnects.

**Ready-made:** open `notebooks/02_serve_api.ipynb` in Colab and run its cells in order. It does steps 1 to 5 below and prints the address. The manual steps are kept for reference.

1. Open a Colab notebook with a GPU, then File > Save a copy in Drive.
2. `pip install "cs-asr[api,models] @ git+https://github.com/Grace-Wanja/luganda-english-cs-asr"` (the repository is private, so use a token or clone it first and install with `pip install ".[api,models]"`).
3. Set `HF_TOKEN` and `CS_ASR_PRELOAD=mms`, then start `uvicorn cs_asr.api:app --port 7860` in the background.
4. Expose port 7860 with a tunnel tool (for example a Cloudflare quick tunnel) and copy the public address it prints.
5. Open the web page with `?api=<that address>`, or paste it under Connection.

The notebook has not been run on Colab yet. Cloudflare quick tunnels give up on a single request after about 100 seconds, so the notebook loads the models before opening the tunnel.

## Plan C: no live service

Not built. A fallback is a few pre-computed examples shown on the page. It needs example audio that is safe to publish (for example clips recorded by you, with your consent), so it waits for the data work.

## Before the URL goes public

- The API has no login and no rate limit. Anyone with the URL can use your compute. Keep the address private until the demo, or add a limit.
- Audio is processed in memory and not stored. Say the same on the page (it does). Check the host's own request logs and say so if they keep any.
- Never put `HF_TOKEN` or model weights in Git.
- Set `CS_ASR_ALLOWED_ORIGINS` to your page address, not `*`.
