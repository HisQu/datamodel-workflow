# DMW web app

The browser frontend of DMW v2: React 19, TypeScript (strict), Vite, Tailwind 3 and the
`app-*` theme. Carried over from v1 (carry-over row CO-1) and restructured; see
[UX review](../docs/ux-review.md).

## Run

```sh
npm install
npm run dev        # http://127.0.0.1:5173, forwards /api/* and /id/* to the DMW server on :8000
just check-web    # type-check, lint, format, tests, wording checks and build, as CI does
```

| Script | Does |
|---|---|
| `dev` / `build` / `preview` | Vite dev server, production build into `dist/`, serve the build |
| `typecheck` | `tsc --build` over the app and the config files |
| `lint` | ESLint (typescript-eslint strict, type-checked; React hooks), no warnings allowed |
| `format` / `format:check` | Prettier rewrites or checks the code (`.prettierrc.json`, print width 120; `.prettierignore` leaves generated and vendored code); `just check-line-length` bounds the strings and comments it can't wrap |
| `test` | Vitest, for logic only: problem responses, error texts, state machines, routes, locales |
| `check:maintainability` | Duplicate patterns, screen wording, permission gates, project routes, entry cycles and the UI boundary; file size is `scripts/check_file_size.py` |
| `api:generate` | Export the server's OpenAPI document to `../schema/openapi.json` (needs `uv`) and generate `src/api/generated/openapiSchema.ts` from it, then run `live:generate`; CI fails when anything is stale |
| `live:generate` | Export the browser live schema to `../schema/thread-live/` (needs `uv`) and generate `src/api/generated/threadLive/` from it: the message types and each schema as a module for runtime checks (`live:types` alone skips the export) |

## Configuration

Copy `.env.example` to `.env.local` to change it.

- `VITE_DMW_API_BASE_URL` (build time): the API base URL. Default `/api`.
- `DMW_DEV_SERVER_URL` (dev server only): where `/api/*` and `/id/*` go. Default
  `http://127.0.0.1:8000`. The paths reach the server unchanged: it serves every route
  under `/api` (Q-35). The dev server forwards the WebSockets (`/api/threads/live`) too.
  The server accepts a socket only from allowed origins, so for development set
  `threads.live_updates.allowed_origins = ["http://127.0.0.1:5173"]` in the server's local
  configuration, and `threads.connector_hub.public_origin = "http://127.0.0.1:5173"`, the
  one origin of app and API in development (see `server/README.md`).

## Serving

App and API share one public origin (Q-35, Q-65). `Dockerfile` builds the app and serves
`dist/` on `nginxinc/nginx-unprivileged` (`nginx.conf`): every unknown path falls back to
`index.html`, `/api/` is forwarded to the server with WebSocket upgrades, and `/id/` (the
public IRIs) too, both without stripping the prefix. `limit_req` throttles sign-in and the
mail-sending account requests. `compose.yaml` runs it as `web` on `127.0.0.1:8080`.

TLS ends in a proxy in front of `web`, which forwards `https://` (and `wss://`) to
`127.0.0.1:8080`; DMW has no certificates of its own. The `web` container keeps the
browser's `Host`, so the server's own-origin check of WebSockets holds behind both.

The TLS proxy must append the client's address to `X-Forwarded-For` (nginx:
`$proxy_add_x_forwarded_for`; Caddy does it by default). `web` trusts that header only
from the compose network's gateway, where the published port's connections come from
(`set_real_ip_from` in `nginx.conf`, the subnet in `compose.yaml`), then sends the server
the client's address alone. The server trusts only `web`'s fixed address
(`server.trusted_proxy_addresses`). So the login limit counts each client, and a client
cannot name its own address.

`nginx.conf` sends the app's security headers on every path but `/api/` and `/id/`, where
the server sends its own: a content policy (`default-src 'self'`; scripts from this origin
only; Ajv standalone validators are precompiled by `npm run live:validators` as part of
`api:generate`, with a drift check on every build;
inline styles, which Monaco injects; the API and its WebSockets on this origin; no
framing), `nosniff`, `Referrer-Policy: no-referrer` and `X-Frame-Options: DENY`. HSTS
(one year) goes out when the TLS proxy sends `X-Forwarded-Proto: https`.

## Structure

