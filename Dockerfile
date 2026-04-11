# =============================================================================
# Stock Analyst Agent — Dockerfile
# Uses uv for fast, reproducible installs.
# App listens on port 5000 (mapped externally via docker-compose).
# =============================================================================

FROM python:3.12-slim

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

WORKDIR /app

# Copy dependency manifest first (better layer caching)
COPY pyproject.toml ./

# Copy source before uv sync so the editable install can find the package
COPY src/ ./src/
COPY web/ ./web/

# Install production deps only (no dev group)
RUN uv sync --no-dev

# Persistent directories (mounted as volumes in docker-compose for persistence)
RUN mkdir -p reports data/cache

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

EXPOSE 5000

CMD ["uvicorn", "src.server:app", "--host", "0.0.0.0", "--port", "5000"]
