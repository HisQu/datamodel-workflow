# Runbook: MVP 2 from zero on one Windows PC

Everything runs locally, on loopback addresses. The walkthrough is in
[README.md](README.md); this page is the setup, what to do when something goes wrong, and
what MVP 2 does not do yet. It follows the root [README.md](../../../README.md) (Path A),
step by step, and adds only what MVP 2 needs.

The times are from the rehearsal on 2026-10-19 on a fresh clone (Windows 11, uv cache
warm). A PC without a uv or npm cache takes a few minutes longer for steps 2 and 4.

| Part | Where | Port |
|---|---|---|
| MongoDB | the Windows service, or the container `dmw-mongo` | `127.0.0.1:27017` |
| DMW server | `just server` | `127.0.0.1:8000` |
| Web app (Vite, forwards `/api` to the server) | `just web` | `http://127.0.0.1:5173` |
| Connector | `just connector-run` | connects out to 5173 |

If a port is taken, choose others once: `just web_port=5191 server_port=8091
mongo_port=27091 configure-local`. The rehearsal used those.

## Before the demo: approve tools

After setup, rehearse every tool-backed step once. A version's first attempt records
a consent request. In another terminal, list requests with:

```powershell
$env:DMW_CONNECTOR_DATA_DIRECTORY = "$PWD/.local/dmw/connector-data"
node connector/dist/cli/main.js tools list --server http://127.0.0.1:5173 --config .local/dmw/connector.toml
just connector-approve-tool
```

Use the origin selected at setup if you changed ports. Review and approve every tool
version the demo uses, then retry each step. Repeat until all steps run and `tools
list` shows no waiting requests. Changed versions need fresh consent. For a local
demo PC only, you can set `[tool_consent]` / `mode = "never"` in
`.local/dmw/connector.toml` and restart the connector to disable prompts.

## 1. Set up (about 25 minutes, most of it waiting)

All commands in PowerShell, in the folder of the clone. One window each for the server,
the web app and the connector.

| # | Command | What it does | Time |
|---|---|---|---|
| 1 | `winget install …` (README, A1), then a new terminal; `just check-prerequisites` | Git, uv, Node 24, just, MongoDB; also says whether your SSH key reaches `HisQu/GTA` (`GTA access ok`) | 10 min |
| 2 | `git clone --branch v2 https://github.com/HisQu/datamodel-workflow.git dmw-v2`; `cd dmw-v2`; `just install` | the code and its packages | 1.5 min (5 min without caches) |
| 3 | `just configure-local` | writes `.local/dmw/` with the setup token, every provider, the workspace and the profile `annual-reports` | 5 s |
| 4 | `just annual-reports-prepare` | builds the converter's wheel and puts the six reports into the workspace, each checked against its SHA-256 | 5 s with the PDFs present; about 1 min to download 60 MB |
| 5 | `just db-start` | MongoDB (the service, or a container) | 5 s |
| 6 | `just server` (window 1), `just web` (window 2) | ready when the server logs `Application startup complete` | 10 s |
| 7 | `just setup-token`, `just open`: **Set up the first administrator** | your account | 1 min |
| 8 | `just seed-annual-reports <your email>` | project **reports**: the starter and the empty corpus "Annual reports". As the project's creator you curate every kind already, so it prints `Curator of: nothing new` | 15 s |
| 9 | `just connector-status` | every agent and API route, with its state and next step | 10 s |
| 10 | `just connector-pair`, then **Approve pairing** in the browser | pairs this PC | 1 min |
| 11 | `just connector-run` (window 3) | serves turns; at start it opens one session of each ready agent, without a prompt, to learn its models | 30 s |

Optional: `just seed-example-register <your email>` loads MVP 1's example as project **demo**.

