# Datamodel Workflow (DMW)

DMW is a platform for building data models and knowledge graphs from text corpora that need
expert reading. LLM agents draft annotations, terms, competency questions, shapes and
statements. People review the drafts and decide. The process is data as well: workflows,
prompts, tools and checks are versioned items, and they change through the same reviewed
change sets as the data model. Every accepted statement can be traced to its passage, to the
exact versions of the process that produced it and to the decisions that accepted it.

This repository holds the platform, its process ontology and the material to check both.
It is the redesign of DMW; the first version is kept on the branch
[`v1`](https://github.com/HisQu/datamodel-workflow/tree/v1).

## What is here

| Resource | Where | Licence |
|---|---|---|
| **DMW process ontology** (`dmwp`), release 2.0.0 | <https://w3id.org/hisqu/dmw/process>, as Turtle, JSON-LD, RDF/XML and HTML. The file in this tree, [dmw-process.ttl](server/src/dmw/content/process/graph/dmw-process.ttl), is the development version after that release. | CC BY 4.0 |
| **DMW terms vocabulary** (`dmwt`), release 1.1.0: the terms of the provenance graphs that DMW writes | <https://w3id.org/hisqu/dmw/terms>; in this tree [dmw-terms.ttl](server/src/dmw/kernel/dmw-terms.ttl) | CC BY 4.0 |
| **Platform** | [server/](server/README.md) (Python, FastAPI, MongoDB), [frontend/](frontend/README.md) (React, TypeScript), [connector/](connector/README.md) (runs agent turns on your own PC, with your own Claude Code or Codex login or your own API keys) | MIT |
| **Workflow library** | [server/seed/library/](server/seed/library/README.md): the workflows, step definitions, prompts, tools, skills and shapes that every project pins | CC BY 4.0 |
| **Demonstration project** | [server/seed/processes/](server/seed/processes/README.md): the fictional register of Valdoria with six workflows, loaded by `just seed-example-register` | CC BY 4.0 |
| **Reuse kit** | [docs/evaluation/reuse-example/](docs/evaluation/reuse-example/README.md): the ontology applied to records that DMW did not write, a fictional pipeline and a published Workflow Run RO-Crate. It needs Python, `rdflib` and `pySHACL`, and runs in about a minute. | CC BY 4.0 |
| **Audit kit** | [docs/evaluation/statement-audit/](docs/evaluation/statement-audit/README.md): the SPARQL queries that trace an accepted statement to its passage, versions and decisions, with their expected answers, and the [records of the audit on three vitae of the Repertorium Germanicum](docs/evaluation/statement-audit/README.md#the-audit-on-the-repertorium-germanicum-the-kit) (graphs, answers, the vitae): the ZIP [dmw-audit-kit-2.0.0.zip](docs/evaluation/statement-audit/rg-audit-kit/dmw-audit-kit-2.0.0.zip) and [how to read it](docs/evaluation/statement-audit/rg-audit-kit/README.md) | CC BY 4.0; the regest texts with the permission of the German Historical Institute in Rome |
| **Design** | [docs/](docs/README.md): requirements, architecture, component specifications and decision records | CC BY 4.0 |

To try the platform, start with [Try it out](#try-it-out). To reuse the ontology without the
platform, start with the [reuse kit](docs/evaluation/reuse-example/README.md). To check the
audit without the platform, download the
[audit kit](docs/evaluation/statement-audit/rg-audit-kit/dmw-audit-kit-2.0.0.zip) and follow
[its reading note](docs/evaluation/statement-audit/rg-audit-kit/README.md). To cite DMW, use
[CITATION.cff](CITATION.cff) ("Cite this repository" on GitHub).

Other folders: `server/seed/annual-reports/` is a second example project on public annual
reports ([details](server/seed/annual-reports/README.md)); `tools/` holds corpus converters
([RG](tools/rg/README.md), [annual reports](tools/annual-reports/README.md),
[any text corpus](tools/text-corpus/README.md)); `scripts/` and the `justfile` hold the setup
steps below as `just` recipes.

## Try it out

The shortest path from a fresh PC to the demonstration project and the annual-reports
example, on Path B (Docker Compose). Each line links to its step below. The recipes call the
two examples `mvp1` and `mvp2`, after the milestones they were built for. The times marked
"measured 10 Nov" come from a clean clone on a Linux host with Docker's build cache and uv's
download cache already filled. The others were measured on 26 October 2026 on a Windows 11
PC with a fast connection. A first download takes longer.

On a hosted DMW server you need none of this: sign in, and install the connector from the
app's **Connect this PC** page (account menu; Windows only, step 4).

| Step | What you do | Time |
|---|---|---|
| Tools | `winget install` Git, uv, Node.js LTS, just and Docker Desktop ([B1](#b1-install-the-tools)); start Docker Desktop; open a **new** PowerShell | 10–20 min, once |
| Code | `git clone https://github.com/HisQu/datamodel-workflow.git`, `cd datamodel-workflow`, `just check-prerequisites docker` ([B2](#b2-get-the-code-just-check-prerequisites-docker)) | 1 min |
| Start | `just configure-local docker`, then `just up` ([B4](#b4-write-the-local-configuration-just-configure-local-docker), [B5](#b5-start-the-containers-just-up)) | under 1 s and 28 s (measured 10 Nov, images cached); the first `up` builds the images and downloads MongoDB and mongot, a few minutes |
| Administrator | `just setup-token`, `just open`, **Sign in → Set up the first administrator** ([1](#1-create-the-first-administrator-just-setup-token-just-open)) | 1 min |
| Demonstration project | `just seed-example-register <your email>` ([2](#2-load-the-demonstration-project-just-seed-example-register)) | 8 s (measured 10 Nov); the first run also installs the server's Python packages |
| Annual reports | `just annual-reports-prepare`, `just seed-annual-reports <your email>` ([3](#3-load-the-annual-reports-example-just-annual-reports-prepare-just-seed-annual-reports)) | 15 s, plus about 60 MB of PDFs |
| Agents | `just install` ([B3](#b3-install-the-dependencies-just-install)), then `just connector-login claude-code` (or `codex`), `just connector-status`, `just connector-pair`, then `just connector-run` in a second PowerShell ([4](#4-pair-and-run-the-connector-just-connector-status-just-connector-pair-just-connector-run)) | 1–5 min for the install, 3–5 min for the rest, mostly the logins |
| See the demonstration project work | project **demo**: a Run of **Build the annotation guideline**, approve its tool once and the step runs by itself; then a Run without process schema and a message to the agent ([5](#5-start-a-first-run)) | 3 min; the agent turn about 1 min and under one cent on Haiku |
| See the annual-reports example work | project **reports**: a Run of **Ingest a report** for `annual-reports/bayer-2025-de.pdf`, approve the converter once, merge the import when its Run shows **Input** in the Runs sidebar ([walkthrough, part 1](docs/demo/mvp2/README.md#1-ingest-the-reports-5-before-1-live-10-min)) | 3 min; the conversion itself about 45 s |
| RG (HisQu members only) | clone RG_data (the repository `HisQu/RG_data` is private), regenerate its JSON, `just seed-rg <your email>` ([RG](#load-the-rg-project-just-seed-rg-just-seed-rg-full)) | 2 min for RG_data (850 MB), 5–10 min for the seed |

Each seed asks for the password of the administrator. Every tool version asks once on
your PC before it first runs there; that is on purpose (step 5).

**Without an agent**, the project **demo** holds six process schemas, the fictional register of
Valdoria as its corpus, and one merged change set, the seed's own. It has no Runs, no
extraction results and no datasets yet: those come from an agent running a process schema (from
**Agents** on).

**Path A** runs the server and the web app on your PC instead of in containers:
`just install`, `just configure-local`, `just db-start`, then `just server` and `just web` in
two more terminals ([A1](#a1-install-the-tools) to [A7](#a7-start-the-web-app-just-web)).

**ResearchSpace and source connections** cannot yet be set up from a fresh clone alone.
`just rs-up` starts the ResearchSpace stack, but signing in through DMW, the export target
and the generated pages still need the manual configuration in
[tools/researchspace-config/README.md](tools/researchspace-config/README.md).

## Set up

The steps below explain each line of [Try it out](#try-it-out).

There are two ways to run DMW on your PC. Both need the same few tools; Path B adds Docker.

- **Path A, no Docker.** The server and the web app run directly on your PC. MongoDB and
  MongoDB Search run in two containers if you have Docker; an installed MongoDB service
  serves light mode only. Best for working on the code.
- **Path B, Docker Compose.** The web app, the server, MongoDB and MongoDB Search run in
  containers. You install no database. Best for trying DMW out.

**Search and light mode.** DMW searches project content with MongoDB Search by default: its
search process, mongot, runs in a container beside MongoDB, which runs as a single-node
replica set for it ([content.md](docs/components/content.md), D-16). mongot runs on Java (its own bundled runtime, nothing
to install) and needs memory of its own: measured on 27 October 2026, about 0.25 GiB idle
and 0.45 GiB while searching 20,000 fictional documents; its container is capped at 1 GiB, so
plan 1 GiB of RAM for it. It is the one component that departs from DMW's preference for
native, memory-light dependencies. `--light` runs DMW without it
and searches with SQLite FTS5 instead: `just db-start --light` and `just server --light` on
Path A, `just up --light` on Path B. Light mode only sets the server's
`content.search_engine` to `sqlite_fts5` ([light-mode.env](light-mode.env)); without
`--light` the server keeps its default, `mongodb_search`.

Each step names its `just` recipe in brackets. A recipe only runs the commands the step
describes; `just` with no arguments lists them all. Commands are the same on Windows
(PowerShell), macOS and Linux unless a step says otherwise.

### Path A, no Docker

#### A1. Install the tools

| Tool | Why | Official page |
|---|---|---|
| Git | gets the code | <https://git-scm.com/downloads> |
| uv | runs Python 3.13 and the server's packages; installs Python itself | <https://docs.astral.sh/uv/getting-started/installation/> |
| Node.js 24 LTS (with npm) | the web app and the connector | <https://nodejs.org/en/download> |
| just | runs the recipes in this README | <https://just.systems/man/en/packages.html> |
| MongoDB Community Server 9.0 | the database, in light mode only; with Docker, step A5 runs it with MongoDB Search instead | <https://www.mongodb.com/docs/manual/administration/install-community/> |

**Windows** (PowerShell; `winget` comes with Windows 11):

```powershell
winget install --id Git.Git --exact
winget install --id astral-sh.uv --exact
winget install --id OpenJS.NodeJS.LTS --exact
winget install --id Casey.Just --exact
winget install --id MongoDB.Server --exact --version 9.0.4
```

MongoDB installs as the Windows service "MongoDB" and starts with Windows; it has no
MongoDB Search, so use it with `--light`. If you have Docker Desktop (step
[B1](#b1-install-the-tools)), skip MongoDB: step A5 starts it with MongoDB Search in
containers. Close the terminal and open a new one, so it finds the new programs.

**macOS** (with [Homebrew](https://brew.sh)):

```sh
brew install git uv node just
brew tap mongodb/brew
brew install mongodb-community
brew services start mongodb-community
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
`sudo systemctl start mongod`, and use it with `--light`. Or skip it: with Docker
installed, step A5 starts MongoDB with MongoDB Search in containers.

Step A2 checks that everything is there, once the code is on your PC: it shows each
tool's version and `ok`. On a fresh PC the first run of a recipe also lets uv
download Python 3.13; that is expected. You can check a single tool by hand with
`git --version`, `uv --version`, `node --version` (24 or newer), `just --version`.

**API-key routes only:** the connector calls model APIs through GTA, HisQu's MIT-licensed
provider layer (`https://github.com/HisQu/GTA`, [ADR-0020](docs/adr/0020-llm-api-access-through-gta.md)).
By default it installs over SSH (`git+ssh://git@github.com/HisQu/GTA.git`); `just check-prerequisites`
shows it as `GTA access`, or by hand:

```sh
git ls-remote git@github.com:HisQu/GTA.git
```

Without a GitHub SSH key, override `[gta] requirement` in `.local/dmw/connector.toml` to use
`git+https://github.com/HisQu/GTA.git@91174b24bb852709bb8df0482eb5a0e511e4affb`. Agents
(Claude Code, Codex) work without GTA.

#### A2. Get the code [`just check-prerequisites`]

```sh
git clone https://github.com/HisQu/datamodel-workflow.git
cd datamodel-workflow
```

Run every later command in this folder. Check the tools of step A1:

```sh
just check-prerequisites
```

#### A3. Install the dependencies [`just install`]

```sh
just install
```

This installs the server's Python packages (`uv sync`) and the npm packages of the web
app and the connector. The connector brings the Claude Code and Codex adapters, which take
several hundred MB. Gemini CLI is optional and installed separately. It takes about a
minute with warm download caches and a few minutes the first time. npm may warn that
`esbuild` has install scripts not covered by `allowScripts`; that warning is harmless.

#### A4. Write the local configuration [`just configure-local`]

```sh
just configure-local
```

This writes `.local/dmw/`, which Git ignores: the server's settings, the connector's
settings and a new random **setup token** for the first administrator. It names the files
it wrote and never prints a secret; `just setup-token` shows the token. Running it again
keeps the token. These files belong to exactly one
installation: two checkouts that share one `.local/dmw/` (through a link or a copy)
are one installation, with one database. Give each installation its own clone.

It uses the ports 5173 (web app), 8000 (server) and 27017 (MongoDB). If one is taken,
choose others once here, for example
`just web_port=5191 server_port=8091 mongo_port=27091 configure-local`. Every later
recipe uses them.

#### A5. Start MongoDB [`just db-start`]

```sh
just db-start
```

With Docker installed, it starts MongoDB in the container `dmw-mongo`, with its data in the
volume `dmw-mongo-data`, as a single-node replica set, and MongoDB Search's mongot beside it
in `dmw-mongo-mongot` (index in the volume `dmw-mongo-mongot-data`, at most 1 GiB of memory and two CPUs), on
the network `dmw-mongo-net`. mongot publishes no port and takes up to a minute to start.
A `dmw-mongo` from before MongoDB Search is replaced on the same data when it is stopped;
while it runs, the step says to run `just db-stop` first. `just db-start --light` starts no
mongot and stops a running one. If MongoDB already runs as the installed service, the step
only says so with `--light`; without it, it stops and points to `--light`, since mongot runs
only in Docker. `dmw-mongo` serves only the port it publishes; any other port gets
`dmw-mongo-<port>` and `dmw-mongo-<port>-data`, so two installations on one PC keep apart.
If `dmw-mongo` exists but its port cannot be read, the step stops and says how to check it.
The first start records the container and volume it chose in `.local/dmw/settings.env`
(`LOCAL_MONGO_CONTAINER`, `LOCAL_MONGO_VOLUME`, `LOCAL_MONGO_CONTAINER_PORT`), also when
the container already runs; every later `just db-start` and `just db-stop` uses those,
whatever other installations on the PC do. Before it starts or stops the container, it
checks that the container publishes this port and mounts that volume; a mismatch, or
an incomplete record, stops with what to check instead of touching another
installation's database.

#### A6. Start the server [`just server`]

In a new terminal, in the same folder:

```sh
just server
```

It is ready when it logs `Application startup complete`. Leave it running. In light mode
(step A5 with `--light`, or the installed MongoDB service), run `just server --light`.

A configuration written before MongoDB Search connects without `directConnection=true`;
`just db-start` says so. Run `just configure-local` once more: it keeps the setup token.

#### A7. Start the web app [`just web`]

In another terminal:

```sh
just web
```

The app is at <http://127.0.0.1:5173> (or your `web_port`). Continue with
[First steps](#first-steps).

### Path B, Docker Compose

#### B1. Install the tools

Install Git, uv, Node.js 24 and just as in [step A1](#a1-install-the-tools),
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

#### B2. Get the code [`just check-prerequisites docker`]

```sh
git clone https://github.com/HisQu/datamodel-workflow.git
cd datamodel-workflow
```

Run every later command in this folder. Check the tools of step B1:

```sh
just check-prerequisites docker
```

#### B3. Install the dependencies [`just install`]

```sh
just install
```

This installs the server's Python packages (`uv sync`) and the npm packages of the web
app and the connector. The connector brings the Claude Code and Codex adapters, which take
several hundred MB. Gemini CLI is optional and installed separately. It takes about a
minute with warm download caches and a few minutes the first time. npm may warn that
`esbuild` has install scripts not covered by `allowScripts`; that warning is harmless.
The containers do not need these packages, but loading the examples and the connector do.

#### B4. Write the local configuration [`just configure-local docker`]

```sh
just configure-local docker
```

Like step A4, but the app's address is <http://127.0.0.1:8080>, and the setup token goes to
`.local/dmw/compose.env`, which `compose.yaml` hands to the server container. It also
generates the MongoDB passwords and the replica set's key (`.local/dmw/mongo.env`, and
mongot's own password in `mongot.env`): the database needs a login and publishes no port.
They are never printed; keep the files when you run this step again. Running it again in an
installation from before MongoDB Search adds the new ones and keeps the rest.
If port 8080 is taken, choose another once here, for example
`just docker_port=8091 configure-local docker`; `just up` then publishes that one.

#### B5. Start the containers [`just up`]

```sh
just up
```

The first run builds the images, which takes a few minutes (under a minute when Docker
has the layers already). It returns when `web`, `server`, `mongo` and `mongot` are healthy
and `mongo-setup` has initiated the replica set and the users. The app is at
<http://127.0.0.1:8080> (or your `docker_port`). `just up --light` starts no mongot (and
stops a running one) and runs the server in light mode. `just down` stops them and keeps
the data. `docker compose logs -f server` shows the server's log.

## First steps

These are the same on both paths. Keep the server and web app (Path A) or the containers
(Path B) running.

The server answers as soon as it is up (`Application startup complete`, or `just up`
returning), but it installs the DMW library in the background after that, which takes
another few minutes on a first start. A project you create in the app gets its process
schemas, "Ingest text documents" among them, only once that is done. After signing in,
<http://127.0.0.1:5173/api/dmw-library> (Path B: port 8080) shows `"state": "installed"`
when it is; `failed` means the server's log says why, and its next start tries again. An
import form opened earlier waits and goes on by itself. The seeds below wait for it on
their own.

### 1. Create the first administrator [`just setup-token`, `just open`]

```sh
just setup-token
just open
```

The first prints the setup token, the second opens the app. Choose **Sign in**, then
**Set up the first administrator**. Paste the token, enter your email and name, and a
password of at least 12 characters twice. Use an invented address such as
`ada.curator@example.invalid` if the installation is only for trying out: no mail is
sent locally. The app follows your browser's language; switch between DE and EN in the
top bar.

This works once per database. Further people register on the sign-in page or are
invited.

### 2. Load the demonstration project [`just seed-example-register`]

```sh
just seed-example-register ada.curator@example.invalid
```

Use the email of step 1; it asks for the password. It creates the project **demo** with
the fictional register of Valdoria and the v1 workflow as six process schemas. It prints
`Items in items/: 41 added, 0 replaced, 0 already there`. Running it again changes nothing. Another project name goes second:
`just seed-example-register ada.curator@example.invalid my-project`. What is in it:
[server/seed/processes/README.md](server/seed/processes/README.md).

### 3. Load the annual-reports example [`just annual-reports-prepare`, `just seed-annual-reports`]

The annual-reports example works on six public annual reports (Bayer, Mercedes-Benz and SAP, 2024 and 2025). A
reviewed converter tool turns each PDF into chapters on your PC; the PDF never leaves it.

1. `just annual-reports-prepare` builds the converter's wheel into `.local/dmw/wheels/` and puts the
   six PDFs into the connector's workspace, `.local/dmw/workspace/annual-reports/`. The
   first run downloads about 60 MB; every PDF is checked against its pinned SHA-256.
2. `just seed-annual-reports ada.curator@example.invalid` creates the project **reports** with the
   starter: the processes, and the empty corpus "Annual reports" with you as its curator.
3. Pair and run the connector (step 4). `just configure-local` has already given it the
   permission profile `annual-reports`, which opens that workspace to reviewed tools and
   nothing else; the **Where it runs** dialog picks it for "Ingest a report".
4. Try it: [docs/demo/mvp2/README.md](docs/demo/mvp2/README.md).
5. Only if a live step fails: `just seed-annual-reports-prepared ada.curator@example.invalid` adds the
   prepared layer, which holds what the demo builds live (data model, glossary, process schemas).

What is in the example: [server/seed/annual-reports/README.md](server/seed/annual-reports/README.md).

### Bare install and separate project packages

Installation starts with one project, "DMW": the server installs the DMW library there at
every start, and every project pins it ([ADR-0037](docs/adr/0037-the-dmw-library-is-part-of-dmw.md)).
Load a project through its seed package and the HTTP loader. The optional examples above and RG
below are project imports. The [distribution boundary](docs/distribution.md) lists the
release contents, bare-package setup, loading commands and the proposed future DMW-data
repository. `just package-platform` builds the platform source package without project
seeds or tools; `just check-distribution` checks its manifest.

### Load the RG project [`just seed-rg`, `just seed-rg-full`]

The Repertorium Germanicum with v1's real artifacts: the demonstration project's processes bound to v1's label
list, guideline, abbreviations and ontology history, and eight recorded example Runs.

1. Clone RG_data into `../components/RG_data`, check out `fix/json-from-unified-xml`
   and regenerate its JSON as described in the [RG setup](docs/demo/rg/README.md#set-up).
   `HisQu/RG_data` is a private repository, so this step is for members of HisQu; the
   clone needs SSH access to it and takes about a minute (850 MB); the
   regeneration about 20 seconds. Set `RG_DATA_DIRECTORY` only if using another folder.
2. `just seed-rg ada.curator@example.invalid` creates the library and **RG**, with 360
   sampled entries including subjects needed by eight saved runs. Allow **5–10 minutes**
   (4.5 on a fast PC, 9–10 on a slower one); keep the server running throughout. If the seed
   stops halfway, a second run can stop at a replay that "fails checks": start again from
   [Reset to empty](#stop-reset-remove). `just seed-rg-full` loads all 72,696 entries and takes much longer.
   Add `--server <origin>` to set up another server.
3. Before recording new results, bind RG's project ID to its mapping file as shown in
   [distribution.md](docs/distribution.md#load-rg-separately); restart the server.
4. Walkthrough, times and costs: [docs/demo/rg/README.md](docs/demo/rg/README.md).

### 4. Pair and run the connector [`just connector-status`, `just connector-pair`, `just connector-run`]

The connector runs agent turns on your PC, with your own login or your own API keys. It
is part of this clone: `just install` installed it, and every `connector-*` recipe builds
it first. The generated configuration uses **dedicated profiles** for Claude Code and
Codex, folders of their own under `.local/dmw/connector-data/agent-profiles/`; your
ordinary CLI login is separate. Sign in once to each agent you want to use, with your
own subscription:

```sh
just connector-login claude-code
just connector-login codex
```

Each starts the agent's own login in its dedicated profile (Claude: a browser sign-in;
Codex: a device code, which you allow once in ChatGPT's security settings). In a remote
terminal, use the paste-code commands in
[step 6 of this setup record](docs/demo/2026-10-21/khaleesi-setup.md#6-log-in-to-the-dedicated-agent-profiles).
To use your existing Claude Code login instead, see [Providers](#providers). Then check:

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
shows the same key fingerprint, and choose **Approve pairing**. On a PC you reach
remotely, `just connector-pair --no-browser` only prints the page; open it in your own
browser. It pairs the same installation `just connector-run` uses.
Then, in a fourth terminal (Path A) or a second one (Path B):

```sh
just connector-run
```

Leave it running. The app's top bar shows "Server connected", and the **Where it runs** dialog
of a Run lists your connector as online. It also prints the address of its **tool approval
page**, which step 5 uses.

**The connector from the installer.** A server that offers one (a hosted DMW, Windows only)
needs no clone and none of the commands above. In the app, open **Connect this PC** in the
account menu and download the installer. Windows says "Windows protected your PC", because
the installer is not signed yet: choose **More info**, then **Run anyway**. The connector
asks to connect to the server; say yes and approve the pairing in the browser. Then sign in
to Claude Code or Codex, or add an API key, on the same page. A local install (this README)
offers no installer: it runs the connector from the clone.

**The connector on Linux or macOS, with one command.** A server whose release has Linux and
macOS packages (docs/connector-release.md, RE-7) shows them one line on the same page, to paste
into a terminal: `curl -fsSL https://dmw.example.org/connector/install.sh | sh`. It installs the
connector for you alone, without sudo, starts it at sign-in, pairs the PC (approve it in the
browser) and asks about Claude Code and Codex. Run it again to upgrade; add `-s -- --uninstall`
after `sh` to remove it all.

**The connector on another PC with a clone.** For a PC with no installer or package, or
a server that offers none. The member runs their own connector from their own clone: the
tools of step A1 without MongoDB (Node 24 or newer), step A2, `just install` and
`just configure-local`. `just install` also downloads a headless Chromium for the web app's
checks; the connector does not need it. Then sign in to an agent and pair and run against the app's address:

```sh
just connector-login codex
just connector-status
just origin=https://dmw.example.org connector-pair
just origin=https://dmw.example.org connector-run
```

`pair` saves the origin in `.local/dmw/connector.toml` itself. Without a browser on the PC,
add `--no-browser` to `connector-pair`: it prints the page to open elsewhere. The PC is
named `dmw-local`; rename it on the **Connect this PC** page. A recipe that talks to the
server needs the same `origin=`: `just origin=https://dmw.example.org connector-approve-tool`
and `connector-forget`.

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
route's status and how many models it lists. The **Connect this PC** page does the same
with **Add a key on** your PC, and needs no terminal.

DMW hardcodes nothing about models. What a provider does not report stays unknown. A model
is probed automatically, once, before its first turn with tools: one small request with a
test tool (the provider may bill it). GTA keeps the answer, so the model is not probed
again. Native tool calls are used where the probe saw one; otherwise GTA emulates them.

- `just connector-capabilities` lists every fact with its source;
- `just connector-probe <route> [model]` refreshes by hand: the route's model listing, or
  one model's probe;
- in the app, **Connect this PC** (account menu) shows each route's status and where its
  facts came from; the **Where it runs** dialog shows what DMW knows about the chosen LLM and
  offers to assert an unknown capability for the project in a reviewed change set (a
  `capability_overrides` item, [capabilities.md](docs/components/capabilities.md#as-built)).

A route whose key was refused or whose credit is used up is skipped: the Run's turns
run on its next allowed route (its fallback routes, which the **Where it runs** dialog lets you
add and order). A turn whose credit runs out mid-way fails and names that next route.

#### Check an API key route with your key

The API routes are tested against the real, pinned GTA and a local fake of an
OpenAI-compatible provider; no key was used to build them. To check one with your own key:

1. `just connector-key kisski` (or `openai`, `anthropic`, `gemini`): it prints
   `kisski: ok, N model(s)`, or `invalid_key` and does not store the key.
2. `just connector-status`: the route shows `ready, N model(s) listed by the provider,
   status ok` and the GTA version it runs.
3. With `just connector-run` running, start a Run without process schema, choose the agent and an LLM under
   **Runs with** (**Choose**), and send two messages in the same Run, so
   the second turn continues the first one's session.
4. Open the second turn's details: its tokens line shows **cached** tokens, the part of the
   prompt the provider read from its cache. A first turn shows none; OpenAI and Gemini
   cache only prompts above about 1,000 tokens, so a very short Run may show none.
5. Remove the key again with `node connector/dist/cli/main.js keys remove kisski`.

### 5. Start a first Run

In the app, choose the project **demo** in the top bar. Then **Runs → New run**, pick
**Build the annotation guideline**, **Start**. The Run goes live by
itself on the connector and agent you used last, or on your only ready one. If it says
**Choose where it runs…**, press it, choose your connector, **Connect**; if **Runs with**
says no LLM is chosen yet, **Choose** the Claude Code agent there.
The step runs a reviewed tool on your PC, with no model.

The first time, the step shows **Waiting for approval** and the Run **Approval**:
every tool version asks its PC's owner once before it runs there, and nobody can approve it
from the web app. The connector opens its approval page in your browser (or choose **Open
the approvals on** your PC in the step); check the author, runtime, dependencies and what it
reads, and choose **Approve**. The step runs by itself within seconds; there is nothing to
retry. It then proposes the guideline as a change set; its Run then shows **Input** in the
Runs sidebar. Without a browser, approve in a terminal with
`just connector-approve-tool` and type `y`. Each tool of the annual-reports example and RG asks the same way the
first time.

**A real agent turn.** **New run**, **Without process schema**, **Start**; under **Runs
with**, **Choose** the Claude Code agent and an LLM (Haiku is the cheapest), as above. Write
`Reply with one word: ready` and **Send**. Every message in the Run is a request to the
agent. The answer arrives in about a minute and shows its cost (under one cent on Haiku).

The full demo script: [docs/demo/2026-10-21/README.md](docs/demo/2026-10-21/README.md).

## Where the data lives

| What | Path A | Path B |
|---|---|---|
| Configuration and setup token | `.local/dmw/` | `.local/dmw/` |
| Database | the MongoDB service, or the volume named by `LOCAL_MONGO_VOLUME` in `.local/dmw/settings.env` | the volume `dmw-v2_mongo-data` |
| MongoDB Search's index | the volume `<LOCAL_MONGO_CONTAINER>-mongot-data` | the volume `dmw-v2_mongot-data` |
| Content (Git repositories), search indexes, knowledge store | `.local/dmw/data/` | the volume `dmw-v2_server-data` |
| Connector journal and logs | `.local/dmw/connector-data/` | `.local/dmw/connector-data/` |
| Annual-reports example: the reports' PDFs and the converter's wheel | `.local/dmw/workspace/`, `.local/dmw/wheels/` | the same |
| Connector key | the OS keychain (Windows Credential Manager, macOS Keychain, Secret Service) | the same |

`.local/` is ignored by Git. Nothing in it belongs in a commit.

**After a MongoDB upgrade.** [versions.toml](versions.toml) pins every tool and image version.
When it moves MongoDB on, `just db-start` (Path A) and `just up` (Path B) run the new image on
the same data. The data keeps the older feature compatibility version, so going back stays
possible. Once everything works, raise it in `mongosh`, as the root user on Path B:
`db.adminCommand({ setFeatureCompatibilityVersion: db.version().split(".").slice(0, 2).join("."), confirm: true })`.

## Stop, reset, remove

- **Stop:** Ctrl+C in each terminal. Path A: `just db-stop` stops the MongoDB and mongot
  containers. Path B: `just down`.
- **Reset to empty** [`just reset-local-data`]: stop the server and connector first. This
  drops the database `dmw`, deletes `.local/dmw/data/` and the connector's data (Path B:
  `docker compose down --volumes`). The configuration and the setup token stay. Start
  again, create the first administrator, load the examples and pair again.
- **Remove everything:** `just connector-forget` (deletes the connector key), then
  `docker rm -f <container>` and `docker volume rm <volume> <container>-mongot-data`, then
  `docker network rm <container>-net`, with the names of `LOCAL_MONGO_CONTAINER` and
  `LOCAL_MONGO_VOLUME` in `.local/dmw/settings.env` (Path A with a container; `just db-stop`
  first removes mongot), or `docker compose down --volumes --rmi local` (Path B), then
  delete the folder.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `just check-prerequisites` says a tool is missing right after installing it | The terminal still has the old `PATH`. Open a new terminal. |
| `npm` or `npx` in your own PowerShell says "running scripts is disabled" | Windows blocks `npm.ps1`. Recipes are not affected. For your own terminal: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. |
| A port is taken (`Port 5173 is already in use`, `address already in use`) | Choose other ports in step A4: `just web_port=5191 server_port=8091 mongo_port=27091 configure-local`, then restart the server and web app. Path B: `just docker_port=8091 configure-local docker`, then `just up`. |
| `npm` warns `allow-scripts ... esbuild` during `just install` | Harmless: the web app builds and runs without it. |
| Signing in works, but the next page is signed out again | The browser dropped the session cookie, which is `Secure` by default, on plain HTTP. `just configure-local` sets `secure = false` for local use; if you wrote your own configuration, set it ([server/README.md](server/README.md#local-development-over-plain-http)). |
| Signing into one stack signs another out on the same host | Run `just configure-local` again and restart: it assigns an origin-specific cookie name. Custom/hosted setups need a unique `accounts.session_cookie.name` per installation; cookies ignore ports ([accounts](docs/components/accounts.md#configuration)). |
| "Server connected" stays grey, Run pages do not update | The browser's address is not in `threads.live_updates.allowed_origins`. Open the app at exactly the address `just configure-local` printed (`127.0.0.1`, not `localhost`), or run `just configure-local` again after changing ports. |
| The server stops with `ServerSelectionTimeoutError` or `/api/health/ready` says not ready | MongoDB is not running. Run `just db-start`; with the Windows service, `Start-Service MongoDB` in an administrator PowerShell. If the error names the host `mongo:27017`, the configuration predates MongoDB Search: run `just configure-local` again. |
| Search fails, or `just db-start` says mongot did not report SERVING | mongot is not running beside MongoDB. Run `just db-start` again and read `docker logs dmw-mongo-mongot` while it starts; or use light mode (`just db-start --light`, `just server --light`). Path B: `docker compose logs mongot`, or `just up --light`. |
| The server stops with `Unknown environment variables: DMW_…` | A `DMW_` variable in your terminal names no setting. Remove it (`Remove-Item Env:DMW_…` or `unset DMW_…`). |
| "Set up the first administrator" says setup is closed | Path B without step B4, or the administrator exists already. Run `just configure-local docker` and `just up` again; or sign in. |
| `just connector-pair` fails with an origin error | Pair with the app's address (5173 or 8080), never the server's port 8000. Run `just configure-local` (or `just configure-local docker`) so the recipes use the right one. |
| `just connector-status` shows Claude Code not ready, or a turn says the agent is not logged in | The dedicated profile has no login yet. Run `just connector-login claude-code` (or `codex`), then restart `just connector-run`. |
| A step shows **Waiting for approval** | The tool version has not run on this PC before. Approve it on the connector's approval page (**Open the approvals on** your PC) or with `just connector-approve-tool`; the step then runs by itself ([step 5](#5-start-a-first-run)). |
| The approval page says the sign-in link was used or has expired | Each link works once. Choose **Sign in from this PC** on the page, or **Open the approvals on** your PC in the Run, for a new one. |
| **Start** is disabled | The form says why below it, such as "Start needs an LLM for its agent steps". Choose a Claude Code LLM under **Runs with**. |
| The connector says it is not paired, after a reset | The server forgot it. Run `just connector-pair` again. |
| `just annual-reports-prepare` says the connector settings have no profile `annual-reports` | They were written before the annual-reports example. Run `just configure-local` again (it keeps the setup token), then `just annual-reports-prepare`, and restart `just connector-run`. |
| `just annual-reports-prepare` fails with `No module named 'pdfplumber'` | `UV_NO_SYNC=1` is set in this terminal, so uv did not install the converter's packages. Run it in a terminal without it (`Remove-Item Env:UV_NO_SYNC`). |
| `just annual-reports-prepare` cannot download a report | The company's server refused it, or the file changed. [tools/annual-reports/README.md](tools/annual-reports/README.md) names each source; put the PDF into `.local/dmw/workspace/annual-reports/<report id>.pdf` by hand and run it again: the SHA-256 check decides. |
| **Ingest a report** asks for no agent | The first step waits for your answer: type the path, such as `annual-reports/bayer-2025-de.pdf`, **Answer**; then **Runs with** asks for the agent (**Choose**). |
| `just seed-rg` stops with a replay that "fails checks" | An earlier run stopped halfway, for example because the server stopped. Stop the server and connector, `just reset-local-data`, start again and seed again. |
| "Convert the report" fails with `workspace_access_denied` | The Run runs with a profile that does not open the workspace. In the **Where it runs** dialog (**Change** beside "Runs on"), choose the **Permission profile** `annual-reports`. |
| "Convert the report" fails installing `dmw-annual-reports` | The wheel is missing. Run `just annual-reports-prepare`, then restart `just connector-run`. |

## Check your changes [`just check`]

```sh
just check
```

Runs what CI runs: the server's lint, format, type, import-rule and test checks, the web
app's and the connector's checks, and the tests of `tools/`. `just check-server`,
`just check-web`, `just check-connector` and `just check-tools` run one part. The server's
MongoDB integration tests run only with `DMW_TEST_MONGO_URL` set to a disposable database
([server/README.md](server/README.md#test-and-check)). They refuse any MongoDB that
`scripts/mongo_search.py` didn't start for them.

`just gate` is the gate before a push. Cloud CI on GitHub does not run on push. Start it
only when someone needs it: `just ci-cloud` (or "Run workflow" on GitHub), or label a pull
request `ci`. After changing `.github/workflows`, run `just check-ci`.

## Corpora [`just rg-convert`, `just reports-convert`]

- `just rg-convert <folder with rg1.json … rg10.json>` converts v1's Repertorium Germanicum
  JSON into `.local/rg-import/`. Dry run and upload: [tools/rg/README.md](tools/rg/README.md).
- `just reports-convert` downloads the pinned annual reports and converts them into
  `.local/annual-reports/`. Details: [tools/annual-reports/README.md](tools/annual-reports/README.md).

## Your own text corpus [`just text-corpus-prepare`, `just seed-text-corpus`]

DMW is not tied to annual reports or the RG: any folder of TXT, Markdown, HTML, DOCX or
PDF files becomes a corpus, cut by segmentation rules kept as a reviewed artifact.

```sh
just text-corpus-prepare              # build the converter's wheel for the connector
just seed-text-corpus <your email>    # project "texts": empty corpus, "Ingest text documents", rules
```

Then, on **Documents**, choose **Import**, **Local** and your folder: it is uploaded, and
"Ingest text documents" converts it in an import Run. Walkthrough, rules for other structures
and the proof run on six plays: [docs/demo/mvp2/own-corpus.md](docs/demo/mvp2/own-corpus.md).
The converter: [tools/text-corpus/README.md](tools/text-corpus/README.md).

## Vector search [`just embedding-model-fetch`]

Vector search is process data, not app code: tool items that use the `embedding` package
(`HisQu/Embedding`, branch `dev`), with steps and process schemas around them, authored and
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
index revision in its result, and returns `item_refs`. The Run shows those as a ranked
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
  user with `readWrite` on the DMW database only; mongot, also without a host port, as its
  own user with the `searchCoordinator` role.
- **Projects stay apart.** A version reference from another project reads as not found,
  in the API and in the MCP tools. A corpus with documents is replaced directly only by
  its curator.
- **Headers.** The app sends a content policy, `nosniff`, no referrer and no framing; HSTS
  behind TLS. The API docs are off unless configured.

## Read further

- [docs/README.md](docs/README.md): requirements, architecture, component specs, decisions.
- [server/README.md](server/README.md): configuration, running behind TLS, mail, health checks.
- [frontend/README.md](frontend/README.md) and [connector/README.md](connector/README.md).
- [docs/demo/2026-10-21/](docs/demo/2026-10-21/README.md): the demonstration project's demo script and its runbook.
- [docs/demo/mvp2/](docs/demo/mvp2/README.md): the annual-reports walkthrough and its runbook.

Changes come as pull requests against `main`. Questions and bug reports go to the
[issue tracker](https://github.com/HisQu/datamodel-workflow/issues).

## Licence

- The code is under the MIT License ([LICENSE](LICENSE)).
- The DMW process ontology (`server/src/dmw/content/process/graph/dmw-process.ttl`), the DMW terms vocabulary
  (`server/src/dmw/kernel/dmw-terms.ttl`), DMW's own seed data in `server/seed/` and the documentation in `docs/`,
  the two evaluation kits included, are under Creative Commons Attribution 4.0 International
  ([LICENSE-CC-BY-4.0.txt](LICENSE-CC-BY-4.0.txt)).
- Not covered: `server/seed/rg/` holds texts of the Repertorium Germanicum and material derived from them. They
  are included with the permission of the German Historical Institute in Rome, which publishes the Repertorium
  Germanicum; the two licences above do not apply to them. Pinned components (`components/`) carry their own licences.
