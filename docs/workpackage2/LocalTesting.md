# WP2: your independent local test instance

This runs the real DMW backend and Patrick's existing frontend from the
`refactor/datamodel-workflow` branch in `datamodel-workflow-refactor`.
It has its own Mongo database, accounts, caches and settings. The original
`datamodel-workflow` checkout is separate.

WP2 supplies project/settings/reference foundations and one scoped ontology-read
endpoint. It does not yet deliver the inbox workflow, generation redesign or the
six-module core import closure. See [WP2](../Workpackage2.md) and the
[implementation record](README.md).

## Start it whenever you need it

1. Start Docker Desktop and wait for its engine to be ready.
2. Open PowerShell and run:

   ```powershell
   Set-Location 'C:\Users\Johannes\Documents\MEPHISTO\datamodel-workflow-refactor'
   .\.venv\Scripts\python.exe scripts\local_wp2.py start
   ```

3. Wait for both services to report `running`. Open
   [DMW locally](http://127.0.0.1:3012/login).

Use **127.0.0.1**, exactly as linked, throughout this test. The local cookie and
origin settings use this host. Services continue running when you close PowerShell
or this conversation; after a reboot, start Docker and run `start` again.

The first setup creates a normal reader account, `wp2-reader`. Its generated local
password is in [login.json](../../.local/wp2/login.json). You can open that file with:

```powershell
notepad .local\wp2\login.json
```

This account belongs only to the local test database. It can read the ontology;
editor actions remain unavailable. A blank regest list is expected because this
database does not contain a copy of your corpus. Email delivery is disabled; email
verification is not required for these reads.

## The exact checks for you

| Step | Action | Expected result |
|---|---|---|
| 1 | Log in with `wp2-reader` and the password from `login.json`. | The app opens without a login error. |
| 2 | Click **Ontology**, or open [the ontology view](http://127.0.0.1:3012/app?view=ontology). Keep branch **main**. | The ontology version selector loads. |
| 3 | Select the `ui_version` shown in [verification.json](../../.local/wp2/verification.json). | A structured list of ontology entities appears. |
| 4 | Open an entity in **Structured** view, then select **Raw**. | Entity details and nonempty Turtle text appear. Raw displays the processed ontology in text form. |
| 5 | Choose another version, then return to the first one. | The source/version label follows your selection and the first version loads again without mixed content. Two versions may legitimately contain identical ontology text. |
| 6 | Refresh the browser page. | You remain logged in and can reopen the ontology. |
| 7 | Run the automatic check below. | Every line says `PASS`, followed by `All checks passed`. |

Labels follow your selected language. These UI steps check compatibility and
usability. **The current UI still calls the existing viewer endpoint.** The
automatic check also exercises WP2's new endpoint directly, through real login:

```powershell
.\.venv\Scripts\python.exe scripts\verify_wp2_local.py
```

It checks ordinary-reader permissions, refresh cookies, `main → tag → main`, both
raw and processed source files, exact UTF-8 hashes, rejected project/selector inputs
and unauthenticated rejection. A `success: true` response with a missing file fails
the check. It also checks the existing viewer API. A successful report records the
tested tag and hashes in `.local/wp2/verification.json`; it contains no passwords
or access tokens. A failed run exits nonzero and leaves the previous report's
timestamp intact, so use the current command result rather than an old report.

For your acceptance, note whether the source/version is understandable, the
ontology is readable from both your developer and historian perspectives, and any
confusing interaction. Record the version and exact step if something fails.

## Stop, status and restart

Run these from the same checkout:

```powershell
.\.venv\Scripts\python.exe scripts\local_wp2.py status
.\.venv\Scripts\python.exe scripts\local_wp2.py stop
.\.venv\Scripts\python.exe scripts\local_wp2.py start
```

`stop` preserves your account, settings, caches and database volume. The launcher
manages only its recorded processes and dedicated Docker Compose project. If a
port is already occupied or a process identity changed, it stops with an explanation
rather than terminating an unrelated application.

| Local resource | Location |
|---|---|
| Frontend | `http://127.0.0.1:3012` |
| Backend/API documentation | `http://127.0.0.1:8012/docs` |
| Mongo | `127.0.0.1:27027`, database `dmw_refactor_wp2` |
| Mongo volume | `dmw-refactor-wp2_wp2-mongo` |
| Settings | `.local/wp2/project.yaml` |
| Logs | `.local/wp2/logs/backend.err.log`, `backend.out.log`, and corresponding `frontend` logs |

The ontology repository is private. `start` reads your existing GitHub CLI login
into backend memory; the frontend does not receive it. This DMW credential path is
used only for GitHub reads; remote writes still require separately configured
GitHub App authentication. The token itself retains whatever permissions your CLI
login has. If authentication expires, use `gh auth login --hostname github.com`
and restart this instance. GitHub reads need network access. The existing adapter
normally refreshes these cached reads after 60 seconds, and can reuse cached data
when GitHub fails. This is a local app, not an offline ontology mirror.

No provider keys are loaded by this isolated profile. Generation, publishing,
ODK builds and historian evaluation on real documents are outside this test.

## Recreate dependencies if needed

The dependencies are already installed here. On a fresh checkout use Python 3.12,
uv, Node/npm, GitHub CLI authenticated for the private dependencies, and Docker
Desktop with a **local** Linux engine:

```powershell
uv sync --frozen --python 3.12 --no-dev --group local
Push-Location frontend
npm ci
Pop-Location
docker pull mongo@sha256:86835e8da0f94efd61334decb320fa43e8a60027688cbd856bf29d065b470338
.\.venv\Scripts\python.exe scripts\local_wp2.py start
.\.venv\Scripts\python.exe scripts\verify_wp2_local.py
```

Do not add production `.env` files to this instance. The launcher supplies explicit
local configuration and refuses frontend dotenv files, which CRA would otherwise
load independently. `.local/` is ignored by Git and contains local credentials.

Implementation: [launcher](../../scripts/local_wp2.py),
[HTTP verifier](../../scripts/verify_wp2_local.py),
[Mongo profile](../../docker-compose.wp2.yml),
[GitHub read adapter](../../src/datamodel_workflow/github_io.py).

## Setup verification on 2026-09-22

- Full backend and unchanged frontend started successfully; frontend compiled
  without errors. All three listeners bind only to `127.0.0.1`.
- Live HTTP verification passed against `main` and `main_v1.17.1`, including
  browser-origin configuration, session refresh, hashes and permission failures.
- A complete stop/start cycle passed. The same account and stored password worked
  afterwards, and the live HTTP verification passed again.
- 375 offline backend tests, 20 existing frontend tests and two local frontend
  configuration tests passed. Ruff, undefined-name and syntax checks passed.
- Interactive browser control was unavailable in this session. The visual steps
  above remain your manual acceptance checks; serving/API checks do not establish
  visual correctness or usability.

The small CRA startup adapter [local_wp2_frontend.cjs](../../scripts/local_wp2_frontend.cjs)
keeps host checks enabled while supplying the explicit loopback host and correct
backend proxy. It reuses CRA and changes no frontend components or installed
dependency files. [Launcher/verifier tests](../../tests/test_local_wp2.py),
[GitHub credential tests](../../tests/test_github_public_reads.py) and
[frontend configuration tests](../../scripts/local_wp2_frontend.test.cjs) protect
those boundaries. Credentials are excluded from frontend configuration, process
records and GitHub cache serialization.