**The PDFs.** `just annual-reports-prepare` downloads from the addresses in
`tools/annual-reports/reports.toml`: Bayer 2025 from `reports.bayer.com`, Bayer 2024 and
Mercedes-Benz from the Bundestag lobby register (the companies' own servers refuse scripts),
SAP from `sap.com`. A download broken off is tried three times. If one still fails, save
the PDF by hand as `.local/dmw/workspace/annual-reports/<report id>.pdf` and run it again;
the SHA-256 check decides whether it is the right file. On 2026-10-20 `sap.com` closed
both SAP downloads after about 1 MB (`IncompleteRead`), from scripts and from curl; save
them from a browser, or leave SAP out: the walkthrough needs only Bayer 2025 live.

**Who can do what.** The project's creator curates every item kind and the corpus
(`creator_curates`, on by default), and while you are the project's only member the merge rules let you merge your own change sets. People
you invite as contributors can propose and comment; approving and merging stays with
curators. Once a project has a second member, a change to a **tool** needs a curator other
than its author (a project rule in the project's settings), and only a corpus curator re-imports a corpus
directly.

## 2. Check before the demo

- `just connector-status` shows `claude-code` and `codex` as `ready`, and the profile
  `annual-reports`.
- The top bar of the app says **Server connected**.
- In **Profile → Connectors**, your connector is online and lists Claude Code's and
  Codex's models (it learns them when `connector-run` starts).
- **Workflows** in project **reports** lists nine Workflows, among them "Ingest a report".

## 3. Your own API keys (optional, may be billed)

API routes (OpenAI, Anthropic, Gemini, KISSKI) go through GTA, which the connector
installs over SSH from `HisQu/GTA` the first time a key is checked (about 15 s with a warm
uv cache). The routes were built and tested against a local fake of an OpenAI-compatible
provider and the real, pinned GTA; **no real key was used**. To check one:

1. `just connector-key kisski` (or `openai`, `anthropic`, `gemini`). It asks for the key
   without showing it, asks the provider for its model listing (free), and stores the key
   in the Windows Credential Manager only if the provider accepts it:
   `kisski: ok, N model(s)`.
2. `just connector-status`: `kisski … ready, N model(s) listed by the provider, status ok`.
3. Restart `just connector-run`. Start a Thread with **No Workflow**, **Go live…**, choose
   the route and a model, **Put live**. Send two messages in the same Thread, each with
   `@agent`.
4. Open the second turn's details: its usage shows **cached input** tokens. The first turn
   shows none; OpenAI and Gemini cache only prompts above about 1,000 tokens.
5. To remove the key: `node connector/dist/cli/main.js keys remove kisski`.

## 4. Stop and clean up

1. Ctrl+C in the connector, web app and server windows.
2. `just connector-forget` (answer `y`) deletes this PC's connector key.
3. `just db-stop` stops the MongoDB container, if you use one. `just reset-local-data`
   empties the database and `.local/dmw/data/`; the configuration, the PDFs and the wheel
   stay.
4. Remove everything: `docker rm -f dmw-mongo`, `docker volume rm dmw-mongo-data`, then
   delete the folder.

## Hosting checklist

For DMW on a shared server, not a demo PC. Details: [frontend/README.md](../../../frontend/README.md)
(Serving) and [server/README.md](../../../server/README.md).

1. **Secrets.** `just configure-local docker` writes the setup token and the MongoDB
   passwords to `.local/dmw/compose.env` and `mongo.env`. Keep them outside the
   repository, readable by the deploy user only. Put the Resend key there too. Remove the
   setup token once the first administrator exists.
2. **API docs off.** Delete `DMW_SERVER__API_DOCUMENTATION=true` from `compose.env`
   (the default is off).
3. **TLS proxy** in front of `web` on `127.0.0.1:8080`: forward everything, WebSockets
   included, append the client to `X-Forwarded-For`, and send `X-Forwarded-Proto: https`
   (then `web` adds HSTS). Don't publish 8080 beyond loopback.
4. **Origins.** Set `DMW_THREADS__CONNECTOR_HUB__PUBLIC_ORIGIN` and
   `DMW_DATA__IDENTIFIERS__IRI_BASE` in `compose.yaml` to the public `https://` origin, and
   remove `DMW_ACCOUNTS__SESSION_COOKIE__SECURE`. Give DMW its own host name; set no
   cookie `Domain`.
5. **Client addresses.** Keep `trusted_proxy_addresses` at the `web` container's address,
   never `"*"`. If the subnet `172.28.71.0/24` clashes with another network, change it in
   `compose.yaml` and `set_real_ip_from` in `frontend/nginx.conf` together.
6. **MongoDB** stays without a host port and with its login (compose does both). Back up
   the volumes `mongo-data` and `server-data`.
7. **Before inviting anyone,** decide `self_registration`. Who may create projects, how
   many, whether a creator curates and the rules new projects start with are set in
   Administration → Installation; the configuration file only seeds them at the first
   start. Keep the tools row of the merge rules at "alone while the only member" or make it
   "never alone"; each project can change it in its settings.
8. **Isolate** the stack from other apps: its own compose network, no shared volumes.

## If something goes wrong

| Symptom | Cause and fix |
|---|---|
| `just annual-reports-prepare` says the connector settings have no profile `annual-reports` | The settings were written before MVP 2. Run `just configure-local` again (it keeps the token), then `just annual-reports-prepare`, and restart `just connector-run`. |
| `just annual-reports-prepare` reports a download that failed or a SHA-256 that differs | See "The PDFs" above. |
| **Go live…** shows "context_tokens unknown" and **Put live** is disabled | Claude Code and Codex do not report their context size, and DMW does not guess. Click **Assert context_tokens for this project…**, enter what the vendor documents (200,000 for Claude Code's models), name it, **Add to change set**, then approve and merge it under **Reviews**. Start a new Thread: it is bound to the new content version. Assert it for Codex too, in the same item. |
| **Go live…** shows "reasoning unknown" for Claude Code or Codex | The connector has not seen a session of the agent yet. Restart `just connector-run`; it opens one at start. |
| "Convert the report" fails with `workspace_access_denied` | The Thread's profile does not open the workspace. Under **Agent and connector…** choose `annual-reports`. |
| "Convert the report" fails installing `dmw-annual-reports` | The wheel is missing: `just annual-reports-prepare`, then restart `just connector-run`. |
| The converter says the PDF is not in the source list | Only the six pinned reports are accepted (by SHA-256). Another report needs a row in `tools/annual-reports/reports.toml`, reviewed. |
| A Thread waits and nothing happens | Look at the Thread's last entry: a problem entry says why (a capability, the connector offline). `just connector-run` must run. |
| Signing in works, but the next page is signed out | Open the app at exactly the address `just configure-local` printed (`127.0.0.1`, not `localhost`). |
| `just connector-pair` fails with an origin error | Pair with the app's address (5173), not the server's 8000. |

## Known limits of MVP 2

- **Multiple stacks on one host:** rerun `just configure-local` for an origin-specific session cookie name; custom configurations must set a unique `accounts.session_cookie.name` because cookies ignore ports.
- **API-key routes are fake-tested only.** OpenAI, Anthropic, Gemini and KISSKI ran
  against a local fake provider through the real GTA; checking them with a real key is
  yours (section 3).
- **Gemini CLI** was not installed on the build PC; `status` says what to install.
- **Context sizes of agents** are asserted once per project in a reviewed override (see
  the table above); DMW hardcodes no model facts.
- **SAP downloads** may break off (see "The PDFs"); the four other reports download.
- **Table-only chapters can have no candidates.** In Bayer 2025 `10.3`, the converter
  classifies the goodwill and other intangible figures as table headers. The prepared
  candidate step reads paragraphs and rows, so it returns an empty list; the isolated
  annotation prompt then has no source reference. Use a prose chapter such as `9.1`
  for the rehearsal. Selecting headers and handling empty candidates need a reviewed
  process/converter change.
- **A completed agent answer is not a successful Workflow result.** With empty
  candidates, Codex returned an explanation without the required annotations: its turn
  displayed "Completed", while the Thread correctly displayed "Failed". Look for the
  structured output before retrying; the UI does not explain this distinction there.
- **Chapter modelling still needs curator decisions.** On 2026-10-20, Codex's run on
  Bayer 2025 `9.1` produced 177 reviewed annotations in about five minutes, then proposed
  138 disclosures (39 figures) after more than ten minutes of modelling. The review
  reported 200 violations of the prepared shapes, including source-passage and
  date/year constraints. Resolving evidence-reference IRIs and the treatment of
  operational figures needs a reviewed model/process change, not a silent override.
  The two DSO/FieldView explanation links reached review too, with four source-passage
  violations; both proposals were sent back rather than merged.
- **Cross-year links need the comparison report already imported.** A Thread keeps
  its corpus version. With only Bayer 2025 imported, gathering can find same-year
  passages but leaves 2024 continuity unresolved; import 2024 before starting the
  Thread when you want to test those links.
- **The prepared assistant pauses the enclosing Workflow.** After `find.check`,
  `find.assistant` is a main step that runs only on request. Choose **Skip** on it
  to reach **Gather links** without running the optional assistant.
- **Annotation review confirms the current set with a comment.** The Thread has no
  inline annotation editor; corrections need a new agent submission.
- **Graph loading is briefly misleading.** A newly added step can show "Could not be
  read" until its definition finishes loading; wait for its title and ports. Binding
  through the inspector, saving, review, merge and starting the new version work.
- **Agent readiness does not prove the next turn can authenticate.** Claude Code
  advertised models but its live turn failed with an expired OAuth session on
  2026-10-20. Refresh its login outside DMW; the Codex live turn passed.
- **Passwords piped from PowerShell** (`"…" | just seed-annual-reports … --password-stdin`) arrive
  wrong; type the password when asked, or pipe from Git Bash.
- **Editing an existing skill** is done with the agent; a new skill has a form.
- **Real reports never leave the PC**: the PDFs and the converted text stay in `.local/`
  and the local database. Screenshots show short excerpts of public reports only.
