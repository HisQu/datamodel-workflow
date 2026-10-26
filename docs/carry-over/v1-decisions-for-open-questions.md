# v1 decisions for the open questions

**Purpose.** Johannes, 2026-10-20: "check v1 for most of these questions where many
decisions were made and ask only if they seem a non fit for us"
([verbatim](../sources/johannes-intent-2026-10-20.md#verbatim), answer 10). This file
records what v1 decided for each open question, whether it fits v2, and a recommended v2
answer. It is evidence and proposals, not decisions. Nothing here enters v2 without a row
in [carry-over-matrix.md](carry-over-matrix.md) or a decision in
[open-questions.md](../open-questions.md).

**Sources read (read-only), 2026-10-19:**
- `legacy/dmw/datamodel-workflow` on `dev` (HEAD `847dbd44`), called **dev** below;
- `legacy/dmw/datamodel-workflow-refactor` on `refactor/datamodel-workflow`, called
  **refactor**;
- `legacy/deps/GTA` on `DynamicModelSelection` (`0d0f80e`) and `legacy/deps/GTA-refactor`
  on `refactor/completion-contract` (`c7667e1`).

Line numbers refer to those checkouts. Secret files were checked only for whether a
setting is present. No value was read or copied.

**Fit** means: *yes* (take v1's answer), *with changes* (take the idea, change the
form), *no* (v1's answer does not suit v2).

---

<a id="q-36"></a>
## 1. Sign-up flow (Q-36)

### 1.1 What v1 did

All of it is in `legacy/dmw/datamodel-workflow/src/datamodel_workflow/auth.py`. The
router is mounted at `/auth` (`.../src/datamodel_workflow/app.py:82`). The refactor moved
the code into `runtime/authentication.py` and `http_transport/auth_routes.py`. It kept the
same behaviour, including plaintext verification and reset tokens and the `dev_token`
reply (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/authentication.py:361-412`,
`.../http_transport/auth_routes.py:44-56`).

| Step | Endpoint | What happens | Lines in dev `auth.py` |
|---|---|---|---|
| Register | `POST /auth/register` | Takes username (3–30), email, password (8–200). Stores an Argon2 hash and `email_verified: false`, with no `permission_level` (so 0). Creates a verification token and sends the email. 409 if the username or email exists. | 302-305, 468-500 |
| Auto-login | (frontend) | After registering, the form logs in at once. | `frontend/src/components/auth/LoginForm.tsx:53-54` |
| Login | `POST /auth/login` | Login by email or username. Neither verification nor approval is checked. Returns a 15-minute JWT access token and sets a 14-day refresh cookie. | 55-56, 503-526 |
| Approval | none | Almost every route needs `permission_level >= 1` (`get_authorized_user`, about 40 uses), and root actions need `>= 2`. Nothing in the code sets the level: an operator sets it by hand in the database. Until then, users see "Your account is not approved yet. Please contact …" with a named team contact. | 394-418; `frontend/src/i18n/locales/en/common.json:880` |
| Verify email | `POST /auth/verify-email/request` (by email, public), `POST /auth/verify-email/confirm` (token) | The token is `token_urlsafe(32)`, valid 30 minutes and single use. The link is `<FRONTEND_ORIGIN>/verify?token=…`. The profile shows the status and a resend button. | 269-282, 421-443, 599-636; `frontend/src/components/auth/Profile.tsx:195-207` |
| Reset password | `POST /auth/password-reset/request` (email), `POST /auth/password-reset/confirm` (token, new password) | Same token form, 30 minutes. The link is `<FRONTEND_ORIGIN>/reset?token=…`. Confirming revokes every refresh token of the user and clears the cookies. | 285-298, 445-466, 639-687 |
| No account enumeration | the two request endpoints | Always answer `success`, whether or not the email exists or is already verified. | 604-611, 643-646 |
| Screens | `/login`, `/verify`, `/forgot`, `/reset` | | `frontend/src/App.tsx:1056-1059`; `frontend/src/auth/*.tsx` |

**Resend usage**
- Library: the Python `resend` SDK (`legacy/dmw/datamodel-workflow/pyproject.toml:27`).
- The key is set once at import, from `RESEND_API_KEY` (`auth.py:63, 69-70`).
- Each mail is one `resend.Emails.send({from, to, subject, html})` (`auth.py:435-443, 458-466`).
- The call is synchronous inside an `async` route, so it blocks the event loop while it sends.

**Templates**
- The HTML is built in code from i18n keys `auth.verify_email.*` and `auth.password_reset.*`: subject, greeting, intro, call to action, "valid for 30 minutes", ignore hint, signature.
- Keys and texts live in `frontend/src/i18n/locales/{en,de}/common.json` (en: lines 870-879).
- The backend reads them through `src/datamodel_workflow/i18n.py:14, 61-84` and picks the locale from `Accept-Language`.
- The signature names the team, so it is installation-specific.

**Settings (names only)**

| Name | Meaning | Where it is set in v1 |
|---|---|---|
| `RESEND_API_KEY` | Resend key | `.env`: present |
| `MAIL_FROM` | sender address | `.env`: present |
| `SEND_EMAILS` | send for real, or print the link | `env.shared`: present |
| `FRONTEND_ORIGIN` | base of the links | `env.shared`: present |
| `COOKIE_DOMAIN`, `COOKIE_SECURE`, `COOKIE_SAMESITE` | cookie attributes | `env.shared` |

`.env.example` lists them at lines 27 and 39-42. The refactor kept the same fields
(`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/settings/deployment.py:50-54`).

**Without mail** (`SEND_EMAILS` false):
- The link is printed to stdout.
- The request endpoints return the token as `dev_token` (`auth.py:447-448, 612-614, 649-651`).

**Gaps v1 itself recorded**
- No login rate limit. The deployment checklist asks for nginx `limit_req` on `/auth/login`
  (`legacy/dmw/datamodel-workflow-refactor/docs/DeploymentChecklist.md:36-38`).
- The server notes ask to throttle `/login`, `/register` and `/refresh`
  (`legacy/dmw/datamodel-workflow-refactor/docs/SERVER_MAINTAINANCE.md:52`).

### 1.2 Fit with v2

v2 has (see [accounts.md](../components/accounts.md)):
- first-administrator setup;
- invitations whose acceptance creates the account;
- cookie sessions with CSRF, plus bearer sessions;
- account roles `administrator` and `member`, and project roles;
- hashed tokens only (invariant 1);
- no mail sender: `InvitationNotifier` has no adapter.

The carried screens wait on typed seams
(`v2/frontend/src/api/accountsApi.ts:134-147`, `v2/frontend/src/milestones/plannedFeatures.ts:14-17`).

| v1 element | Fit | Why |
|---|---|---|
| Self-registration plus approval by an operator | **with changes** | It fits beside invitations. v1's approval was a hand edit in the database. In v2 it becomes an administrator action with a state machine. v1 users were logged in but blocked (403 everywhere). In v2 a pending account simply cannot log in yet. |
| Email verification by link, 30 minutes, resend possible | **yes** | The token must be stored as SHA-256 (v2 invariant 1); v1 stored it in plaintext. |
| Password reset by link, 30 minutes; all sessions end on reset | **yes** | Hash the token as above. |
| Always answer "success" on the request endpoints | **yes** | Same rule as v2's login, which never reveals whether an email exists. |
| Resend as the mail service, same key and sender | **yes** | Only the operator moves the key into v2's secret settings. Its presence in v1's `.env` is confirmed; the value was not read. The sender must stay on the domain verified in that Resend account. Sending mail from the server is not a provider call, so the "server never calls a provider" rule (Q-17) does not apply. |
| Resend called synchronously from an async route | **no** | v2 sends asynchronously: Resend's HTTP API through an async client, or the SDK in a worker thread. A send failure must not fail registration. |
| Username field, login by username | **no** | v2 logs in by email and shows a display name. Two login names add nothing. |
| `dev_token` in responses, links printed to the log | **no** | That breaks v2 invariant 1 (no token logged or returned beyond its owner). Without mail, v2 does what invitations already do (below). |
| Templates from i18n keys, en and de | **with changes** | Carry the texts through a carry-over row. Make the signature and product name settings, not "HisQu" in the text. Add an invitation mail, which v1 did not have. |
| JWT access token plus rotating refresh cookie | **no** | v2 already has opaque server-side sessions with CSRF, which suit one origin better (section 2). |
| No rate limit in the app | **no** | Registration and reset send mail on a paid account, so they need throttling in the app before self-registration is switched on. The accounts spec already proposes per-email and per-address back-off. v1 put this in nginx; keep that as a second layer. |

### 1.3 What v2 must build to reuse it

1. **Mail port and adapters.**
   - Replace `InvitationNotifier` with an `EmailSender` port: one message with recipient, locale, template and link.
   - Adapter `none` (the default; local installs) and adapter `resend`.
   - Templates `email_verification`, `password_reset`, `invitation` and `registration_received`, en and de, from v1's texts.
2. **Settings** (section `[accounts.email]`):
   - `sender = "none" | "resend"`;
   - `from_address` (v1 `MAIL_FROM`);
   - `installation_name` (replaces the hard-coded signature);
   - the secret `resend_api_key`, set as `DMW_ACCOUNTS__EMAIL__RESEND_API_KEY` in the same form as `DMW_MONGO__CONNECTION_URL` (`v2/compose.yaml`);
   - `[accounts] registration = "closed" | "approval"`, default `closed`;
   - `email_token_lifetime_minutes = 30` (v1's value).

   The links use the one public origin of section 2. v1 used a separate `FRONTEND_ORIGIN`.
3. **Account states.**
   - States: `pending_verification → pending_approval → active`, with `pending_approval → rejected` and `active ⇄ disabled`.
   - An accepted invitation proves the email, so it creates an `active` account as now.
   - The first administrator is unchanged and needs no mail.
   - Approval is a new `manage_accounts` operation (approve or reject). Optionally, approval can grant a project and role, as an invitation does.
4. **Email token record** `accounts_email_tokens`:
   - SHA-256 of the token, user, purpose (`verify_email`, `reset_password`), expiry and state (`pending → used | expired`);
   - new prefixes, e.g. `dmwv_` and `dmwr_`, in the same family as the others;
   - only the newest token per user and purpose counts.
5. **Routes** (under `/api/accounts`, see section 2):
   - `POST registrations`;
   - `POST email-verifications` and `…/confirm`;
   - `POST password-resets` and `…/confirm`;
   - `POST users/{id}/approve` and `…/reject`;
   - `PUT users/me/password`, for own password change, which accounts.md proposes.
6. **Without mail (`sender = "none"`):**
   - Self-registration is unavailable, and the screen says so.
   - An administrator can issue a reset link for a user. It is shown to the administrator once, exactly as invitation links are now.
   - "Forgot password" says to ask an administrator.
7. **Frontend:**
   - add a registration form (v1 `LoginForm` register mode);
   - add a pending-approval notice in place of v1's "contact …" text;
   - add an approval list on the account administration page;
   - wire the existing forgot, reset and verify pages to the new routes;
   - the `passwordReset` and `emailVerification` entries in `plannedFeatures.ts` get a milestone.
8. **Throttling:** per email and per client address on login, registration, verification and reset requests, before `registration = "approval"` is allowed on a reachable server.

**Recommended answer:** reuse v1's flow as above. Keep invitations, add self-registration with
verification and administrator approval, use Resend with v1's key and sender, store tokens
hashed, and leave mail off for local installs.

---

<a id="q-35"></a>
## 2. Serving (Q-35, Q-65)

### 2.1 What v1 did

**Containers** (`legacy/dmw/datamodel-workflow/docker-compose.yml:1-35`)
- `backend`: uvicorn on 8000, published only on `127.0.0.1:8000`.
- `frontend`: an `nginxinc/nginx-unprivileged` image with the built app, listening on 8080 and published on 3002 (`Dockerfile.frontend:1-14`).
- The refactor adds one `worker` service (`legacy/dmw/datamodel-workflow-refactor/docker-compose.yml:18-38`).

**nginx** (`legacy/dmw/datamodel-workflow/frontend/nginx.conf:1-32`)
- `location /api/` and `location /auth/` go to `http://backend:8000`. `proxy_pass` has no URI part, so **the prefix is kept, not stripped**.
- Everything else is `try_files $uri $uri/ /index.html`, the single-page fallback.
- `client_max_body_size 25m`, `proxy_read_timeout 300s`.
- The refactor adds WebSocket upgrade headers on `/api/` (`legacy/dmw/datamodel-workflow-refactor/frontend/nginx.conf:14-24`).

**Paths**
- The backend owns the prefix. Route decorators are written as `"/api/ontology…"`, `"/api/ner…"` and so on in `src/datamodel_workflow/routes/*.py`. Auth sits at `/auth` (`app.py:82`).
- In production the app calls its own origin: `API_BASE` is `""` unless the host is local (`frontend/src/config/api.ts:1-6`). So there was one public origin for app and API.
- TLS ended in front of port 3002. That host proxy is not in the repository. The cookie and JWT defaults name the production host (`auth.py:57, 60`).

**Local development**
- The CRA dev server runs on 3000 and calls `http://localhost:8000` directly (`api.ts:4-6`; `"proxy"` in `frontend/package.json:5`).
- CORS has `allow_credentials` and `ALLOWED_ORIGINS` (`app.py:74-80`, default `*`).

**Cookies** (`auth.py:241-266`)
- `refresh_token` is HttpOnly. `csrf_refresh` is readable by the page and must be echoed in `x-csrf-token` (`auth.py:529-538`).
- Both use `COOKIE_DOMAIN`, path `/`, `COOKIE_SECURE`, and `COOKIE_SAMESITE` (default `lax`).
- The access token is held in memory and sent as Bearer.

**Deployment rules** (`legacy/dmw/datamodel-workflow-refactor/docs/DeploymentChecklist.md`)
- HTTPS everywhere (line 39).
- `ALLOWED_ORIGINS` lists only the real frontend (26).
- Throttle login at the proxy (36-38).
- Exactly one worker (43).
- Proxy timeouts of at least 900 s (`docs/SERVER_MAINTAINANCE.md:32`).

### 2.2 Fit with v2

| v1 element | Fit | Why |
|---|---|---|
| One public origin, built app served by a small nginx, API proxied by path | **yes** | Same origin means no CORS and `SameSite=strict` cookies work (v2's default). Architecture §6 allows "a small web server". nginx-unprivileged is small and native, which suits C-2 (no Java, low RAM). |
| The server owns the `/api` prefix; the proxy does not strip it | **yes** | URLs then mean the same everywhere: in the browser, behind nginx, in the Vite dev proxy and in logs. It also removes Q-35's namespace clash (app `/connectors/pair` vs API `/connectors/…`). |
| A separate `/auth/` location | **no** | v2's accounts are ordinary routes and go under `/api/accounts`. |
| WebSocket upgrade on the API location (refactor) | **yes** | v2 needs it for `/threads/live` and `/connectors/live`. |
| Backend bound to 127.0.0.1, TLS terminated in front | **yes** | v2's compose already binds to 127.0.0.1. |
| Dev: frontend calls the API cross-origin with CORS | **no** | v2's Vite proxy already gives one origin in development. Keep it. |
| Cookie domain setting | **with changes** | Under one origin a host-only cookie is enough. v2 keeps `secure` and `same_site` and needs no domain. |
| 25 MB body limit, long proxy timeouts | **with changes** | Long LLM calls no longer run on the server; they are on connectors over WebSockets. Normal timeouts suffice for HTTP. WebSockets need `proxy_read_timeout` above the hub's heartbeat. Set the body limit to the largest corpus upload. |

### 2.3 Recommended v2 setup

**Server**
- Every HTTP and WebSocket route moves under `/api`: `/api/health`, `/api/accounts/…`, `/api/projects/…`, `/api/threads/live`, `/api/connectors/…`, and `/api/mcp` (`[threads.mcp_endpoint] path`).
- **Exception: public IRIs.** The identifiers router (`[data.identifiers] iri_base`, ADR-0012) stays at its own path, `/id/…`. It must resolve as published IRIs and must not change when the API moves.
- The OpenAPI page moves to `/api/docs`.

**Web container** (`web`, new in `compose.yaml`)
- An nginx-unprivileged image builds `frontend/dist` and serves it with the single-page fallback, as v1 did.
- It forwards `/api/` with upgrade headers, and `/id/`, to `server:8000` without stripping.
- It sets `limit_req` on `/api/accounts/sessions`, registrations and the reset and verification requests. That is a second layer behind the in-app throttling of section 1.
- It is published on `127.0.0.1:8080`. On a server, a TLS proxy in front publishes 443, as v1 did.

**Local development**
- Vite on 5173 keeps forwarding `/api` with WebSockets. It **stops stripping** the prefix: delete the `rewrite` line in `v2/frontend/vite.config.ts:27`.
- The server still runs on 8000.
- Docker users open the `web` container instead.

**Connector**
- It keeps pairing with an *origin* and adds the fixed base path `/api`: `/api/connectors/live` and `/api/connectors/device-authorizations` (`v2/connector/src/config/serverOrigin.ts:34`, `.../pairing/deviceAuthorizationClient.ts:42, 50`).
- The signed challenge text still names only the origin (accounts.md, "Connector authentication").
- [connector-protocol.md](../components/connector-protocol.md) needs one line to say so.

<a id="q-65"></a>
**Q-65 follows from this.**
- `public_origin` is the one origin of app and API: `http://127.0.0.1:5173` in development, `http://127.0.0.1:8080` with Docker, and the HTTPS host on a server.
- The pairing link `<origin>/connectors/pair` then always lands on the web app. The `dmw-connector pair <origin>` hint is right without the extra route.
- `GET /connectors/server-address` can stay as a convenience, or be dropped once the web app's own origin is the public origin.
- Recommended: (b), settled with Q-35.

**Recommended answer:** Q-35 option (b), in v1's form: a small nginx serves the app and
forwards `/api` and `/id`, and the server mounts its routes under `/api` so nothing is
stripped. That is one origin, with no CORS.

---

<a id="q-45"></a>
## 3. Provider capabilities (Q-45 superseded; feeds Q-25 and Q-63)

### 3.1 What GTA does

**Which models exist: live, from the provider**
- Legacy `list_available_models` asks OpenAI `models.list()`, Gemini `models.list()` filtered to `generateContent`, and KISSKI `/v1/models` (`legacy/deps/GTA/src/gta/capabilities.py:209-263`).
- The refactor adds Anthropic `models.list()` and pages through results (`legacy/deps/GTA-refactor/src/gta/capabilities.py:356-427`).
- Credentials are passed per call and never read from the environment (`legacy/deps/GTA-refactor/src/gta/completion/service.py:32-38`; `docs/completion.md:22-27`).

**What a model can do: mostly a static table**
- `ModelCapabilities` has `context_window_tokens`, `max_output_tokens`, `supports_tools`, and `source ∈ {live, static, unknown}` (`GTA-refactor/src/gta/capabilities.py:32, 43-50`).
- The values come from the hand-kept `_STATIC_CAPABILITIES` (`:69-117`; the Anthropic table is empty).
- Gemini limits are read live (`input_token_limit`, `output_token_limit`, `:148-170`). KISSKI live only confirms the model exists (`:215-239`).
- The lookup order is live, then static, then unknown (`:249-277`).
- Reasoning, image input, structured output and price are **not modelled**.

**Rules worth keeping** (`GTA-refactor/docs/completion.md:5-7, 218-229`)
- "A model's presence in a listing does not prove tool support."
- Unknown stays `None`, never guessed.
- Native tools are used only once verified; otherwise tools are emulated.
- Unknown usage is `None`, never 0. Cost is never made up.

**Error taxonomy, retry and concurrency**
- `translate_error` maps provider failures to auth, rate-limited (with parsed `Retry-After`), timeout, unavailable, context too long, and invalid (`providers/_common.py:101-167`).
- Only rate-limited and unavailable are retried, within a deadline (`service.py:189-201`; `policy.py:22-33`).
- One semaphore per (provider, model) limits concurrency (`service.py:48-84`).

**Local CLI probes**
- Codex `model/list` (`src/gta/completion/local/codex/probe.py:48-79`).
- The model list from Claude's SDK init (`local/claude.py:150-190`).

**Brittle parts**
- Name rules: prefix and regex filters per provider (`src/gta/model_filter.py:24-81`) and DMW's "no `image` in the name" (`legacy/dmw/datamodel-workflow/src/datamodel_workflow/model_catalog.py:160`).
- The static limits table.
- `supports_tools = "generateContent" in methods` in legacy, which is wrong (`legacy/deps/GTA/src/gta/capabilities.py:121`; the refactor fixed it to `None`).
- Retry decisions by string matching (`legacy/deps/GTA/src/gta/google_retry.py:10-27`).
- No cache and no override layer.
- Dev's `model_catalog.py` only works against an old GTA pin that still has alias tables (`model_catalog.py:13-15`).

### 3.2 What providers report now (checked 2026-10-19)

These facts change and must not be compiled in. They show that discovery can replace most of a
static table.

- **Anthropic** `GET /v1/models` now returns `capabilities` with:
  - `thinking` (and its types);
  - `effort` levels;
  - `image_input`, `pdf_input`;
  - `structured_outputs`;
  - `citations`, `batch`;
  - server tools;
  - `context_management`.

  It also returns `max_input_tokens`, `max_tokens`, `lifecycle` (active, deprecated, retired) and `retires_at`. GTA's empty Anthropic table is out of date.
- **Gemini** `models.list`: `inputTokenLimit`, `outputTokenLimit`, `supportedGenerationMethods`, `thinking`, `temperature` and `maxTemperature`.
- **OpenAI** `models.list`: only ID, owner and creation time (GTA's own comment, `GTA-refactor/src/gta/capabilities.py:58-62`).
- **KISSKI and other OpenAI-compatible servers:** model IDs only.
- **ACP agents:** only `promptCapabilities` and `mcpCapabilities` at `initialize`, and models without capabilities (v2 [connector.md CN-4](../components/connector.md#cn-4--capability-discovery-and-reporting)).
- **models.dev** (`sst/models.dev`, MIT): an open catalogue served as `https://models.dev/api.json`. Per model it has `reasoning`, `tool_call`, `structured_output`, `attachment`, input and output modalities, context, input and output limits, cost per million tokens, and release date. Provider-specific values override shared ones. It is community data: useful as a fallback, not as proof.

v2's present `server/src/dmw/kernel/model-capabilities.toml` matches models by globs on the
agent and model names and states capabilities by hand. It is exactly the kind of table Johannes
ruled out.

### 3.3 Proposal: discovery, then observation, then overrides

1. **Capabilities are named facts with a source, never booleans in code.**
   - Each fact is `(route, model, capability, value, source, observed_at, evidence)`.
   - Value is `yes`, `no` or `unknown`, or a number for limits.
   - Source is one of `provider_report`, `agent_report`, `observed`, `catalogue` or `override`.
   - Unknown stays unknown, as in GTA's rule.
2. **The capability vocabulary is data.**
   - Names such as `text`, `reasoning`, `tools`, `image_input`, `structured_output`, `context_tokens` and `output_tokens` live in a versioned vocabulary item, reviewed like other items. Steps name the capabilities they need from it.
   - A new provider feature is a new vocabulary entry plus a mapping, not a code change to the step model.
   - Raw provider fields are kept beside the mapped ones, so a later mapping can read old reports.
3. **Discovery runs on the connector**, because all provider traffic leaves from the PC (Q-17).
   - The connector has one small *reporter* per provider family. Each one calls that provider's models endpoint with the user's key and maps its native fields to the vocabulary. For Anthropic that is `capabilities` and limits; for Gemini, limits and `thinking`.
   - For agents it reports the ACP `initialize` facts and the agent's own model list. These are GTA's CLI-probe idea: Codex `model/list`, Claude's init models.
   - Reports are cached on the server per connector, with `observed_at`. "A cached list does not establish current access" (CN-4 already says so).
4. **Observation fills gaps from real turns.**
   - A turn that used tools successfully records `tools: yes (observed)` for that route and model.
   - A typed provider error records `no (observed)` with the error. That is GTA's `translate_error` taxonomy, extended with an "unsupported feature" kind.
   - Never infer from names. That drops GTA's regex filters.
5. **A catalogue feed is optional.**
   - The operator may enable a public catalogue such as models.dev. The server or connector fetches it on a schedule and stores it as a dated snapshot.
   - It only fills facts that no provider report or observation gives, and it is shown as "from catalogue".
   - Off by default for offline installs.
6. **Overrides are explicit and recorded.**
   - An operator or project override is a reviewed item, replacing today's TOML file. It is empty by default.
   - A host may also override for one turn (Q-45 option (b)). The override is stored in the turn and in provenance.
   - Overrides never change the recorded discovered fact.
7. **Precedence:** override, then provider or agent report, then observation, then catalogue, then unknown.
   - The step picker shows the winning value and its source.
   - When sources disagree, it shows the disagreement, e.g. provider says yes, last turn failed.
   - Missing means `unknown`, which Q-25 already shows as unknown, not as suitable.
8. **Carry over from GTA** as ideas (the connector is TypeScript, so not as code):
   - the `source` tag and null-for-unknown;
   - explicit credentials per call;
   - the error taxonomy with `Retry-After`;
   - retry only rate-limited and unavailable, within a deadline;
   - per-model concurrency limits;
   - CLI probes.

   **Leave behind:** static limits, name filters, alias tables, message-text retry decisions, and the `generateContent` means tools mistake.
9. **Fits the processes-as-data design.** "Refresh capabilities" can itself be a process step whose tools are the reporters. Its output is a versioned capability snapshot that Workflows pin, so a run records exactly what was known when it chose a model. Johannes wants the system self-referential (intent 2026-10-20); this is one small, concrete case.

**Open for Johannes, only if he disagrees:**
- whether a public catalogue may be used at all (it is third-party data);
- whether project overrides need review or are an administrator setting.

---

<a id="other"></a>
## 4. Other open questions

### 4.1 With v1 evidence

<a id="q-31"></a>
**Q-31 Pre-split input.**
- *v1:* sources were stored already split: 1 to `max_sections` text sections, checked by `validate_sections` (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/corpus/revision_encoding.py:61-80`, `.../corpus/ports.py:33-41`). Derived segmentation was a separate, reviewed artefact (`.../corpus/derivatives.py:36-41, 74-120`).
- *Fit:* yes.
- *Recommend:* (b): accept input that carries its segments; rule-based splitting for the rest.

<a id="q-33"></a>
**Q-33 Segment counts.**
- *v1:* annotation output flagged missing, duplicate and out-of-order sections. A "header after subentries" was `unexpected_section`. A wrong section count blocked acceptance (`annotation.section_count_mismatch`). The header was fixed as section 0 (`.../src/datamodel_workflow/annotation/parsing.py:66-98, 129-150, 166, 177, 417-421`).
- *Fit:* with changes. v1 hard-coded RG's shape; v2's rules are declarative.
- *Recommend:* (b): optional min and max counts per segment type, reported as import findings. Following v1, a count rule may also block *acceptance of outputs* that break it.

<a id="q-37"></a>
**Q-37 Project in the address.**
- *v1:* everything sat under `/app` with query parameters (`view`, `document_id`, `thread`, …). The project came from `?project=` with an installation default (`legacy/dmw/datamodel-workflow-refactor/frontend/src/application/ApplicationWorkspace.tsx:40-75`). `?branch=` was omitted when it was `main` (`docs/branch_versioning.md:60-72`). The design rule was that reload and shared links restore the view (`docs/design/UX-Foundation.md:415`).
- *Fit:* the rule fits; the query form was what the UX review criticised.
- *Recommend:* (a) `/p/<project>/…`, keeping v1's rule that the URL names everything needed to reopen the view, and v1's "omit `main`".

<a id="q-38"></a>
**Q-38 v1 review dialogs.**
- *v1:*
  - Components: `OntologyReviewDialog`, `review/OntologyMergeEntityCard.tsx`, `OntologyReviewPanel.tsx`, `ontologyMergeDecisionState.ts`.
  - One decision per entity: `add | merge | reject`, with field-level operations (`legacy/dmw/datamodel-workflow-refactor/frontend/src/types/ontologyMergeReview.ts:3-5, 136-149`).
  - Decisions are bound to the frozen inputs (`.../src/datamodel_workflow/datamodel/design/review.py:92-168`).
- *Fit:* as design evidence only. M5 was built new.
- *Recommend:* close as (a) with nothing re-carried. The per-entity decision model is worth reusing for Q-41.

<a id="q-39"></a>
**Q-39 Checks in a worker process.**
- *v1:*
  - The refactor ran validation in a network-disabled `spawn` process pool with a hard wall deadline, then terminate and kill (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/bounded_execution.py:117-156, 420-470`).
  - Policy: 2 workers, 100 tasks per worker, 64 MB transport (`.../runtime/settings/sandbox.py:6-13`).
  - Validation defaults: 5 s, 100,000 triples, no inference (`.../datamodel/validation/models.py:82-91`).
  - There was no memory cap. dev used a `spawn` pool too (`legacy/dmw/datamodel-workflow/src/datamodel_workflow/background_workers.py:22-39`).
- *Fit:* yes, plus a memory cap. A warm pool removes the one-second start cost named in the question.
- *Recommend:* (b) as v1 built it (warm, killable pool, finite worker life), adding `RLIMIT_AS` on Linux and a Job Object on Windows. Build it before the server is shared, not after NRESE.

<a id="q-41"></a>
**Q-41 Two changes to one RDF item.**
- *v1:*
  - Merges decided per entity (`add`, `merge` into a target IRI, `reject`), with field-level `add/replace/reject` per predicate (`legacy/dmw/datamodel-workflow-refactor/docs/ontology_merging.md:203-217`; `.../datamodel/merge/decisions.py:30, 145-205`).
  - Conflicts carry `kind`, `blocking`, affected triples and resolution options (`.../merge/serialization.py:136-148`). A blocking conflict saves nothing (`.../merge/review.py:372-384`).
  - A rename without updating shapes and competency questions was blocked (`docs/refactor_plan.md:1480`).
- *Fit:* with changes. v1 merged a generated snippet into the model; Q-41 is two concurrent change sets.
- *Recommend:* (b): merge automatically when the touched terms are disjoint. When they overlap, show v1's per-term, per-predicate decision ("keep main / take change / both") instead of asking the author to redo the change by hand.

<a id="q-48"></a>
**Q-48 No OS keychain.**
- *v1:* Connect failed closed: "An operating-system credential store is required". There was no fallback and no secrets in environment variables (`legacy/dmw/datamodel-workflow-refactor/connect/src/dmw_connect/credentials.py:24-34`; `connect/README.md:27-31`).
- *Fit:* yes.
- *Recommend:* (a) for the MVP. Later (b) in the age format ADR-0010 already uses for the account keychain, so there is one encrypted-file format.

<a id="q-50"></a>
**Q-50 Cost limits.**
- *v1:*
  - Usage was reserved before and settled after every call. Unknown usage stayed charged, never 0 (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/connection_usage.py:174-316`; `.../connections/usage_policy.py:21-150`).
  - Limits were calls and tokens, not money: `max_calls`, `max_estimated_tokens`, `max_output_tokens`. They applied per connection, project, Thread and batch (`.../core/usage.py:12-21, 46-52`).
  - Project limits could only narrow the installation's (`.../projects/administration.py:264-296`).
- *Fit:* with changes. v2's server never calls a provider, so reservation happens at turn admission and is settled from the connector's usage report.
- *Recommend:* keep (a) for M3–M4, but carry v1's rules now: unknown is never 0, limits are in tokens and calls, and projects narrow the installation. (b) and (c) follow with Q-18.

<a id="q-51"></a>
**Q-51 Problem codes table.**
- *v1:* no shared registry. Dotted codes were written at each raise site (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/core/errors.py:1-33`). Connect had its own `reason_code` strings (`.../routes/runners.py:77-81`). The frontend never branched on codes.
- *Fit:* no. This is the drift v2 avoids.
- *Recommend:* (b), one exported table.

<a id="q-53"></a>
**Q-53 Turns that never reached a provider.**
- *v1:*
  - Running work was marked `worker_interrupted` at restart and never replayed automatically; only an explicit retry re-queued it (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/pipeline_storage.py:680-690`; `.../threads/pipeline.py:775-792`).
  - A cancelled Connect call "may still have reached the provider" and is never replayed (`connect/README.md:37-39`).
  - Partly billed runs were never replayed (`docs/refactor_plan.md:1004`).
- *Fit:* yes. (b) only releases turns that certainly never left the PC, so it keeps v1's rule.
- *Recommend:* (b).

<a id="q-55"></a>
**Q-55 Results over the frame limit.**
- *v1:*
  - Connect frames were capped at `max_frame_chars` 4096 and `max_completion_frame_bytes` 1 MB. Oversized frames were rejected and the socket closed with 1008. Limits were advertised to the client (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runners/config.py:19-22`; `.../routes/runners.py:114-120, 213-216, 331`).
  - Tool replies were clipped at 64 KB with `truncated` and `total_characters` (`.../generation/request_tools.py:40, 335-341`).
- *Fit:* yes, as a pattern.
- *Recommend:* (a), marking the cut as v1 did: a count of dropped messages, keeping the last answer.

<a id="q-56"></a>
**Q-56 Missing API key.**
- *v1:* lumped missing personal credentials into `connection.installation.unavailable` and `connection.provider.unavailable` (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/pipeline.py:1288-1299`). A typed "auth required" error was planned but not built (`docs/refactor_plan.md:727`).
- *Fit:* v1 saw the gap.
- *Recommend:* (b) `api_key_missing`.

<a id="q-58"></a>
**Q-58 Administrators and others' connectors.**
- *v1:* listing and revoking were owner-only, with no administrator view (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/routes/runners.py:279-298`). There was a cap of 32 devices (`.../runners/config.py:15`).
- *Fit:* v1 left this unsolved.
- *Recommend:* (a).

<a id="q-60"></a>
**Q-60 Learning of a host offer.**
- *v1:* no notifications. A "private inbox" over the user's Threads with `needs_review` and `needs_input`, grouped as `needs_attention` (`legacy/dmw/datamodel-workflow-refactor/docs/Workpackage9a.md:5`; `.../threads/thread_queries.py:18, 55`).
- *Fit:* yes. That is the inbox already built as (a).
- *Recommend:* close as (a). Add (b) only if offers must appear in the Thread log.

<a id="q-66"></a>
**Q-66 Where "read up to" is kept.**
- *v1:*
  - Kept on the **server**: per user and project, `read_revisions` (Thread to revision), at most 1000 (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/projects/user_preferences.py:18, 121-123, 184`).
  - A mark ahead of the Thread is rejected (`:291-295`).
  - Route `/api/projects/{id}/preferences` (`.../routes/user_preferences.py:32`).
  - Unread means revision > mark (`.../runtime/pipeline_storage.py:383-389`).
- *Fit:* yes. It differs from the v2 proposal (b).
- *Recommend:* (a) as in v1: one small record per user and Thread, using the entry number.

<a id="q-68"></a>
**Q-68 Conflict rules per project.**
- *v1:* no configurable conflict rules. The general rule was that project settings may only *narrow* installation settings (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/projects/administration.py:225, 264-330`). Settings were versioned with history (`.../routes/project_settings.py:121-223`).
- *Fit:* the narrowing rule fits.
- *Recommend:* (a) now. When needed, (c) with v1's rule that a project may narrow, not loosen.

<a id="q-69"></a>
**Q-69 Few-shot examples in prompts.**
- *v1:*
  - Only accepted results were used. They were ranked by whole-document embedding similarity (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/example_index.py:1, 68`).
  - The order was deterministic: score, then ID, top *n* (`.../runtime/pipeline_examples.py:209-235`).
  - The count came from markers in the frozen step (`:69-74`).
  - The current input and superseded results were excluded; zero examples was normal (`docs/Workpackage6.md:22`).
  - Each example was rendered as a `--- MODEL EXAMPLE n ---` block with source text, explanation, TBox and ABox (`.../knowledge/examples.py:153-165`).
  - Abbreviation expansion lived in the embedding dependency (`legacy/deps/Embedding/src/embedding/resolve_abbreviations.py`).
- *Fit:* with changes. Johannes (2026-10-20) wants selection as a tool that runs the vector search under the user's control, with flexible source subsets and abbreviation expansion as its own process step.
- *Recommend:* (c).
  - A deterministic selector `few_shot_examples@1` (tags or pinned items) rendering v1's block format.
  - A similarity-search tool whose result (IDs, scores, index version) is recorded in the turn, so the turn stays reproducible.
  - Confirm the block format with Johannes, as the question already says.

<a id="q-70"></a>
**Q-70 Who resolves an issue.**
- *v1:* issues could only be created, by any approved user, on GitHub. There was no resolve route (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/routes/issues.py:41-67`).
- *Fit:* no rule to carry.
- *Recommend:* (a).

<a id="q-71"></a>
**Q-71 Property for new definitions.**
- *v1 decided:* "DMW therefore doesn't hard-code properties. The designer maps roles to properties, with defaults from RDFS, SKOS, IAO and OWL" (`legacy/dmw/datamodel-workflow-refactor/docs/refactor_plan.md:927-933`). The core ontology moves definitions to `obo:IAO_0000115` and examples to `obo:IAO_0000112` (`:184`). The viewer read both `skos:definition` and IAO_0000115 (`.../datamodel/views/rdf.py:32-35`).
- *Fit:* yes, and it differs from what is built (always `skos:definition`).
- *Recommend:* (c): a role-to-property mapping per data model (definition, example, label, …). The default is the property most terms of the version already use (option (b)); `skos:definition` applies only when the version has none.

<a id="q-72"></a>
**Q-72 Types of individuals.**
- *v1:* not shown. An "Instances" pane was planned (`legacy/dmw/datamodel-workflow-refactor/docs/ontology_viewer.md:246, 383-385`).
- *Fit:* fills v1's planned gap.
- *Recommend:* (a).

<a id="q-73"></a>
**Q-73 Changes on an older version.**
- *v1:* publishing was guarded by the branch head (`publication.branch.head_changed`, `legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/datamodel/publish/core.py:408-433`). Other edits used `expected_revision`. The viewer was read-only (`docs/ontology_viewer.md:356-357`).
- *Fit:* yes.
- *Recommend:* (a). The server's version check already refuses stale patches, as v1 did.

<a id="q-74"></a>
**Q-74 Large ontologies.**
- *v1:* lazy expansion of the relation tree, never the full tree (`legacy/dmw/datamodel-workflow-refactor/docs/ontology_viewer.md:485, 586`). A view model cached by content hash (`:75-77`). Import limits of 24 documents, 8 MB, 100,000 triples and 90 s (`.../datamodel/snapshots/ports.py:54-66`).
- *Fit:* yes.
- *Recommend:* (a) for the MVP. Then (b) children on demand, as v1 did, with a size limit like v1's.

### 4.2 Without v1 evidence

- **Q-1, Q-3, Q-7, Q-11:** settled by ADR-0004 and ADR-0006 (architecture §11), but their status lines still say `open`. Mark them decided.
- **Q-2:** effectively settled by Q-28: the carried React frontend stays. Mark it decided.
- **Q-5:** architecture §6 gives one compose stack. Section 2 adds the `web` container.
- **Q-10:** v1's database holds real user data and must not be touched (AGENTS.md). Fresh start; re-import the corpus from its source files.
- **Q-18:** the orchestrator shows its plan and cost first. Stop on a token or call budget (v1's units, Q-50) and on a SHACL failure rate.
- **Q-27:** the scenarios belong in the sign-off with Johannes and Patrick on 2026-10-21;
  nothing to take from v1.
- **Q-34:** follow ADR-0012 (IRIs under one configured base). Fix the version segment
  once the FAIR details of Q-27 are agreed.
- **Q-49:** (a), one subject per Thread.
- **Q-52:** (a), generate the pairing types from OpenAPI.
- **Q-54:** check with a real Codex session first, as proposed.
- **Q-59:** (a), print the fingerprint.

---

## 5. Where Johannes must really decide

Only these points differ from v1 or have no v1 answer that fits:

1. **Q-36:** self-registered accounts need administrator approval, as in v1. **Recommended:** yes, through an approval list in place of v1's manual database edit. Mail is off on local installs.
2. **Q-45 / section 3:** may a public model catalogue (models.dev) be used as a labelled fallback? Do project capability overrides need review?
3. **Q-66:** v1 kept read markers on the server. The v2 proposal says browser only. **Recommended:** v1's answer.
4. **Q-71:** v1 decided "don't hard-code properties". What is built always writes `skos:definition`. **Recommended:** v1's role mapping.
