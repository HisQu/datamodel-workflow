# Khaleesi: fresh Windows setup for RG

This is the record of the RG rehearsal on 21 October. For a new setup, follow
[Try it out](../../../README.md#try-it-out) in the README; it covers MVP 1, MVP 2 and RG
with measured times. This page stays useful for its remote-terminal logins (step 6) and
for running a second installation beside an existing one (step 3).

PowerShell first. Run commands from your new `v2` folder unless stated otherwise.
Use fictional accounts and the public RG corpus. Allow 20–30 minutes after installing
prerequisites: dependency downloads, **9–10 minutes for the RG seed**, and your logins.
The rehearsal used DMW `93a50885` and RG_data `9151318` on 21 October 2026.
It stopped before the first unapproved tool; the RG annotation turn remains untested.
Separate fictional Claude and Codex ACP smoke turns both completed with the existing
dedicated profiles. No new login was performed.

## 1. Prerequisites

Install Git for Windows (including Git Bash), uv, Node **24 or newer**, just, and Docker
Desktop with WSL 2. Start Docker Desktop. If WSL is missing, run `wsl --install` in an
administrator terminal and restart Windows first. See [README setup](../../../README.md#set-up).

```powershell
winget install --id Git.Git --exact
winget install --id astral-sh.uv --exact
winget install --id OpenJS.NodeJS.LTS --exact
winget install --id Casey.Just --exact
winget install --id Docker.DockerDesktop --exact
```

Open a new PowerShell afterwards. Tested versions: Git 2.42.0.windows.2, uv 0.9.17,
Python 3.13.3 (uv selects/downloads Python), Node 24.19.0, npm 11.17.0, just 1.43.0,
Docker 28.5.1, MongoDB 8.0.34 (`mongo:8.0` image). GitHub access to HisQu/datamodel-workflow and SSH access to RG_data
are needed. GTA access is optional for subscription agents; API-key routes need it.

## 2. Clone DMW and RG_data

Choose a new parent folder; do not overwrite an existing checkout.

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\Documents\dmw-rg" | Out-Null
Set-Location "$env:USERPROFILE\Documents\dmw-rg"
git clone --branch v2 https://github.com/HisQu/datamodel-workflow.git v2
Set-Location v2
just check-prerequisites
git clone -c core.autocrlf=false git@github.com:HisQu/RG_data.git ../components/RG_data
git -C ../components/RG_data checkout fix/json-from-unified-xml
uv run --python 3.13 --directory ../components/RG_data python scripts/rg_XML_to_json.py rg_xml rg_json
```

Regenerate even though the branch contains JSON. Its manifest has mixed line-ending
digests; a fresh Windows checkout otherwise fails with `Stale RG_data export`.
Regeneration takes about 20 seconds and retains the source corrections and collision
report. Only regenerate your own clone. The existing Khaleesi `components/RG_data` is
read-only for this rehearsal. No need to copy it or access `legacy/`.

## 3. Install, configure, start MongoDB

```powershell
just install
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
    Where-Object LocalPort -in 5199,8099,27141
just web_port=5199 server_port=8099 mongo_port=27141 configure-local
docker run --detach --name dmw-khaleesi-mongo --publish 127.0.0.1:27141:27017 mongo:8.0
just db-start
```

Use other free ports if the check prints listeners. These numbers persist in
`.local/dmw/settings.env`; later recipes use them. `just db-start` finds the running
database, so it does not create its default `dmw-mongo` container. Our explicitly named
container isolates this installation. Configuration prints the first-admin setup token;
keep it locally. Generated settings and credentials stay in Git-ignored `.local/dmw/`.
Installation took about one minute with warm download caches; first downloads vary.

## 4. Start the app and create the administrator

In separate PowerShell windows, each opened in the same `v2` folder:

```powershell
# Window 1: wait for "Application startup complete".
$env:UV_NO_SYNC = "1"
just server
```

```powershell
# Window 2: leave Vite running.
$env:UV_NO_SYNC = "1"
just web
```

```powershell
# Window 3
just setup-token
just open
```

Open `http://127.0.0.1:5199`. Choose **Set up the first administrator** (German:
**Erste Administration einrichten**), paste the token, use
`ada.curator@example.invalid`, a fictional name and a password of at least 12 characters
twice. Until you do the next step, no mail is sent. Switch the language selector to EN for
the names below. Keep server and web running; `UV_NO_SYNC=1` avoids replacing a running
server's launchers.

## 4a. Mail through Resend, as in v1

Invitations, email verification and password resets send mail. HisQu's Resend account
sends it, as in v1 (the domain `hisqu.de` is verified there). Mail is a setting of this
installation, not of the platform: the platform default sends none.

```powershell
# Window 3. The prompt hides what you type; or set RESEND_API_KEY (v1's variable) first.
just mail-setup --from-address "DMW <noreply@hisqu.de>" --installation-name "DMW at HisQu"
# Stop and start `just server` (window 1); its first log lines name the active sender.
just mail-test you@example.org
```

`just mail-setup` stores the key owner-only in `.local/dmw/dmw.local.toml` (and
`compose.env` for Path B), never in a tracked file, and never prints it. Run it again to
replace the key; `just mail-setup --off` switches back to no mail. `just configure-local`
keeps these settings. `just mail-test` sends one mail through the configured sender and
prints Resend's answer, such as "HTTP 403: The domain is not verified". Without a sender
address the prompt asks for one.

Without Resend (the fallback), nobody can verify an email, so an administrator opens
**Pending accounts** and approves invited or registered accounts as they are. With Resend
set up, a person must verify the email first, then an administrator approves.

## 5. Seed RG

The install itself is empty. This separate step loads the library first, then the RG
project package. Before recording new results, bind the printed project ID to RG's
provenance mapping and restart the server; see
[project loading](../../distribution.md#load-rg-separately).

```powershell
$env:UV_NO_SYNC = "1"
just seed-rg ada.curator@example.invalid
```

Type the password when asked. Allow **9–10 minutes**: the recipe loads the DMW library's
version history, RG bindings, 360 sampled entries including saved-run subjects, and eight
recorded Threads. Long quiet periods are normal. Keep the terminal open. The recordings
run no agents and cost nothing. Repeating the recipe is idempotent. `seed-rg-full` is
optional: 72,696 entries and a much longer import. The [RG walkthrough](../rg/README.md)
explains the source and saved runs.

The seed also stages its packaged historians' taxonomy under
`.local/dmw/workspace/rg/`, checking the exact pinned SHA-256. No legacy checkout or
manual taxonomy download is needed. The `annual-reports` permission profile opens this
workspace to the reviewed matcher.

The rehearsal took **660.7 seconds (11 minutes)** with the full checks running alongside
it. Two saved modelling Threads retain recorded failed steps; these are historical
results, not failed setup. **Data** starts empty: importing recordings does not rerun
their extraction tools or create live extraction results. **Reviews** has the recorded
open ontology-extension proposal.

## 6. Log in to the dedicated agent profiles

You log in yourself, with your own subscriptions; nobody else can do it for you, and no
agent should. `.local/dmw/connector.toml` defaults to `profile = "dedicated"` for **both**
`[agents.claude-code]` and `[agents.codex]`. These logins are separate from your normal
CLI profiles. Keep login files private. You need only the agent you plan to use.

The dependencies already include Windows x64 executables. Define terminal shortcuts
in window 3 (no global CLI install required):

```powershell
function claude { & "$PWD/connector/node_modules/@anthropic-ai/claude-agent-sdk-win32-x64/claude.exe" @args }
function codex { node "$PWD/connector/node_modules/@openai/codex/bin/codex.js" @args }
$profiles = Join-Path $PWD '.local/dmw/connector-data/agent-profiles'
New-Item -ItemType Directory -Force "$profiles/claude-code", "$profiles/codex" | Out-Null
$env:CLAUDE_CONFIG_DIR = Join-Path $profiles 'claude-code'
claude auth login
```

Open Claude's printed URL in your browser, sign into your subscription, and paste the
returned code into the waiting terminal if the callback cannot reach it. Wait for
**Login successful**. This paste-code path works across remote terminals; an automatic
browser redirect can finish it locally. [Claude login documentation](https://code.claude.com/docs/en/authentication).

```powershell
Remove-Item Env:CLAUDE_CONFIG_DIR -ErrorAction SilentlyContinue
$env:CODEX_HOME = Join-Path $profiles 'codex'
codex login --device-auth
```

Enable device-code login in your ChatGPT security settings (or ask the workspace
administrator), open the printed verification URL, and enter the one-time code.
Wait for success. [Official Codex login documentation](https://learn.chatgpt.com/docs/auth#login-on-headless-devices).

```powershell
Remove-Item Env:CODEX_HOME -ErrorAction SilentlyContinue
just connector-status
```

The installed adapters were Claude ACP 0.93.0 / Claude 2.1.300 and Codex ACP 2.2.2 /
Codex 0.160.1. Status checks adapter initialization, not a live authenticated turn.
Missing Gemini or API keys are fine when using Claude or Codex.

## 7. Pair and run the connector

```powershell
just connector-pair
```

Open its printed page if the browser does not open. Check the code and fingerprint
match the terminal, then **Approve pairing** in your fictional account. This pairs the
PC; it does not approve tool execution. Then leave window 3 running:

```powershell
$env:UV_NO_SYNC = "1"
just connector-run
```

## 8. Open RG and handle morning approvals

Choose project **RG**. Check **Workflows**, **Threads**, **Reviews** and **Data**;
**Sources** holds the corpus. Open an entry, **Start a Thread with this document**,
choose **Modelling mode: annotate and model**, then **Go live…**, your connector,
Claude Code and permission profile **annual-reports**, then **Put live**.

The first step expands abbreviations. A tool version without local consent pauses
before execution. Approve it on the connector's approval page: window 3 prints a one-time
sign-in link (`Approve it on this PC: http://127.0.0.1:…`) and opens it in this PC's
browser; the failed step's notice in the app also offers **Approve on this PC**. Check
author, reviewers, runtime, dependencies, limits, model use and what it reads, then choose
**Approve** (or **Decline**, or **Later**), and retry the step in the app. Library tools
can be approved together with **Approve all** (see
[Morning approvals](../rg/README.md#morning-approvals)).

As a fallback, approve in a terminal. In a fourth PowerShell window in `v2`:

```powershell
$env:DMW_CONNECTOR_DATA_DIRECTORY = Join-Path $PWD '.local/dmw/connector-data'
node connector/dist/cli/main.js tools list --server http://127.0.0.1:<web-port> --config .local/dmw/connector.toml
just connector-approve-tool
```

Replace `<web-port>` with the web port you configured in step 3 (5199 above).

Only the PC owner reviews author, reviewers, runtime and dependencies and types `y`
(approve), `n` (decline), or Enter (decide later). It is **`y`, not a typed `yes`**.
After approving, retry the failed step in the app. A queued request does not resume
automatically. Never turn consent off to get through the demo. Follow the exact
[Morning approvals order](../rg/README.md#morning-approvals); annotation and human
review precede term matching and embedding approvals. This rehearsal stops at the
first unapproved tool and leaves that decision to the PC's owner.

For later matching and similarity steps on a fresh PC, also run the model preparation
command in [Morning approvals](../rg/README.md#morning-approvals). It builds the pinned
Embedding wheel using your SSH access and fetches the pinned model. This download is
additional to the seed timing; the pre-existing Khaleesi model cache is not in a clone.

## 9. Build your own Workflows

The [guide](../../../frontend/public/guide/index.html) (in the app at `/guide/index.html`, linked
from the start page and the profile page) walks through Threads, reviews and Workflows
in three lessons. Start on **Workflows**. Open an existing Workflow to inspect its graph, steps, prompts
and bindings, or choose **New Workflow with the agent…**. **Ask the agent** opens a Thread about the
item/draft. Select **Improve this process**, describe your change, and put the Thread
live on your connector. The process assistant reads the items, validates its edits
and proposes a change set. Review it under **Reviews**, then merge it. Changes apply
to a new Thread or a fork; an existing Thread keeps its pinned versions.
Inside a Workflow Thread, **Talk to the process assistant** is its on-request helper.
Try: “Make a new RG Workflow that annotates one document and asks me to review it.”

## 10. Stop, restart, troubleshoot

Ctrl+C in the connector, web and server windows, then `docker stop dmw-khaleesi-mongo`.
Restart with `docker start dmw-khaleesi-mongo`, then `just server`, `just web` and
`just connector-run` in their own windows. Keep `.local/dmw/` and the database container:
they hold your projects, login profiles and pairing. No seed or login is needed again.
For a disposable rehearsal only, `docker rm -f -v dmw-khaleesi-mongo` deletes its database.

- **`--claude-config-dir: expected one argument`:** update to this setup fix; the empty
  flag is now omitted in PowerShell and Git Bash. Direct equivalent:
  `uv run --no-project --python 3.13 scripts/local_setup.py configure-local --web-port 5199 --server-port 8099 --mongo-port 27141`.
- **Stale RG export:** run step 2's exporter in your own RG_data clone, then seed again.
  A plain LF clone alone does not fix this branch's error-list manifest digest.
- **`just mvp2-prepare` fails with `No module named 'pdfplumber'`:** run it in a window
  without `UV_NO_SYNC`; that variable stops uv from installing the converter's packages.
- **Port occupied / wrong app:** choose unused ports before configuration; use the web
  origin for seed and connector, not the backend port. Keep all terminals in one clone.
- **npm `allow-scripts` warning about esbuild:** installation and Vite worked without
  approving pending scripts; the warning alone is not a failure.
- **Agent ready but login requested:** confirm dedicated profiles and log in under
  exactly that connector data directory. For ARM64, use the SDK's `win32-arm64` binary.
- **Missing Git Bash:** reinstall Git for Windows, or set `CLAUDE_CODE_GIT_BASH_PATH`
  to its `bin/bash.exe` before starting the connector.
- **Tool waiting / failed:** list requests, let the owner answer in a real terminal,
  then retry the step. The current web app calls `tool_consent_required` an unknown
  HTTP 403 problem; the connector terminal explains the required owner consent.
  An agent cannot supply this consent. Annotation follows expansion and cannot be
  rehearsed on a fresh PC until the owner answers that first request.
- **Connector exits with `EPERM` in `probe-folders`:** update to this rehearsal's
  connector fix and run `just connector-build`, then restart. Agent probe cleanup now
  retries transient Windows folder locks, as other connector cleanup already does.
- **Pairing appears offline:** leave `connector-run` running with the same origin,
  config and data directory used for pairing; the browser's “Server connected” label
  reports the API connection, not whether your connector is online.
