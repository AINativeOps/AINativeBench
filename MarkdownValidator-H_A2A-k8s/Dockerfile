FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
RUN uv export --frozen --no-dev --no-emit-project --format requirements-txt | uv pip install --system -r /dev/stdin
COPY src/ ./src/
COPY scripts/ ./scripts/
COPY test_cases/ ./test_cases/
COPY scoring.py ./
COPY ground_truth/ ./ground_truth/
RUN uv pip install --system --no-cache --no-deps -e .

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 XDG_DATA_HOME=/tmp/xdg-data
ENV PYTHONPATH=/app/src
EXPOSE 5000
CMD ["python", "-m", "markdown_validator.api_server"]