```
src/
  app/          router, route patterns and path builders (appPaths), session guard, error pages
  api/          one module per resource (accounts, projects, content/, threads/), typed from the
                generated OpenAPI schema; http/ holds the client, CSRF header, problem-details
                parsing; threads/liveMessages.ts checks live messages against schema/thread-live/
  errors/       the one error type (UiError), its texts, and ErrorNotice, the one error display
  session/      cookie session: state machine (signed in, signed out, expired) and provider
  projects/     the chosen project (kept in the browser), the project picker and projects page
  connection/   server readiness check and the top bar indicator
  layout/       app shell: top bar with sections, sidebar
  features/     auth, profile, connectors, sources, ontology, annotation, threads, reviews,
                discussion, items, workflowSaving, workflows: one folder per feature; threads/ is
                split by concern (live/ socket and log, list/, page/, entries/, composer/, hosting/,
                start/, beside/, status/, data/); reviews/ into list/, page/, state/ and diff/;
                workflows/ into model/ (the pure graph, layout and progress), data/ (reading a
                Workflow and what it pins), graph/ (React Flow), outline/ (the list view), view/,
                library/ and page/
  shared/       state machines, loading, storage helpers, date formatting, content references,
                version sorting
  ui/           shared primitives, by kind (buttons, feedback, overlays, layout, content, controls)
  theme/        theme tokens, semantic app-* classes, light, dark, retro and neon
  i18n/         i18next set-up and the English and German texts
```

## Conventions

- **Routes.** Every item kind has its own route, built only through `app/appPaths.ts`.
  Versioned items use the server's form `<id>@<version>` in one path segment. Query
  parameters hold view state only (`beside=ontology`, `display=raw`).
- **Live updates.** One WebSocket per browser tab, shared by every watched Thread and the
  followed project's Thread list (`features/threads/live/`). Each Thread keeps a gap-free
  log; a subscription resumes after the last entry held; an out-of-order delivery is
  reported and repaired over HTTP. A project subscription gets the whole list on every
  (re)subscribe, then each changed line (`features/threads/list/projectThreads.ts`).
- **Data.** Pages call typed functions in `src/api/`. Wire types come from the generated
  OpenAPI schema (`ApiSchema<"…">`), never written by hand. A response is checked against the
  contract before it is used. Each pane loads on its own (`useLoad`) and fails on its own.
- **Session.** The browser uses a cookie session. The HTTP client adds `X-CSRF-Token` on
  every unsafe method, and reports `authentication_required` to the session, which then
  asks the user to sign in again. Each session the tab is in has its own epoch
  (`api/http/sessionCredentials.ts`): an answer whose signed-in session ended meanwhile is
  dropped as aborted, a late refusal ends only the session that sent it, and state kept
  for one session forgets itself through `onSessionChange`. Every request of a signed-in tab
  carries its session's tag (`X-DMW-Session`; in URLs the browser requests itself,
  `browserApiUrl` adds `dmw_session`), so the server refuses it when another tab's sign-in
  replaced the shared cookie or the request names none; the server's table of outcomes is in
  [accounts.md](../docs/components/accounts.md#browser-session-binding). A refusal for naming none loads the
  page again, at most once a minute (`session/outOfStepReload.ts`). The provider hands each
  new session to the HTTP client at its transition, before any view renders in it. A sign-in
  waits for a sign-out still under way. A companion app's sign-in or an issued IRI that comes
  to the sign-in page goes on at once after a sign-in there, and asks "Continue as …?" for an
  account the page found signed in.
- **Errors.** Every failure is a `UiError` and is shown by `ErrorNotice`. Server errors are
  read from RFC 9457 problem details in one place (`api/problemResponses.ts`) and texts
  are chosen by problem code, never by matching message text. Unexpected errors are logged.
- **Accounts.** Sign-in, registration (`/register`), email verification (`/verify`) and
  password reset (`/forgot`, `/reset`) follow v1's screens (Q-36). Administrators approve
  registrations under Profile → Registrations; the Projects page shows the chosen
  project's permission history to those who manage its members (Q-67).
- **State.** Status changes are explicit state machines (`shared/state/stateMachine.ts`):
  an event that is not allowed in a state throws.
- **Texts.** All user-facing text is in both locales with the same keys; English is the
  fallback. `i18n/locales.test.ts` checks parity and the keys built at run time.
- **Workflow view.** `workflowGraph()` (`features/workflows/model/`) decides what is shown:
  the main pipeline in one row, inputs, sub-workflows and artifact sources collapsed until
  opened, node IDs equal to the runner's flattened step keys. `graphLayout` places it
  (dagre for input clusters); React Flow only draws. The list view shows the same graph for
  keyboard and screen-reader use.
- **Look.** Use the primitives in `src/ui/` and the `app-*` classes. Before a screen, read
  the DMW UI standard and the generated catalogue of shared parts in
  [docs/ui-primitives.md](docs/ui-primitives.md). Keep files under about 500 lines.
