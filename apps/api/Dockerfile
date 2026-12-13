# Ọjà API + timer worker (spec §19): one image, two process types.
#   web:    alembic upgrade head && uvicorn
#   worker: arq oja.worker.WorkerSettings
FROM python:3.12-slim

# ffmpeg: voice notes (OGG/Opus <-> WAV); libraqm0: complex text shaping on Deal Sheets
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg libraqm0 \
 && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1 OJA_ROOT=/app

COPY pyproject.toml uv.lock README.md* ./
RUN uv sync --frozen --no-dev --no-install-project
COPY alembic.ini ./
COPY oja ./oja
RUN uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH"
RUN useradd --system --uid 10001 oja && mkdir -p /app/data && chown oja /app/data
USER oja
EXPOSE 8080
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn oja.main:app --host 0.0.0.0 --port 8080 --proxy-headers --forwarded-allow-ips='*'"]
