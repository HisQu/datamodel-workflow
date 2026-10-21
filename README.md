# Datamodel Workflow v2

DMW develops a datamodel alongside a document corpus, with domain experts in the loop.
It then applies the reviewed datamodel to extract data from many documents, with full
provenance. Teams model their own processes as data, and agents run them.

This branch (`v2`) is a clean-room redesign. The MVP is being built; the design is in
[docs/](docs/README.md).

| Folder | What it holds |
|---|---|
| [server/](server/README.md) | The Python backend: one FastAPI process on MongoDB |
| [frontend/](frontend/README.md) | The web app: React and TypeScript |
| [connector/](connector/README.md) | A command-line program on your PC that runs agent turns with your own Claude Code login or API keys |
| `server/seed/` | The fictional examples: [MVP 1](server/seed/processes/README.md) and [MVP 2](server/seed/annual-reports/README.md) |
| `tools/` | Corpus converters: [RG](tools/rg/README.md) and [annual reports](tools/annual-reports/README.md) |
| `scripts/`, `justfile` | The setup steps below, as `just` recipes |

## Set up

For a fresh Windows PC and the RG demo, follow the numbered
[Khaleesi setup](docs/demo/2026-10-21/khaleesi-setup.md), including dedicated agent
logins and owner-only tool approvals.

There are two ways to run DMW on your PC. Both need the same few tools; Path B adds Docker.

- **Path A, no Docker.** The server and the web app run directly on your PC. MongoDB runs
  as an installed service, or in one container if you have Docker anyway. Best for
  working on the code.
- **Path B, Docker Compose.** The web app, the server and MongoDB run in containers. You
  install no database. Best for trying DMW out.

Each step names its `just` recipe in brackets. A recipe only runs the commands the step
describes; `just` with no arguments lists them all. Commands are the same on Windows
(PowerShell), macOS and Linux unless a step says otherwise.

### Path A, no Docker

#### A1. Install the tools [`just check-prerequisites`]

| Tool | Why | Official page |
|---|---|---|
| Git | gets the code | <https://git-scm.com/downloads> |
| uv | runs Python 3.13 and the server's packages; installs Python itself | <https://docs.astral.sh/uv/getting-started/installation/> |
| Node.js 24 LTS (with npm) | the web app and the connector | <https://nodejs.org/en/download> |
| just | runs the recipes in this README | <https://just.systems/man/en/packages.html> |
| MongoDB Community Server 8.0 | the database | <https://www.mongodb.com/docs/manual/administration/install-community/> |

**Windows** (PowerShell; `winget` comes with Windows 11):

```powershell
winget install --id Git.Git --exact
winget install --id astral-sh.uv --exact
winget install --id OpenJS.NodeJS.LTS --exact
winget install --id Casey.Just --exact
winget install --id MongoDB.Server --exact --version 8.0.23
```

MongoDB installs as the Windows service "MongoDB" and starts with Windows. Close the
terminal and open a new one, so it finds the new programs.

