# RegIntel API image (Day 10)
# Build:  docker build -t regintel .
# Run:    docker compose up        (mounts ./data and ./models, reads .env)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/opt/hf

WORKDIR /app

# CPU-only PyTorch first: the default wheel bundles CUDA and is several GB larger.
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt pyproject.toml ./
COPY src ./src
RUN pip install -r requirements.txt

# Bake the embedding model into the image so the container starts offline.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-small-en-v1.5')"
ENV HF_HUB_OFFLINE=1

# Data (PDF-derived chunks, vector index, synthetic bank) and the trained model are NOT in the image:
# they are mounted at run time, so the image holds no data and rebuilds stay fast.
RUN useradd --create-home appuser && chown -R appuser /app /opt/hf
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["uvicorn", "regintel.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
