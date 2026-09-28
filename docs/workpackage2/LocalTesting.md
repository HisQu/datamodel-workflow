# WP2: your independent local test instance

This runs the real DMW backend and Patrick's existing frontend from the
`refactor/datamodel-workflow` branch in `datamodel-workflow-refactor`.
It has its own Mongo database, accounts, caches and settings. The original
`datamodel-workflow` checkout is separate.

WP2 supplies project/settings/reference foundations and one scoped ontology-read
endpoint. The 2026-09-23 follow-up added a real corpus sample; the Core viewer now
uses the configured resolved snapshot closure, including pinned imports. See
[WP2](../Workpackage2.md), the [implementation record](README.md)
and [baseline review](BaselineReview-2026-09-23.md).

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

This account belongs only to the local test database. It can read Core, historical
ontology versions and the copied corpus; editor actions remain unavailable. The
database now contains 100 raw regests, 28 annotation records and 15 ontology results.
Email delivery is disabled; email verification is not required for these reads.

## The exact checks for you

| Step | Action | Expected result |
|---|---|---|
| 1 | Log in with `wp2-reader` and the password from `login.json`. | The app opens without a login error. |
| 2 | Open [Core explicitly](http://127.0.0.1:3012/app?view=ontology&ontology_source=core). | The read-only snapshot viewer shows the closure identity and the pinned Git modules, including imports. Each module shows its own source commit. |
| 3 | Inspect **Structured**, then **Raw** in the combined overview. | Classes/properties and derived combined Turtle appear. Any unresolved external references are reported; inspection does not approve the model. |
| 4 | Choose `src/ontology/fco.ttl`, then `rgo_core.ttl`, then return to the overview. | The source label follows the module. An individual module's Raw view contains its original source, not the combined serialization. |
| 5 | Switch the source selector to historical versions; keep branch **main** and select **v1.17.1**. | The existing legacy ontology viewer still works. Its Raw view displays the processed legacy ontology. |
| 6 | Open **Regest** and click **Zufällig / Random**. | A real regest loads instead of the empty-database failure. |
| 7 | Search for **10100002** with the raw filter, then **10100001** with the annotated/ontology filter. | The raw text opens; the second record has annotation version **1.17.1** and ontology result **1.17.0**. These are historical results, not Core-generated data. |
| 8 | Refresh the page and reopen Core. | You remain logged in; switching source/module does not mix historical and Core content. |
| 9 | Run the automatic check below. | Every line says `PASS`, followed by `All checks passed`. |

Labels follow your selected language. These UI steps check compatibility and
usability. The historical UI uses the existing viewer endpoint; Core has its own
authenticated read-only endpoint. The automatic check also exercises WP2's scoped
source endpoint directly, through real login:

```powershell
.\.venv\Scripts\python.exe scripts\verify_wp2_local.py
```

It checks ordinary-reader permissions, refresh cookies, `main → tag → main`, both
raw and processed source files, exact UTF-8 hashes, rejected project/selector inputs
and unauthenticated rejection. A `success: true` response with a missing file fails
the check. It also checks all six Core module hashes, graph identity of their
combined view, access restrictions, random regest selection, all three corpus
filters and opening example records. A successful report records the
tested tag, Core revision, module manifest and corpus counts in `.local/wp2/verification.json`; it contains no passwords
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

## Copy or extend the local data sample

The sample has already been copied here. To populate a fresh local database:

```powershell
.\.venv\Scripts\python.exe scripts\seed_wp2_local.py
```

This reads `env.shared` and `.env` from the sibling original `datamodel-workflow`
checkout only to connect to its source database in memory. It copies 100 regests
by default, aiming for 25 with related records, and reads Main's real collection
mapping. Use `--source-checkout PATH`, `--limit 200` or `--related 40` when needed.
The application itself stays connected exclusively to local MongoDB.

The helper uses only source reads and only inserts into the fixed local database.
It preserves IDs, versions and links; missing relationships are excluded. Accounts,
sessions and jobs are not copied. Existing local edits are preserved and reported
as conflicts. Repeating the command against unchanged source data does not duplicate
records. Its report is `.local/wp2/seed-report.json`. This is an additive sample,
not a synchronizer or a transactionally consistent backup; newly added source
records can change a later selection. On interruption, rerun to resume incomplete
inserts before evaluating linked records.

The viewer uses the same resolved snapshot catalog as modelling. New local profiles
load the selected [Core catalog](../workpackage4/core-catalog.json); the existing
profile retains that catalog and its other settings. Snapshot inspection does not
approve the ontology or change historical result versions.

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
[Mongo profile](../../docker-compose.local-mongo.yml),
[GitHub read adapter](../../src/datamodel_workflow/github_io.py).

## Setup verification

- Full backend and unchanged frontend started successfully; frontend compiled
  without errors. All three listeners bind only to `127.0.0.1`.
- Live HTTP verification passed against `main` and `main_v1.17.1`, including
  browser-origin configuration, session refresh, hashes and permission failures.
- A complete stop/start cycle passed. The same account and stored password worked
  afterwards, and the live HTTP verification passed again.
- Initial setup on 2026-09-22: 375 offline backend tests, 20 existing frontend tests and two local frontend
  configuration tests passed. Ruff, undefined-name and syntax checks passed.
- Interactive browser control was unavailable in this session. The visual steps
  above remain your manual acceptance checks; serving/API checks do not establish
  visual correctness or usability.

Follow-up on 2026-09-23: 423 backend tests and 33 frontend tests pass. Strict Python
checking passes for 14 foundation/preview modules; TypeScript 5.9.3 checking passes.
The existing CRA TS4 peer remains unchanged; CI uses the pinned TS5 checker because
the existing react-i18next declarations require newer syntax. Live checks confirm
six exact source files, 1,048 union triples, access restrictions and a usable local
corpus. The manifest hash is `e124c0ccff00eb4b15e1ca3bd53a2ec1989ac9a0a81a8e06ecd1eb44f8a163a5`.

The small CRA startup adapter [local_wp2_frontend.cjs](../../scripts/local_wp2_frontend.cjs)
keeps host checks enabled while supplying the explicit loopback host and correct
backend proxy. It reuses CRA and changes no frontend components or installed
dependency files. [Launcher/verifier tests](../../tests/tooling/test_local_wp2.py),
[GitHub credential tests](../../tests/github/test_github_public_reads.py) and
[frontend configuration tests](../../scripts/local_wp2_frontend.test.cjs) protect
those boundaries. Credentials are excluded from frontend configuration, process
records and GitHub cache serialization.
