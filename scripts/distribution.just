# Bare platform source release. See docs/distribution.md for configuration and loading.
set shell := ["sh", "-euc"]
set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]
origin := env("PROJECT_SERVER_ORIGIN", "http://127.0.0.1:5173")
# The installation's own server is the one a loader of this release may write to, also when it isn't on this PC (F144).
export DEPLOY_ORIGIN := origin

install:
    uv sync --directory server --locked --no-dev
    npm --prefix frontend ci --no-audit --no-fund
    npm --prefix connector ci --no-audit --no-fund

build:
    npm --prefix frontend run build
    npm --prefix connector run build

server:
    uv run --no-sync --directory server dmw-server

web:
    npm --prefix frontend run dev

# The folder is relative to where you invoke just; libraries in seed.json load first. The server installs the DMW library itself.
load-project folder email project *flags:
    uv run --no-sync --directory server dmw-seed-processes --project '{{project}}' --email '{{email}}' --server '{{origin}}' --seed-directory '{{join(invocation_directory_native(), folder)}}' {{flags}}
