# Runbook: the MVP demo stack on one Windows PC

For the sign-off on 2026-10-21. Everything runs locally on loopback addresses, with
fictional data only. The walkthrough is in [README.md](README.md).

| Part | Where | Port |
|---|---|---|
| MongoDB (own container `dmw-demo-mongo`) | Docker | `127.0.0.1:27031` |
| DMW server | `server/`, `uv run dmw-server` | `127.0.0.1:8031` |
| Web app (Vite dev server, forwards `/api` and `/id` to the server) | `frontend/` | `http://127.0.0.1:5180` |
| Connector | `connector/`, `node dist/cli/main.js run` | (connects out to 5180) |

Other ports than the defaults (8000, 5173) keep the demo apart from anything else running
on the PC. The browser and the connector use `http://127.0.0.1:5180`, the one origin of
app and API.

Needs: Docker Desktop, [uv](https://docs.astral.sh/uv/), Node 24, and Claude Code installed
and logged in (the connector uses the logged-in profile, `profile = "user"`).

All commands are PowerShell, run from the repository's `v2` folder unless a step says
otherwise. Use one window per long-running part.

## Before the demo: approve tools

Rehearse every tool-backed step once before presenting. The first attempt records a
consent request for that exact tool version; approve it, then retry the step. In a
second terminal, using the same connector data folder and configuration as the demo:

```powershell
$env:DMW_CONNECTOR_DATA_DIRECTORY = "$env:LOCALAPPDATA\dmw-demo\connector-data"
node connector/dist/cli/main.js tools list --server http://127.0.0.1:5180 --config "$env:LOCALAPPDATA\dmw-demo\connector.toml"
node connector/dist/cli/main.js tools approve --server http://127.0.0.1:5180 --config "$env:LOCALAPPDATA\dmw-demo\connector.toml"
```

Review and answer each version. Repeat until every demo step runs and `tools list`
shows no waiting requests. A changed tool version needs fresh consent. Only the PC
owner answers the terminal prompt; keep consent enabled during rehearsal.

## 1. Start from scratch

### 1.1 Folder and configuration

```powershell
$demo = "$env:LOCALAPPDATA\dmw-demo"
New-Item -ItemType Directory -Force "$demo\data", "$demo\connector-data" | Out-Null
$d = $demo -replace '\\', '/'

@"
# DMW demo stack, local only. Fictional data only.
[server]
port = 8031

[mongo]
connection_url = "mongodb://127.0.0.1:27031"
database_name = "dmw_demo"

[accounts]
first_administrator_setup_token = "fictional-demo-setup-token-2026-10-21"

[accounts.session_cookie]
secure = false

[content]
repositories_root_directory = "$d/data/content-repositories"
search_index_directory = "$d/data/search-indexes"

[threads.live_updates]
allowed_origins = ["http://127.0.0.1:5180"]

[threads.connector_hub]
public_origin = "http://127.0.0.1:5180"

[data.knowledge]
store_directory = "$d/data/knowledge-store"

[data.identifiers]
iri_base = "http://127.0.0.1:5180/id"
"@ | Out-File -Encoding utf8 "$demo\dmw.local.toml"

@"
[[servers]]
origin = "http://127.0.0.1:5180"

[agents.claude-code]
adapter = "@agentclientprotocol/claude-agent-acp"
profile = "user"
restrictive_mode = "default"
"@ | Out-File -Encoding utf8 "$demo\connector.toml"
```

The setup token and the password below are fictional and only for this local demo.

### 1.2 MongoDB

```powershell
docker run -d --name dmw-demo-mongo -p 127.0.0.1:27031:27017 mongo:8.0
```

### 1.3 Server (window 1)

```powershell
cd server
$env:DMW_LOCAL_CONFIGURATION_FILE = "$env:LOCALAPPDATA\dmw-demo\dmw.local.toml"
uv run dmw-server
```

Ready when `http://127.0.0.1:8031/api/health/ready` answers `{"status":"ready"}`.

### 1.4 Web app (window 2)

```powershell
cd frontend
$env:DMW_DEV_SERVER_URL = "http://127.0.0.1:8031"
npx vite --port 5180 --strictPort
```

### 1.5 First administrator

Open <http://127.0.0.1:5180>, choose "Set up the first administrator", and enter the setup
token from 1.1, `ada.curator@example.invalid`, the name "Ada Curator" and a password, for
example `fictional-demo-password-1`. Or in PowerShell:

```powershell
$body = @{ setup_token = "fictional-demo-setup-token-2026-10-21"; email = "ada.curator@example.invalid";
           password = "fictional-demo-password-1"; display_name = "Ada Curator" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5180/api/accounts/first-administrator `
  -ContentType "application/json" -Body $body
```

### 1.6 Seed the example processes

```powershell
cd server
uv run dmw-seed-processes --project demo --email ada.curator@example.invalid --server http://127.0.0.1:5180
```

It asks for the password. Expected output:

```text
Project 'demo' (…): created
Curator of: artifact, competency_question, few_shot_example, label_list, ontology_module, prompt, shapes, skill, step, tool, workflow
Corpus …: new version …
Items: 41 added, 0 already there
Merged change sets: …
```

Running it again prints `Items: 0 added, 41 already there` and changes nothing.

### 1.7 Connector (window 3)

```powershell
cd connector
npm run build
$env:DMW_CONNECTOR_DATA_DIRECTORY = "$env:LOCALAPPDATA\dmw-demo\connector-data"
node dist/cli/main.js status --config "$env:LOCALAPPDATA\dmw-demo\connector.toml"
node dist/cli/main.js pair http://127.0.0.1:5180 --label dmw-demo --config "$env:LOCALAPPDATA\dmw-demo\connector.toml"
```

`status` must show `claude-code (user profile): ready … MCP over HTTP`. `pair` prints a
code and a link; open the link while signed in, compare the key fingerprint, and choose
"Approve pairing" (this is screenshot 01). Then serve turns:

```powershell
node dist/cli/main.js run --config "$env:LOCALAPPDATA\dmw-demo\connector.toml"
```

The top bar of the web app shows "Server connected"; "Go live…" in a Thread lists
`dmw-demo · online`.

## 2. Check before the demo

- `http://127.0.0.1:5180/workflows` lists six Workflows.
- The connector window shows no errors; `status` lists the pairing as running.
- Optional, without spending agent turns: start a Thread on "Build the annotation
  guideline", go live on Claude Code: the tool step runs on the connector in under a second
  and proposes the guideline (no prompt, no model). Scrap or merge it.

## 3. Stop and clean up

1. Press Ctrl+C in the connector, web app and server windows.
2. Forget the connector's key for this server (it lives in the Windows Credential Manager;
   answer `y` when asked):

   ```powershell
   cd connector
   $env:DMW_CONNECTOR_DATA_DIRECTORY = "$env:LOCALAPPDATA\dmw-demo\connector-data"
   node dist/cli/main.js forget --server http://127.0.0.1:5180 --config "$env:LOCALAPPDATA\dmw-demo\connector.toml"
   ```

