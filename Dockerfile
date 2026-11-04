# Hosted transcription API. Build:  docker build -t cs-asr .
# Run:    docker run -p 7860:7860 -e HF_TOKEN=... cs-asr
# NOT BUILT YET: written on a machine without Docker, so test the build before relying on it.
FROM python:3.12-slim

# ffmpeg lets the API read phone recordings that are not plain WAV files.
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg \
 && rm -rf /var/lib/apt/lists/*

# Hugging Face Spaces runs containers as user 1000.
RUN useradd -m -u 1000 user
USER user
ENV PATH="/home/user/.local/bin:$PATH" \
    HF_HOME="/home/user/.cache/huggingface" \
    PORT=7860
WORKDIR /home/user/app

# CPU-only PyTorch keeps the image small. For a GPU host, drop the first line.
COPY --chown=user pyproject.toml README.md ./
COPY --chown=user src ./src
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir ".[api,models]"

# The model weights are downloaded from Hugging Face on first use, never stored in Git.
# Set CS_ASR_PRELOAD=mms to download and load a model when the container starts.
EXPOSE 7860
CMD ["sh", "-c", "uvicorn cs_asr.api:app --host 0.0.0.0 --port ${PORT}"]
