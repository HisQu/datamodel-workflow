# DMW server

The Python backend of DMW v2: one FastAPI process with four modules (`accounts`,
`content`, `threads`, `data`) on a shared `kernel`. See
[architecture §4](../docs/architecture.md#4-building-blocks).

## Run

With Docker, from the repository root:

```sh
docker compose up --build
```

The server listens on <http://127.0.0.1:8000>, MongoDB on `127.0.0.1:27017`. The API is
documented at <http://127.0.0.1:8000/docs>. `docker compose down` stops everything;
add `-v` to delete the database volume too.

Without Docker, you need [uv](https://docs.astral.sh/uv/) and a MongoDB on
`127.0.0.1:27017` (for example `docker compose up mongo`). From `server/`:

```sh
uv sync
uv run dmw-server
```

Health checks:

- `GET /health/live`: the process is up.
- `GET /health/ready`: MongoDB is reachable. Otherwise 503 problem details.

## Configure

Every setting and its default is in
[`src/dmw/kernel/configuration_defaults.toml`](src/dmw/kernel/configuration_defaults.toml).
Override them, later winning:

1. A local TOML file with the same layout. Name it in `DMW_LOCAL_CONFIGURATION_FILE`, for
   example `DMW_LOCAL_CONFIGURATION_FILE=dmw.local.toml` (`*.local.toml` is git-ignored).
2. Environment variables `DMW_<SECTION>__<SETTING>`, for example `DMW_SERVER__PORT=8100`
   or `DMW_MONGO__CONNECTION_URL=mongodb://db.example:27017`.

An unknown `DMW_*` environment variable stops startup with an error naming it, so a typo
never passes silently.

Unknown or invalid settings stop the server with exit code 2 and a log line naming each
bad setting.

## Local development over plain HTTP

The session cookie is marked `Secure` by default (`accounts.session_cookie.secure = true`),
so browsers send it over HTTPS only. On a plain-HTTP address such as
<http://127.0.0.1:5173> (the web app's dev server, see `frontend/README.md`) the browser
drops the cookie, and signing in seems to work but every next request is signed out.

For local development only, turn it off in your local TOML file:

```toml
[accounts.session_cookie]
secure = false
```

or with `DMW_ACCOUNTS__SESSION_COOKIE__SECURE=false`. The server then logs a warning at
startup. Never turn it off on a server others reach. Where the web app is served outside
local development is open (Q-35 in `docs/open-questions.md`).

## Connectors and Threads locally

A connector pairs with and connects to `threads.connector_hub.public_origin`, which it
also signs, so set it to the address the connector uses, for example
`DMW_THREADS__CONNECTOR_HUB__PUBLIC_ORIGIN=http://127.0.0.1:8000` (plain `http` is
accepted for loopback addresses only). Then `dmw-connector pair http://127.0.0.1:8000`
and `dmw-connector run` (see `connector/README.md`). The server serves two WebSockets:
`/connectors/live` for connectors and `/threads/live` for browsers; the MCP endpoint is
`POST /mcp`.

Which models can run which steps comes from
[`src/dmw/kernel/model-capabilities.toml`](src/dmw/kernel/model-capabilities.toml); name
your own file in `threads.model_capability_manifest_file` to add models (it replaces the
shipped one).

## Test and check

From `server/`:

```sh
uv run ruff check          # lint
uv run ruff format --check # formatting
uv run mypy                # types, strict
uv run lint-imports        # module dependency rules (architecture §4.3)
uv run pytest              # tests
```

Tests marked `mongo_integration` need a real MongoDB and are skipped (and listed as
skipped) unless `DMW_TEST_MONGO_URL` is set:

```sh
docker compose up -d mongo
DMW_TEST_MONGO_URL=mongodb://127.0.0.1:27017 uv run pytest
```

Use a disposable MongoDB with fictional data only, never a real one. CI runs all of the
above against a MongoDB service container (`.github/workflows/server.yml`).

## Layout

```text
src/dmw/
  kernel/       config, errors, ids, refs, state_machine, structured_logging, persistence,
                checks (the check contract)
  accounts/     A: accounts and projects
  content/      B: project content (corpora, ontology modules, shapes, competency questions)
  threads/      C: Threads
  data/         D: knowledge data (the embedded check engine)
  api/          the FastAPI application; imported only by entry_point
  entry_point.py
tests/
typings/        type stubs for libraries that ship none (google-re2, reasonable)
```

## Rules that the code follows

- One error type, `DmwError`, with a stable code from `ErrorCode`. Every API error is
  `application/problem+json` (RFC 9457) with a `request_id` that also appears in the logs.
- Status changes go through `kernel.state_machine.StateMachine`; an unlisted transition
  is an error.
- Links to versioned content are `VersionRef`s: `<item id>@<git object id>`.
- Logs are JSON lines. Never log secrets or prompt bodies.
- Third-party libraries sit behind ports; `lint-imports` enforces who may import what.
