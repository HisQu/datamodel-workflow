# DMW web app

The browser frontend of DMW v2: React 19, TypeScript (strict), Vite, Tailwind 3 and the
`app-*` theme. Carried over from v1 (carry-over row CO-1) and restructured; see
[UX review](../docs/ux-review.md).

## Run

```sh
npm install
npm run dev        # http://127.0.0.1:5173, forwards /api/* to the DMW server on :8000
npm run check      # type-check, lint, tests, size checks and build, as CI does
```

| Script | Does |
|---|---|
| `dev` / `build` / `preview` | Vite dev server, production build into `dist/`, serve the build |
| `typecheck` | `tsc --build` over the app and the config files |
| `lint` | ESLint (typescript-eslint strict, type-checked; React hooks), no warnings allowed |
| `test` | Vitest, for logic only: problem responses, error texts, state machines, routes, locales |
| `check:maintainability` | Files above 500 lines fail; repeated class strings are listed |
| `api:generate` | Export the server's OpenAPI document to `../schema/openapi.json` (needs `uv`) and generate `src/api/generated/openapiSchema.ts` from it, then run `live:generate`; CI fails when anything is stale |
| `live:generate` | Export the browser live schema to `../schema/thread-live/` (needs `uv`) and generate `src/api/generated/threadLive/` from it: the message types and each schema as a module for runtime checks (`live:types` alone skips the export) |

## Configuration

Copy `.env.example` to `.env.local` to change it.

- `VITE_DMW_API_BASE_URL` (build time): the API base URL. Default `/api`.
- `DMW_DEV_SERVER_URL` (dev server only): where `/api/*` goes. Default `http://127.0.0.1:8000`.
  The dev server strips the `/api` prefix, because the server serves its routes at the root.
  It forwards the Threads live socket (`/api/threads/live`) too. The server accepts a
  socket only from allowed origins, so for development set
  `threads.live_updates.allowed_origins = ["http://127.0.0.1:5173"]` in the server's local
  configuration (see `server/README.md`).

## Structure

```
src/
  app/          router, route patterns and path builders (appPaths), session guard, error pages
  api/          one module per resource (accounts, projects, content/, threads/), typed from the
                generated OpenAPI schema; http/ holds the client, CSRF header, problem-details
                parsing; threads/liveMessages.ts checks live messages against schema/thread-live/
  errors/       the one error type (UiError), its texts, and ErrorNotice, the one error display
  milestones/   which feature arrives in which milestone, and the "coming in Mx" views
  session/      cookie session: state machine (signed in, signed out, expired) and provider
  projects/     the chosen project (kept in the browser), the project picker and projects page
  connection/   server readiness check and the top bar indicator
  layout/       app shell: top bar with sections, sidebar
  features/     auth, profile, connectors, sources, ontology, annotation, threads, reviews,
                discussion, items, workflowSaving: one folder per feature; threads/ is split by
                concern (live/ socket and log, list/, page/, entries/, composer/, hosting/, start/,
                beside/, status/, data/); reviews/ into list/, page/, state/ and diff/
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
  asks the user to sign in again.
- **Errors.** Every failure is a `UiError` and is shown by `ErrorNotice`. Server errors are
  read from RFC 9457 problem details in one place (`api/problemResponses.ts`) and texts
  are chosen by problem code, never by matching message text. Unexpected errors are logged.
- **Not yet served.** An operation whose v2 endpoint does not exist yet rejects with
  `featureUnavailable`; the page then says "coming in milestone Mx", or "not scheduled yet"
  while an open question decides it (password reset, email verification: Q-36). The schedule
  of each feature is set once, in `milestones/plannedFeatures.ts`. No placeholder data.
- **State.** Status changes are explicit state machines (`shared/state/stateMachine.ts`):
  an event that is not allowed in a state throws.
- **Texts.** All user-facing text is in both locales with the same keys; English is the
  fallback. `i18n/locales.test.ts` checks parity and the keys built at run time.
- **Look.** Use the primitives in `src/ui/` and the `app-*` classes; see
  [docs/ui-primitives.md](docs/ui-primitives.md). Keep files under about 500 lines.
