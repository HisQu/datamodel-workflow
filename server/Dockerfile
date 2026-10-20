# DMW server image: slim, non-root, dependencies from the committed lock file only.
# Build context: this directory (server/).

# tag: python:3.13-slim
FROM python@sha256:70729b46c69b4f1e97c4822c1af3df53a1476cf5ddc6c087c0c10bc3a5678c2f AS build
# tag: ghcr.io/astral-sh/uv:0.9.17
COPY --from=ghcr.io/astral-sh/uv@sha256:5cb6b54d2bc3fe2eb9a8483db958a0b9eebf9edff68adedb369df8e7b98711a2 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON=/usr/local/bin/python3.13
WORKDIR /app
# Dependencies first, so source changes do not invalidate this layer.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

# tag: python:3.13-slim
FROM python@sha256:70729b46c69b4f1e97c4822c1af3df53a1476cf5ddc6c087c0c10bc3a5678c2f AS runtime
RUN groupadd --system --gid 10001 dmw \
    && useradd --system --uid 10001 --gid dmw --no-create-home --shell /usr/sbin/nologin dmw \
    && mkdir -p /app/data && chown dmw:dmw /app/data
COPY --from=build /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DMW_SERVER__HOST=0.0.0.0
USER dmw
# The relative data paths of the defaults (data/content-repositories, data/search-indexes,
# data/knowledge-store) land in /app/data; mount a volume there to keep them.
WORKDIR /app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health/live', timeout=2)"]
CMD ["dmw-server"]
