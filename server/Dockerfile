# DMW server image: slim, non-root, dependencies from the committed lock file only.
# Build context: this directory (server/).

# pinned in versions.toml: image "server"
FROM python@sha256:d98cc29d3266e535dd9da1099688d9cb3ca4753813571e071763d17725460962 AS build
# pinned in versions.toml: image "uv"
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
# The pinned GTA server keys run (`gta serve --stdio`, ADR-0020), installed here so the server
# fetches nothing at run time: from gta/, the pin's tree `just deploy-archive` adds (not in git),
# and only if it is the server's pin (dmw.threads.server_keys.installed_gta). Without gta/ the
# image has none, and the deploy's check says so (scripts/deploy_setup.py).
RUN --mount=type=bind,target=/context,rw \
    if [ -d /context/gta ]; then \
        /app/.venv/bin/python -m dmw.threads.server_keys.installed_gta /context/gta; \
    else mkdir /opt/gta; fi
# NRESE's build of the pin (ADR-0049 decision 4), from nrese/, which `just deploy-archive` adds
# (not in git) once it is the pin's: the binary must match the SHA-256 it came with, or the build
# fails. Without nrese/ the image has none, and the deploy's check says so (dmw.data.nrese.installed).
RUN --mount=type=bind,target=/context \
    mkdir /opt/nrese && if [ -d /context/nrese ]; then \
        cd /context/nrese && sha256sum --check --quiet nrese-server.sha256 \
        && install -m 0755 nrese-server /opt/nrese/ \
        && install -m 0644 nrese-server.sha256 build.json LICENSE-MIT LICENSE-APACHE /opt/nrese/; \
    fi
# The commit `just deploy-archive` names in build.json (F160), as it is, for the help menu
# (dmw.api.server_build); an image built from a checkout has none and names no deploy.
RUN --mount=type=bind,target=/context \
    mkdir /opt/dmw-build && if [ -f /context/build.json ]; then cp /context/build.json /opt/dmw-build/; fi

# pinned in versions.toml: image "server"
FROM python@sha256:d98cc29d3266e535dd9da1099688d9cb3ca4753813571e071763d17725460962 AS runtime
# Git: DMW's Git host serves content repositories over smart HTTP by running it
# (content.hosting.git_executable).
RUN apt-get update \
    && apt-get install --yes --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*
RUN groupadd --system --gid 10001 dmw \
    && useradd --system --uid 10001 --gid dmw --no-create-home --shell /usr/sbin/nologin dmw \
    && mkdir -p /app/data && chown dmw:dmw /app/data
COPY --from=build /app/.venv /app/.venv
COPY --from=build /opt/gta /opt/gta
COPY --from=build /opt/nrese /opt/nrese
COPY --from=build /opt/dmw-build /opt/dmw-build
# The DMW library every start installs (ADR-0037 D1), at server.dmw_library_seed_directory.
COPY seed/library /app/seed/library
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
