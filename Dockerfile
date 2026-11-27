# NOT BUILT on the development machine (no Docker available). Reviewed by reading only.
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1
RUN pip install --no-cache-dir uv==0.5.* && useradd --create-home --uid 10001 app
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
COPY migrations ./migrations
COPY alembic.ini ./
COPY data/fixtures ./data/fixtures
RUN uv sync --frozen --no-dev --extra postgres || uv sync --frozen --no-dev
USER app
ENV PATH="/app/.venv/bin:$PATH" TL_ENV=staging
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz').status==200 else 1)"
CMD ["sh", "-c", "alembic upgrade head && uvicorn tenderlens.app:app --host 0.0.0.0 --port 8000 --proxy-headers"]
