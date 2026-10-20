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

## 1. Set up (about 25 minutes, most of it waiting)

All commands in PowerShell, in the folder of the clone. One window each for the server,
the web app and the connector.

| # | Command | What it does | Time |
|---|---|---|---|
| 1 | `winget install …` (README, A1), then a new terminal; `just check-prerequisites` | Git, uv, Node 24, just, MongoDB; also says whether your SSH key reaches `HisQu/GTA` (`GTA access ok`) | 10 min |
| 2 | `git clone --branch v2 https://github.com/HisQu/datamodel-workflow.git dmw-v2`; `cd dmw-v2`; `just install` | the code and its packages | 1.5 min (5 min without caches) |
| 3 | `just configure-local` | writes `.local/dmw/` with the setup token, every provider, the workspace and the profile `annual-reports` | 5 s |
| 4 | `just mvp2-prepare` | builds the converter's wheel and puts the six reports into the workspace, each checked against its SHA-256 | 5 s with the PDFs present; about 1 min to download 60 MB |
| 5 | `just db-start` | MongoDB (the service, or a container) | 5 s |
| 6 | `just server` (window 1), `just web` (window 2) | ready when the server logs `Application startup complete` | 10 s |
| 7 | `just setup-token`, `just open`: **Set up the first administrator** | your account | 1 min |
| 8 | `just seed-mvp2 <your email>` | project **reports**: the starter and the empty corpus "Annual reports". As the project's creator you curate every kind already, so it prints `Curator of: nothing new` | 15 s |
| 9 | `just connector-status` | every agent and API route, with its state and next step | 10 s |
| 10 | `just connector-pair`, then **Approve pairing** in the browser | pairs this PC | 1 min |
| 11 | `just connector-run` (window 3) | serves turns; at start it opens one session of each ready agent, without a prompt, to learn its models | 30 s |

Optional: `just seed-mvp1 <your email>` loads MVP 1's example as project **demo**.

**The PDFs.** `just mvp2-prepare` downloads from the addresses in
`tools/annual-reports/reports.toml`: Bayer 2025 from `reports.bayer.com`, Bayer 2024 and
Mercedes-Benz from the Bundestag lobby register (the companies' own servers refuse scripts),
SAP from `sap.com`. A download broken off is tried three times. If one still fails, save
the PDF by hand as `.local/dmw/workspace/annual-reports/<report id>.pdf` and run it again;
the SHA-256 check decides whether it is the right file. On 2026-10-20 `sap.com` closed
both SAP downloads after about 1 MB (`IncompleteRead`), from scripts and from curl; save
them from a browser, or leave SAP out: the walkthrough needs only Bayer 2025 live.

**Who can do what.** The project's creator curates every item kind and the corpus
(`creator_curates`, on by default), so you approve and merge your own change sets. People
you invite as contributors can propose and comment; approving and merging stays with
curators.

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

## If something goes wrong

| Symptom | Cause and fix |
|---|---|
| `just mvp2-prepare` says the connector settings have no profile `annual-reports` | The settings were written before MVP 2. Run `just configure-local` again (it keeps the token), then `just mvp2-prepare`, and restart `just connector-run`. |
| `just mvp2-prepare` reports a download that failed or a SHA-256 that differs | See "The PDFs" above. |
| **Go live…** shows "context_tokens unknown" and **Put live** is disabled | Claude Code and Codex do not report their context size, and DMW does not guess. Click **Assert context_tokens for this project…**, enter what the vendor documents (200,000 for Claude Code's models), name it, **Add to change set**, then approve and merge it under **Reviews**. Start a new Thread: it is bound to the new content version. Assert it for Codex too, in the same item. |
| **Go live…** shows "reasoning unknown" for Claude Code or Codex | The connector has not seen a session of the agent yet. Restart `just connector-run`; it opens one at start. |
| "Convert the report" fails with `workspace_access_denied` | The Thread's profile does not open the workspace. Under **Agent and connector…** choose `annual-reports`. |
| "Convert the report" fails installing `dmw-annual-reports` | The wheel is missing: `just mvp2-prepare`, then restart `just connector-run`. |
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
- **Annotation outputs in a Thread** ("12 annotations of …", the review step's input)
  still name the document by its ID; the change set in **Reviews** names it by its key.
- **SAP downloads** may break off (see "The PDFs"); the four other reports download.
- **Not clicked through by hand yet:** the graph editor, the glossary form and "Analyse a
  chapter" with an agent (walkthrough, last section). Their tests pass.
- **Passwords piped from PowerShell** (`"…" | just seed-mvp2 … --password-stdin`) arrive
  wrong; type the password when asked, or pipe from Git Bash.
- **Editing an existing skill** is done with the agent; a new skill has a form.
- **Real reports never leave the PC**: the PDFs and the converted text stay in `.local/`
  and the local database. Screenshots show short excerpts of public reports only.
