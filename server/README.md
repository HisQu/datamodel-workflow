# DMW server

The Python backend of DMW v2: one FastAPI process with four modules (`accounts`,
`content`, `threads`, `data`) on a shared `kernel`. See
[architecture §4](../docs/architecture.md#4-building-blocks).

## Run

With Docker, from the repository root:

```sh
just configure-local docker   # writes the secrets compose.yaml reads
docker compose up --build
```

This starts `web` (the built web app on a small nginx, published on
<http://127.0.0.1:8080>), `server` (this server, reachable only inside the compose
network), `mongo` (a single-node replica set, no host port, authentication on) and
`mongot` (MongoDB Search, no host port; `just up --light` leaves it out). The one-shot
`mongo-setup` initiates the replica set and brings DMW's and mongot's users up to date at
every start, on a new volume and an existing one (`scripts/mongo/replica-set.js`). The
server connects as DMW's own MongoDB user, with `readWrite` on the DMW database only; `just
configure-local docker` generates the passwords and the replica set's key into
`.local/dmw/mongo.env`, `mongot.env` and `compose.env`, and never prints them. The root
user is created when the volume is first made. The app and the API share that one origin
(Q-35): `web` serves the app and forwards `/api/...` (WebSockets too) and the public IRIs
`/id/...` to the server, without stripping anything. The API is documented at
<http://127.0.0.1:8080/api/docs>. `docker compose down` stops everything; add `-v` to
delete the database and data volumes too.

On a server, put a TLS proxy (Caddy, nginx, a load balancer) in front of `web` that
publishes `https://` and forwards everything, WebSocket upgrades included, to
`127.0.0.1:8080`. Certificates belong to that proxy, not to DMW. Then set
`threads.connector_hub.public_origin` and `data.identifiers.iri_base` to the `https`
origin, and remove `DMW_ACCOUNTS__SESSION_COOKIE__SECURE` from `compose.yaml`.

Without Docker, you need [uv](https://docs.astral.sh/uv/) and a MongoDB on
`127.0.0.1:27017` (for example `just db-start` from the repository root). From `server/`:

```sh
uv sync
uv run dmw-server
```

Every route is under `/api` (Q-35): `/api/accounts/...`, `/api/projects/...`,
`/api/content/...`, `/api/threads/...`, the sockets `/api/threads/live` and
`/api/connectors/live`, and the MCP endpoint `/api/mcp`. The only exception are the public
IRIs at the path of `data.identifiers.iri_base` (`/id/...`, ADR-0012), which must resolve
as published. OpenAPI: `/api/docs`, `/api/redoc` and `/api/openapi.json`, served only with
`server.api_documentation = true`. The default is off, so a hosted DMW does not publish
them; `just configure-local` turns them on for local use. The schema itself is always in
`schema/openapi.json` (`dmw-export-openapi`).

Every server response carries `X-Content-Type-Options: nosniff`, `Referrer-Policy:
no-referrer`, `X-Frame-Options: DENY` and a content policy that forbids loading, running
and framing (`default-src 'none'; frame-ancestors 'none'`); the docs pages, which load
Swagger UI from a CDN, get no content policy (`dmw.api.security_headers`). The web app's
own headers and HSTS come from the `web` container (`frontend/nginx.conf`).

Health checks:

- `GET /api/health/live`: the process is up. The image's `HEALTHCHECK` calls it inside
  the container, on `127.0.0.1:8000`.
- `GET /api/health/ready`: MongoDB is reachable. Otherwise 503 problem details.

Behind a proxy, set `server.trusted_proxy_addresses` to the proxies whose
`X-Forwarded-For` names the client: their addresses or networks, never `"*"` on a server
(any client could then name any address; the server warns). The default trusts none.
`just configure-local` trusts the web app's dev server (`127.0.0.1`), and `compose.yaml`
the `web` container's fixed address. Throttling of login, sign-up and password reset
counts by that address.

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

### MongoDB with a login (Path A)

Path B's MongoDB always needs a login. A MongoDB you installed, or the container of
`just db-start`, listens on 127.0.0.1 without one: fine on your own PC, not on a machine
others use. To turn authentication on:

1. In `mongosh`, create an administrator in `admin` and DMW's user, each with a password
   of your own (letters and digits only, or percent-encode it in the URL below):

   ```js
   db.getSiblingDB("admin").createUser({ user: "root", pwd: passwordPrompt(), roles: ["root"] })
   db.getSiblingDB("dmw").createUser({ user: "dmw", pwd: passwordPrompt(), roles: [{ role: "readWrite", db: "dmw" }] })
   ```

2. Turn authorisation on (`security.authorization: enabled` in `mongod.cfg`, or
   `mongod --auth`) and restart MongoDB.
3. In `.local/dmw/dmw.local.toml`, set
   `connection_url = "mongodb://dmw:<password>@127.0.0.1:27017/dmw?authSource=dmw"`.
   `just configure-local` keeps a URL with a user when it writes the file again.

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
startup. Never turn it off on a server others reach. `compose.yaml` turns it off for
`http://127.0.0.1:8080`; remove that line once TLS is in front.

## Sign-up and mail

Accounts come from first-administrator setup, invitations, and self-registration
(`accounts.self_registration`: `off`, `with_approval` (default) or `open`; Q-36, as in v1).
A registration confirms its email by a link, then waits for an administrator (Profile →
Registrations in the web app) unless the mode is `open`. "Forgot password" mails a reset
link; choosing the new password ends every session. Links work once, for
`accounts.email_token_lifetime_minutes` (30), and point at
`threads.connector_hub.public_origin`.

Mail goes out through `accounts.email.sender`:

- `none` (default): nothing is sent. Local installs use this; an administrator then
  approves registrations whose email is not confirmed, and resets need an administrator.
- `resend`: Resend's HTTP API, as v1. Set `accounts.email.from_address` (on the domain
  verified at Resend) and the key in the environment only:
  `DMW_ACCOUNTS__EMAIL__RESEND_API_KEY=...`. The key is never logged or returned.

The request routes are throttled per email and client address
(`[accounts.request_throttling]`); the web container adds `limit_req` as a second layer.

## Connectors and Threads locally

A connector pairs with and connects to `threads.connector_hub.public_origin`, which it
also signs. It is the one origin of app and API, so set it to the address the browser
uses: `http://127.0.0.1:5173` with the Vite dev server, `http://127.0.0.1:8080` with
Docker (`compose.yaml` sets it), the `https` host on a server. Plain `http` is accepted
for loopback addresses only. Then `dmw-connector pair <that origin>` and
`dmw-connector run` (see `connector/README.md`); the connector adds `/api` itself. The
server serves two WebSockets, `/api/connectors/live` for connectors and
`/api/threads/live` for browsers; the MCP endpoint is `POST /api/mcp`.

Which models can run which steps comes from
[`src/dmw/kernel/model-capabilities.toml`](src/dmw/kernel/model-capabilities.toml); name
your own file in `threads.model_capability_manifest_file` to add models (it replaces the
shipped one).

## Seed the example processes

`uv run dmw-seed-processes --project <name> --email <user> --server <origin>` loads the
fictional example (the v1 workflow as Workflows, steps, prompts, tools, skills and
artifacts, with its corpus) into a project through the API, as one merged change set. See
[`seed/processes/README.md`](seed/processes/README.md#loading-it-wp8b).
`--seed-directory seed/annual-reports` loads the MVP 2 seed, which has no corpus;
`--with-prepared` adds its `prepared/` layer as a second change set
([`seed/annual-reports/README.md`](seed/annual-reports/README.md#loading-it)).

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
skipped) unless `DMW_TEST_MONGO_URL` is set; the search tests also need MongoDB Search's
mongot beside it. Start both of your own, from the images `versions.toml` pins, as the
verify skill does (`.claude/skills/verify/SKILL.md`):

```sh
name=dmw-test-mongo
trap 'python ../scripts/mongo_search.py down "$name"' EXIT  # removes exactly what `up` made
export "$(python ../scripts/mongo_search.py up "$name" --owner server-tests)"
uv run pytest
```

Use a disposable MongoDB with fictional data only, never a real one: the tests refuse any
MongoDB that `scripts/mongo_search.py` didn't start, since only its start marks one disposable
(F144, `tests/mongo_databases.py`). CI runs all of the above against the same disposable stack
(`.github/workflows/server.yml`).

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
