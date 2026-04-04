# =============================================================================
# AINativeBench - Unified Docker Image
# =============================================================================
# Single image containing all 21 benchmark sub-projects.
# Usage:
#   docker build -t ainativebench .
#   docker run --env-file .env ainativebench SQLAssistant-MCP
#   docker run --env-file .env -v $(pwd)/results:/app/test_results ainativebench SQLAssistant-A2A
# =============================================================================

# ---------------------------------------------------------------------------
# Stage 1: Base system + uv
# ---------------------------------------------------------------------------
FROM python:3.11-slim AS base

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

# System dependencies:
#   - build-essential, gcc: native extension compilation
#   - libpq-dev: psycopg2 (some projects may need it)
#   - xvfb, libsdl2-dev: headless pygame for GameBuilder
#   - git: some pip deps pull from git
#   - curl: health checks / debugging
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    git \
    curl \
    libpq-dev \
    xvfb \
    libsdl2-dev \
    libsdl2-image-dev \
    libsdl2-mixer-dev \
    libsdl2-ttf-dev \
    libfreetype6-dev \
    libportmidi-dev \
    && rm -rf /var/lib/apt/lists/*

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

WORKDIR /app

# ---------------------------------------------------------------------------
# Stage 2: Copy source and install all project dependencies
# ---------------------------------------------------------------------------
FROM base AS deps

# Copy entire repo (respects .dockerignore)
COPY . /app/

# Install dependencies for every sub-project.
# Using uv sync with --no-dev to skip dev dependencies.
# Each project is independent, so we iterate over all directories that have
# a pyproject.toml.
RUN set -ex; \
    for proj_dir in /app/*/; do \
    if [ -f "${proj_dir}pyproject.toml" ]; then \
    echo "========== Installing: $(basename ${proj_dir}) =========="; \
    cd "${proj_dir}"; \
    uv sync --no-dev --frozen 2>&1 || \
    uv sync --no-dev 2>&1 || \
    echo "WARN: uv sync failed for $(basename ${proj_dir}), continuing..."; \
    cd /app; \
    fi; \
    done

# ---------------------------------------------------------------------------
# Stage 3: Final image
# ---------------------------------------------------------------------------
FROM deps AS final

# Create directories for output artifacts
RUN mkdir -p /app/test_results /app/logs

# entrypoint.sh already copied via COPY . /app/ in deps stage
RUN chmod +x /app/entrypoint.sh

# Default environment variables (override at runtime via --env-file or -e)
ENV OPENAI_API_KEY="" \
    OPENAI_API_BASE="" \
    MODEL_NAME="" \
    BOCHA_API_KEY="" \
    LANGFUSE_SECRET_KEY="" \
    LANGFUSE_PUBLIC_KEY="" \
    LANGFUSE_HOST="" \
    DISPLAY=:99

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["--help"]