**macOS** (with [Homebrew](https://brew.sh)):

```sh
brew install git uv node just
brew tap mongodb/brew
brew install mongodb-community@8.0
brew services start mongodb-community@8.0
```

**Linux** (Debian or Ubuntu):

```sh
sudo apt install git curl
curl -LsSf https://astral.sh/uv/install.sh | sh          # uv; open a new terminal after it
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
nvm install 24                                            # Node.js 24, in a new terminal
uv tool install rust-just                                 # just, from its official PyPI package
```

For MongoDB on Linux, follow the official guide for your distribution
([Ubuntu](https://www.mongodb.com/docs/manual/tutorial/install-mongodb-on-ubuntu/),
[Debian](https://www.mongodb.com/docs/manual/tutorial/install-mongodb-on-debian/)), then
`sudo systemctl start mongod`. Or skip it: with Docker installed, step A5 starts MongoDB
in a container.

Check that everything is there:

```sh
just check-prerequisites
```

Each tool shows its version and `ok`. On a fresh PC the first run of a recipe also lets uv
download Python 3.13; that is expected. You can check a single tool by hand with
`git --version`, `uv --version`, `node --version` (24 or newer), `just --version`.

**API-key routes only:** the connector calls model APIs through GTA, HisQu's provider
layer, which lives in a private GitHub repository ([ADR-0020](docs/adr/0020-llm-api-access-through-gta.md)).
Installing it needs your GitHub account's SSH access to `HisQu/GTA`. `just check-prerequisites`
shows it as `GTA access`; by hand:

```sh
git ls-remote git@github.com:HisQu/GTA.git
```

It prints a list of commits when your SSH key has access. Agents (Claude Code, Codex) work
without it.

#### A2. Get the code

The repository is private. You need access to the HisQu organisation on GitHub; Git
asks you to sign in in the browser the first time.

```sh
git clone --branch v2 https://github.com/HisQu/datamodel-workflow.git dmw-v2
cd dmw-v2
```

Run every later command in this folder.

#### A3. Install the dependencies [`just install`]

```sh
just install
```

This installs the server's Python packages (`uv sync`) and the npm packages of the web
app and the connector. The connector brings the Claude Code and Codex adapters, which take
several hundred MB. Gemini CLI is optional and installed separately.

#### A4. Write the local configuration [`just configure-local`]

```sh
just configure-local
```

This writes `.local/dmw/`, which Git ignores: the server's settings, the connector's
settings and a new random **setup token** for the first administrator. It prints the
token. Running it again keeps the token.

It uses the ports 5173 (web app), 8000 (server) and 27017 (MongoDB). If one is taken,
choose others once here, for example
`just web_port=5191 server_port=8091 mongo_port=27091 configure-local`. Every later
recipe uses them.

#### A5. Start MongoDB [`just db-start`]

```sh
just db-start
```

If MongoDB already runs (the installed service), this only says so. Otherwise, if Docker
is installed, it starts MongoDB in the container `dmw-mongo`, with its data in the volume
`dmw-mongo-data`. `just db-stop` stops that container.

#### A6. Start the server [`just server`]

In a new terminal, in the same folder:

```sh
just server
```

It is ready when it logs `Application startup complete`. Leave it running.

#### A7. Start the web app [`just web`]

In another terminal:

```sh
just web
```

The app is at <http://127.0.0.1:5173> (or your `web_port`). Continue with
[First steps](#first-steps).

### Path B, Docker Compose

#### B1. Install the tools [`just check-prerequisites docker`]

Install Git, uv, Node.js 24 and just as in [step A1](#a1-install-the-tools-just-check-prerequisites),
without MongoDB. They load the examples and run the connector on your PC. Then install
Docker:

**Windows.** Docker Desktop needs WSL 2 (the Windows Subsystem for Linux). In a
PowerShell window opened with "Run as administrator":

```powershell
wsl --install
```

Restart Windows when it asks. Microsoft's guide: <https://learn.microsoft.com/windows/wsl/install>.
Then install Docker Desktop (guide:
<https://docs.docker.com/desktop/setup/install/windows-install/>):

```powershell
winget install --id Docker.DockerDesktop --exact
```

Start Docker Desktop once from the Start menu and accept its terms. It must be running
whenever you use DMW this way; the whale icon in the taskbar shows it.

**macOS.** Install Docker Desktop (guide:
<https://docs.docker.com/desktop/setup/install/mac-install/>) and start it once:

```sh
brew install --cask docker-desktop
```

**Linux.** Install Docker Engine for your distribution
(<https://docs.docker.com/engine/install/>), then let your user run it and log in again:

```sh
sudo usermod -aG docker $USER
```

Check:

```sh
just check-prerequisites docker
```

#### B2. Get the code

As in [step A2](#a2-get-the-code).

#### B3. Install the dependencies [`just install`]

As in [step A3](#a3-install-the-dependencies-just-install). The containers do not need
them, but loading the examples and the connector do.

#### B4. Write the local configuration [`just configure-local docker`]

```sh
just configure-local docker
```

Like step A4, but the app's address is <http://127.0.0.1:8080>, and the setup token goes to
`.local/dmw/compose.env`, which `compose.yaml` hands to the server container. It also
generates the MongoDB passwords (`.local/dmw/mongo.env`): the database needs a login and
publishes no port. They are never printed; keep the files when you run this step again.

#### B5. Start the containers [`just up`]

```sh
just up
```

The first run builds the images, which takes a few minutes. It returns when all three
containers are healthy. The app is at <http://127.0.0.1:8080>. `just down` stops them and
keeps the data. `docker compose logs -f server` shows the server's log.

## First steps

These are the same on both paths. Keep the server and web app (Path A) or the containers
(Path B) running.

### 1. Create the first administrator [`just setup-token`, `just open`]

```sh
just setup-token
just open
```

The first prints the setup token, the second opens the app. On the sign-in page choose
**Set up the first administrator**. Paste the token, enter your email and name, and a
password of at least 12 characters twice. Use an invented address such as
`ada.curator@example.invalid` if the installation is only for trying out: no mail is
sent locally. The app follows your browser's language; switch between DE and EN in the
top bar.

This works once per database. Further people register on the sign-in page or are
invited.

### 2. Load the MVP 1 example [`just seed-mvp1`]

```sh
just seed-mvp1 ada.curator@example.invalid
```

Use the email of step 1; it asks for the password. It creates the project **demo** with
the fictional register of Valdoria and the v1 workflow as six Workflows. It prints
`Items in items/: 41 added, 0 replaced, 0 already there`. Running it again changes nothing. Another project name goes second:
`just seed-mvp1 ada.curator@example.invalid my-project`. What is in it:
[server/seed/processes/README.md](server/seed/processes/README.md).

### 3. Load the MVP 2 example [`just mvp2-prepare`, `just seed-mvp2`]

MVP 2 works on six public annual reports (Bayer, Mercedes-Benz and SAP, 2024 and 2025). A
reviewed converter tool turns each PDF into chapters on your PC; the PDF never leaves it.

1. `just mvp2-prepare` builds the converter's wheel into `.local/dmw/wheels/` and puts the
   six PDFs into the connector's workspace, `.local/dmw/workspace/annual-reports/`. The
   first run downloads about 60 MB; every PDF is checked against its pinned SHA-256.
2. `just seed-mvp2 ada.curator@example.invalid` creates the project **reports** with the
   starter: the processes, and the empty corpus "Annual reports" with you as its curator.
3. Pair and run the connector (step 4). `just configure-local` has already given it the
   permission profile `annual-reports`, which opens that workspace to reviewed tools and
   nothing else; **Go live…** picks it for "Ingest a report".
4. Try it: [docs/demo/mvp2/README.md](docs/demo/mvp2/README.md).
5. Only if a live step fails: `just seed-mvp2-prepared ada.curator@example.invalid` adds the
   prepared layer, which holds what the demo builds live (model, glossary, Workflows).

What is in the example: [server/seed/annual-reports/README.md](server/seed/annual-reports/README.md).

### Bare install and separate project packages

Installation starts with no projects. The DMW standard library ships as loadable data;
load it explicitly with `just seed-library ada.curator@example.invalid`, then load a
project through its seed package and the HTTP loader. The optional examples above and RG
below are project imports. The [distribution boundary](docs/distribution.md) lists the
release contents, bare-package setup, loading commands and the proposed future DMW-data
repository. `just package-platform` builds the platform source package without project
seeds or tools; `just check-distribution` checks its manifest.

### Load the RG project [`just seed-rg`, `just seed-rg-full`]

The Repertorium Germanicum with v1's real artifacts: MVP 1's processes bound to v1's label
list, guideline, abbreviations and ontology history, and eight recorded example Threads.

1. Clone RG_data into `../components/RG_data`, check out `fix/json-from-unified-xml`
   and regenerate its JSON as described in the [RG setup](docs/demo/rg/README.md#set-up).
   Set `RG_DATA_DIRECTORY` only if using another folder.
2. `just seed-rg ada.curator@example.invalid` creates the library and **RG**, with 360
   sampled entries including subjects needed by eight saved runs. Allow **9–10 minutes** on
   Khaleesi. `just seed-rg-full` loads all 72,696 entries and takes much longer.
   Add `--server <origin>` to set up another server.
3. Before recording new results, bind RG's project ID to its mapping file as shown in
   [distribution.md](docs/distribution.md#load-rg-separately); restart the server.
4. Walkthrough, times and costs: [docs/demo/rg/README.md](docs/demo/rg/README.md).

### 4. Pair and run the connector [`just connector-status`, `just connector-pair`, `just connector-run`]

The connector runs agent turns on your PC, with your own login or your own API keys.
The generated configuration uses **dedicated profiles** for Claude Code and Codex;
your ordinary CLI login is separate. Follow the [dedicated login commands](docs/demo/2026-10-21/khaleesi-setup.md#6-log-in-to-the-dedicated-agent-profiles)
once (Claude's paste-code login and Codex's device code), then check:

```sh
just connector-status
```

It lists every agent and API route of [Providers](#providers) as `ready`, `not installed`,
`not logged in` or `missing key`, each with the next step. At least one must be `ready`.
This initializes adapters only; a real turn confirms the login works.
Then pair this PC with the app:

```sh
just connector-pair
```

It prints a code and opens a page in the app. Sign in if asked, check that the page
shows the same key fingerprint, and choose **Approve pairing**. Then, in a third
terminal (Path A) or the second (Path B):

```sh
just connector-run
```

Leave it running. The app's top bar shows "Server connected", and **Go live…** in a Thread
lists your connector as online.

#### Providers

Agents receive an allow-listed environment. Each `[agents.<name>]` entry can add
non-secret `env = { NAME = "value" }` values or `env_passthrough = ["NAME"]` from the
connector's own environment. Missing passthrough names are omitted; explicit values
win. Dedicated profiles still use their isolated configuration folder. Credential
names (including API keys, tokens, secrets and `ANTHROPIC_*`) are refused with a
configuration error; the connector never forwards the parent session's API key.

For a Claude Code login in another folder, set
`env = { CLAUDE_CONFIG_DIR = "C:/Users/your-name/.claude-balanced" }` under
`[agents.claude-code]` with `profile = "user"`. This points Claude Code at its own login;
DMW does not read the login files. For local setup, use
`just configure-local native "C:/Users/your-name/.claude-balanced"`, or
`uv run --no-project --python 3.13 scripts/local_setup.py configure-local --claude-config-dir "C:/Users/your-name/.claude-balanced"`.
This option has no shared default and is preserved when local setup runs again.

`just configure-local` writes every provider in scope into `.local/dmw/connector.toml`
([connector/README.md](connector/README.md)); none is commented out. A provider without
its login or key is simply not ready, and nothing contacts it.

| Name in the settings | What it is | How turns run | Where DMW learns what each model can do |
|---|---|---|---|
| `claude-code` | Claude Code, your subscription | ACP (adapter in the connector) | the agent's `initialize` and session options |
| `codex` | Codex, your subscription | ACP (adapter in the connector) | the agent's `initialize` and session options |
| `gemini-cli` | Gemini CLI, if installed (`npm install -g @google/gemini-cli`) | ACP (`gemini --experimental-acp`) | the agent's `initialize` and session options |
| `openai` | OpenAI API, key `openai` | GTA: Responses API | GTA: the model listing (model IDs only) |
| `anthropic` | Anthropic API, key `anthropic` | GTA: Messages API | GTA: the model listing (limits, thinking) |
| `gemini` | Gemini API, key `gemini` | GTA: native `generateContent` | GTA: the model listing (limits, thinking) |
| `kisski` | KISSKI / GWDG Academic Cloud, key `kisski` | GTA: chat completions | GTA: the model listing (model IDs only) |

API-key routes go through GTA, which the connector installs once from the pinned commit
(`[gta]` in the settings; it takes a minute the first time) and runs beside itself. GTA
calls each provider's newest native API with its prompt caching, streams, retries, and
reports usage and each route's status: `ok`, `invalid_key`, `insufficient_credits`,
`rate_limited` or `unavailable`.

API keys go into the OS keychain, never into a file. `just connector-key openai` asks for
the key without showing it, checks it with the provider through GTA (the model listing,
which costs nothing), and stores it only if the provider accepts it. It prints each
route's status and how many models it lists.

DMW hardcodes nothing about models. What a provider does not report stays unknown. A model
is probed automatically, once, before its first turn with tools: one small request with a
test tool (the provider may bill it). GTA keeps the answer, so the model is not probed
again. Native tool calls are used where the probe saw one; otherwise GTA emulates them.

- `just connector-capabilities` lists every fact with its source;
- `just connector-probe <route> [model]` refreshes by hand: the route's model listing, or
  one model's probe;
- in the app, **Profile → Connectors** shows each route's status and where its facts came
  from; **Go live…** shows what DMW knows about the chosen model and offers to assert an
  unknown capability for the project in a reviewed change set (a `capability_overrides`
  item, [capabilities.md](docs/components/capabilities.md#as-built)).

A route whose key was refused or whose credit is used up is skipped: the Thread's turns
run on its next allowed route (its fallback routes, which **Go live…** lets you add and
order). A turn whose credit runs out mid-way fails and names that next route.

#### Check an API key route with your key

The API routes are tested against the real, pinned GTA and a local fake of an
OpenAI-compatible provider; no key was used to build them. To check one with your own key:

1. `just connector-key kisski` (or `openai`, `anthropic`, `gemini`): it prints
   `kisski: ok, N model(s)`, or `invalid_key` and does not store the key.
2. `just connector-status`: the route shows `ready, N model(s) listed by the provider,
   status ok` and the GTA version it runs.
3. With `just connector-run` running, start a Thread, choose the route and a model under
   **Go live…**, and send two messages in the same Thread, so the second turn continues
   the first one's session.
4. Open the second turn's details: its usage shows **cached input** tokens, the part of the
   prompt the provider read from its cache. A first turn shows none; OpenAI and Gemini
   cache only prompts above about 1,000 tokens, so a very short Thread may show none.
5. Remove the key again with `node connector/dist/cli/main.js keys remove kisski`.

### 5. Run a first Thread

In the app, choose the project **demo**. Then **Threads → New Thread**, pick **Build the
annotation guideline**, give it a title, **Start**, then **Go live…**, choose your
connector and **Claude Agent (claude-code)**, **Put live**. A reviewed tool runs on your
PC within a second, with no model, and proposes the guideline as a change set. The full
demo script: [docs/demo/2026-10-21/README.md](docs/demo/2026-10-21/README.md).

## Where the data lives

| What | Path A | Path B |
|---|---|---|
| Configuration and setup token | `.local/dmw/` | `.local/dmw/` |
| Database | the MongoDB service, or the volume `dmw-mongo-data` | the volume `dmw-v2_mongo-data` |
| Content (Git repositories), search indexes, knowledge store | `.local/dmw/data/` | the volume `dmw-v2_server-data` |
| Connector journal and logs | `.local/dmw/connector-data/` | `.local/dmw/connector-data/` |
| MVP 2: the reports' PDFs and the converter's wheel | `.local/dmw/workspace/`, `.local/dmw/wheels/` | the same |
| Connector key | the OS keychain (Windows Credential Manager, macOS Keychain, Secret Service) | the same |

`.local/` is ignored by Git. Nothing in it belongs in a commit.

## Stop, reset, remove

- **Stop:** Ctrl+C in each terminal. Path A: `just db-stop` stops the MongoDB container.
  Path B: `just down`.
- **Reset to empty** [`just reset-local-data`]: stop the server and connector first. This
  drops the database `dmw`, deletes `.local/dmw/data/` and the connector's data (Path B:
  `docker compose down --volumes`). The configuration and the setup token stay. Start
  again, create the first administrator, load the examples and pair again.
- **Remove everything:** `just connector-forget` (deletes the connector key), then
  `docker rm -f dmw-mongo` and `docker volume rm dmw-mongo-data` (Path A with a
  container) or `docker compose down --volumes --rmi local` (Path B), then delete the
  folder.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `just check-prerequisites` says a tool is missing right after installing it | The terminal still has the old `PATH`. Open a new terminal. |
| `npm` or `npx` in your own PowerShell says "running scripts is disabled" | Windows blocks `npm.ps1`. Recipes are not affected. For your own terminal: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. |
| A port is taken (`Port 5173 is already in use`, `address already in use`) | Choose other ports in step A4: `just web_port=5191 server_port=8091 mongo_port=27091 configure-local`, then restart the server and web app. Path B uses 8080; stop whatever uses it. |
| Signing in works, but the next page is signed out again | The browser dropped the session cookie, which is `Secure` by default, on plain HTTP. `just configure-local` sets `secure = false` for local use; if you wrote your own configuration, set it ([server/README.md](server/README.md#local-development-over-plain-http)). |
| Signing into one stack signs another out on the same host | Run `just configure-local` again and restart: it assigns an origin-specific cookie name. Custom/hosted setups need a unique `accounts.session_cookie.name` per installation; cookies ignore ports ([accounts](docs/components/accounts.md#configuration)). |
| "Server connected" stays grey, Thread pages do not update | The browser's address is not in `threads.live_updates.allowed_origins`. Open the app at exactly the address `just configure-local` printed (`127.0.0.1`, not `localhost`), or run `just configure-local` again after changing ports. |
| The server stops with `ServerSelectionTimeoutError` or `/api/health/ready` says not ready | MongoDB is not running. Run `just db-start`; with the Windows service, `Start-Service MongoDB` in an administrator PowerShell. |
| The server stops with `Unknown environment variables: DMW_…` | A `DMW_` variable in your terminal names no setting. Remove it (`Remove-Item Env:DMW_…` or `unset DMW_…`). |
| "Set up the first administrator" says setup is closed | Path B without step B4, or the administrator exists already. Run `just configure-local docker` and `just up` again; or sign in. |
| `just connector-pair` fails with an origin error | Pair with the app's address (5173 or 8080), never the server's port 8000. Run `just configure-local` (or `just configure-local docker`) so the recipes use the right one. |
| `just connector-status` shows Claude Code not ready | Claude Code is not installed or not logged in. Run `claude` once and log in. |
| **Put live** is disabled with "text unknown" | The chosen agent is not in the server's model list. Use Claude Code. |
| The connector says it is not paired, after a reset | The server forgot it. Run `just connector-pair` again. |
| `just mvp2-prepare` says the connector settings have no profile `annual-reports` | They were written before MVP 2. Run `just configure-local` again (it keeps the setup token), then `just mvp2-prepare`, and restart `just connector-run`. |
| `just mvp2-prepare` cannot download a report | The company's server refused it, or the file changed. [tools/annual-reports/README.md](tools/annual-reports/README.md) names each source; put the PDF into `.local/dmw/workspace/annual-reports/<report id>.pdf` by hand and run it again: the SHA-256 check decides. |
| "Convert the report" fails with `workspace_access_denied` | The Thread runs with a profile that does not open the workspace. Under **Go live…** choose `annual-reports`. |
| "Convert the report" fails installing `dmw-annual-reports` | The wheel is missing. Run `just mvp2-prepare`, then restart `just connector-run`. |

## Check your changes [`just check`]

```sh
just check
```

Runs what CI runs: the server's lint, format, type, import-rule and test checks, the web
app's and the connector's checks, and the tests of `tools/`. `just check-server`,
`just check-web`, `just check-connector` and `just check-tools` run one part. The server's
MongoDB integration tests run only with `DMW_TEST_MONGO_URL` set to a disposable database
([server/README.md](server/README.md#test-and-check)).

`just check` is the gate. Cloud CI on GitHub does not run on push. Start it only when
someone needs it: `just ci-cloud` (or "Run workflow" on GitHub), or label a pull request
`ci`. After changing `.github/workflows`, run `just check-ci`.

## Corpora [`just rg-convert`, `just reports-convert`]

- `just rg-convert <folder with rg1.json … rg10.json>` converts v1's Repertorium Germanicum
  JSON into `.local/rg-import/`. Dry run and upload: [tools/rg/README.md](tools/rg/README.md).
- `just reports-convert` downloads the pinned annual reports and converts them into
  `.local/annual-reports/`. Details: [tools/annual-reports/README.md](tools/annual-reports/README.md).

## Your own text corpus [`just text-corpus-prepare`, `just seed-text-corpus`]

DMW is not tied to annual reports or the RG: any folder of TXT, Markdown, HTML, DOCX or
PDF files becomes a corpus, cut by segmentation rules kept as a reviewed artifact.

```sh
just text-corpus-prepare <folder>     # build the converter's wheel, copy the folder into the workspace
just seed-text-corpus <your email>    # project "texts": empty corpus, "Ingest text documents", rules
```

Then run "Ingest text documents" in the web app. Walkthrough, rules for other structures
and the proof run on six plays: [docs/demo/mvp2/own-corpus.md](docs/demo/mvp2/own-corpus.md).
The converter: [tools/text-corpus/README.md](tools/text-corpus/README.md).

## Vector search [`just embedding-model-fetch`]

Vector search is process data, not app code: tool items that use the `embedding` package
(`HisQu/Embedding`, branch `dev`), with steps and Workflows around them, authored and
reviewed in a project ([docs/components/vector-search.md](docs/components/vector-search.md)).
A tool run has no network, so fetch the model once:

```sh
just embedding-model-fetch                      # the package's default model
just embedding-model-fetch <org/model> <commit> # another model, or an exact commit
```

It goes into the connector's model folder (`.local/dmw/connector-data/models/`). A tool step
uses it like this: the tool pins `embedding` by version in its script block (installed
from a pre-built wheel, not from Git), reads the model's ID and revision from a bound
settings artifact, loads it from `model_folder()`, keeps its index in
`derived_data(<manifest digest>)` so later turns reuse it, records that digest and the
index revision in its result, and returns `item_refs`. The Thread shows those as a ranked
list with scores, snippets and links to the sources.

## Export processes as a seed [`dmw-seed-export`]

Processes authored in a project become a seed another project loads with
`dmw-seed-processes`, byte for byte, with where each version came from in
`provenance.json`:

```sh
cd server
uv run dmw-seed-export --project <name> --email <you> --items with-dependencies:<workflow item id> --to seed/<folder>
```

`--items` takes `all`, `kind:<kind>`, `id:<item id>` or `with-dependencies:<item id>`, joined
by commas; `--version <commit>` exports an older model version.

## Security

What a hosted DMW relies on (security review of 2026-10-20). The hosting checklist is in
[docs/demo/mvp2/RUNBOOK.md](docs/demo/mvp2/RUNBOOK.md#hosting-checklist).

- **Reviewed tools only, with four eyes.** Tools run on members' PCs. In a project with
  more than one member, a change to a tool needs a curator other than its author
  ([reviews.md R-2](docs/components/reviews.md)).
- **Logins back off** per email and per client address, and mail requests are throttled
  ([accounts.md](docs/components/accounts.md)). The client address comes only from the
  proxy DMW trusts.
- **MongoDB** in compose has a login and no host port. The server connects as its own
  user with `readWrite` on the DMW database only.
- **Projects stay apart.** A version reference from another project reads as not found,
  in the API and in the MCP tools. A corpus with documents is replaced directly only by
  its curator.
- **Headers.** The app sends a content policy, `nosniff`, no referrer and no framing; HSTS
  behind TLS. The API docs are off unless configured.

## Read further

- [docs/README.md](docs/README.md): requirements, architecture, component specs, decisions.
- [server/README.md](server/README.md): configuration, running behind TLS, mail, health checks.
- [frontend/README.md](frontend/README.md) and [connector/README.md](connector/README.md).
- [docs/demo/2026-10-21/](docs/demo/2026-10-21/README.md): the MVP 1 demo script and its runbook.
- [docs/demo/mvp2/](docs/demo/mvp2/README.md): the MVP 2 walkthrough (annual reports) and its runbook.

Feature work happens on `v2/<feature>` branches merged into `v2` by pull request.