3. Remove the database container and the demo folder (keeps the `mongo:8.0` image):

   ```powershell
   docker rm -f -v dmw-demo-mongo
   Remove-Item -Recurse -Force "$env:LOCALAPPDATA\dmw-demo"
   ```

## If something goes wrong

| Symptom | Cause and fix |
|---|---|
| Signing in works, but the next page is signed out | The cookie is `Secure` on plain HTTP: `secure = false` is missing in `dmw.local.toml`. |
| "Server connected" stays grey, Thread pages do not update | `threads.live_updates.allowed_origins` must be exactly `http://127.0.0.1:5180`. |
| `pair` fails with an origin error | Pair with `http://127.0.0.1:5180` (the web app's origin), not the server's port 8031. |
| "Put live" is disabled with "text unknown" | The chosen agent is not in the model capability list; use Claude Code. |
| Port 5180 or 8031 is taken | Pick other ports and change them in `dmw.local.toml`, `connector.toml`, the Vite command and `DMW_DEV_SERVER_URL`. |
| The agent says a DMW tool is not available | Check the Thread's turn note ("DMW tools in this turn"); a step names its tools in its definition. |

## Known limitations for the sign-off

- **AUD-06:** A pinned ontology module is read at the Thread's bound version, which may
  differ from the pinned version. Avoid relying on a separate pinned module version.
- **AUD-11:** Checks cover the proposal, but the merged result is never checked. Two
  passing proposals can produce an inconsistent merged model.
- **AUD-12:** The implemented OWL RL contradiction rules are a subset. Treat the result
  as **incomplete**, not **pass**; a pass does not establish consistency. Since D4
  (2026-10-26) every consistency result names its rule set ("OWL 2 RL subset: 8 rules"),
  and a dataset release runs these rules on its merged members
  ([knowledge-data.md](../../components/knowledge-data.md#as-built-release-checks-d4-2026-10-26)).
- **Audit §4.3, host-PC trust boundary:** Shared-Thread participants can steer the agent
  on the host's PC. Workspace settings and hooks may load, and reviewed tools run with
  the PC owner's rights. Use one developer host for the demo; do not run tools on
  colleagues' PCs. Tool consent is not an isolation boundary.
