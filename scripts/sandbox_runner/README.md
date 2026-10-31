# `just sandbox`: walks on disposable DMW stacks, as fleet jobs

A walk drives the web app headless as the fictional people of a seeded DMW, and returns its
screenshots, logs and verdict. Each walk runs as one fleet job on a host the fleet picks, never
on the PC that asks: the job brings up its own stack, restores a prepared seed, walks, and
removes the stack on every exit.

## Use

```sh
just sandbox walk scripts/sandbox_runner/walks/smoke.json      # one job per walk file
just sandbox walk a.json b.json --commit 4010b984b              # the app at any commit; default HEAD
just sandbox walk a.json --dry-run                              # print the jobs, submit nothing
```

The job runs this tool from the commit you run it at, which must be committed, and tests the
app at `--commit`, so any commit can be walked. It waits for every job (`--deadline MINUTES`,
default 120), copies each job's results into `.local/sandbox.results/<run>/<job id>/` beside the
shared checkout, and prints one verdict per walk. It exits 0 only if every walk ran to its end.
Ctrl-C cancels its jobs. `fleet why <id>` says what a waiting job waits for. Set `FLEET_OWNER` to
your own thread, as for every fleet job. A seed that needs RG_data reads it from the justfile's
`rg_data` (`RG_DATA_DIRECTORY` names another clone).

What a job's results hold:

| Path | What |
|---|---|
| `summary.json` | the app's and the tool's commits, host, walk name and SHA-256, the seed (restored or built, seconds), each segment's actions done and the first that failed, the outcome |
| `shots/` | `<shot>.png` per `shot`, and `failed-<segment>.png` |
| `logs/` | `drive.log` (TEXT, CONTROLS, URL, PAGE ERROR and CONSOLE ERROR lines), `server.log`, `web.log`, `seed.log` when the seed was built |
| `gate.log` | the job's own output, ending with the host's memory peak during the job |

## A walk file

```json
{
  "seed": "rg-texts",
  "segments": [
    {"actions": [{"goto": "/workflows", "shot": "workflows"}], "as": "administrator"},
    {"actions": [{"full": true, "goto": "/threads", "shot": "threads-900"}], "as": "historian", "width": 900}
  ]
}
```

A segment runs as its person (`as`, a name in the seed's accounts), or signed out without one. A
segment's person, `locale` (default `de-DE`) and window (`width` 1280, `height` 1000) pick its
browser context: the first segment with a combination opens it and signs in, later ones go on
where it left off. A person the seed didn't make is refused before the browser starts. A shot's file is
`<shot>.png`, so each name is used once. `"full": true` grows the window to the tallest
scrolling pane first, since the app scrolls inside its panes. The actions and their options are
listed at the top of [`frontend/scripts/sandbox/drive.ts`](../../frontend/scripts/sandbox/drive.ts),
the format's one owner. The walk stops at the first action that fails. Files on the asking PC
don't reach the host, so there is no upload action.

## Seeds

- **`rg-texts`**: Ada Curator (administrator) and Konrad Quellenfeld (historian, contributor in
  RG and texts), RG's sample at the commit `server/seed/rg/corpus/source.json` names, and the
  texts project, seeded through the running app by the repo's own recipes (`just seed-rg`, `just
  seed-text-corpus`).
- **`staged:<module>`**: a world of the app's own, staged by `python -m <module> --sandbox-stage`
  in the server's environment after MongoDB is up and before the server starts. It reads the
  server's configuration as the server does (`DMW_LOCAL_CONFIGURATION_FILE`,
  `DMW_DATA__IDENTIFIERS__IRI_BASE`). Example: `staged:tests.e2e.visible_text_world`.
- **`staged-over-api:<module>`**: the same, run against the started app through its HTTP API,
  given `SANDBOX_ORIGIN` (the API is at `<origin>/api`) and `SANDBOX_SETUP_TOKEN` (the first
  administrator's).

A staged module writes into `SANDBOX_SEED_OUT`:
- `accounts.json`: `{"<person>": {"email", "name", "password"}, …}`, the people a walk signs in
  as, under any names;
- `pages.json`: `{"<name>": "<path>"}`, the pages a walk names as `"@<name>"` in a `goto`.

A new world needs no change to this tool: its module lives with the app, and its snapshot is
keyed on `server/src` and `server/tests`.

## A held stack, for walks driven from this PC

```sh
just sandbox up --run vf1 --commit b1de1c211 --for 120     # as a background task: it stays until down
just sandbox status --run vf1
just sandbox down --run vf1
```

For walks an agent drives step by step, with live agent turns: the stack runs as a fleet job, and
this PC reaches it through `fleet forward`. The connectors and their dedicated agent logins stay
on this PC (DMW decision D1). `up` waits for the job's up step, fetches the seed's accounts,
forwards a free port of this PC to the same port on the job's host, pairs the published
connector (taken out of its setup in `.local/connector-releases`, never installed) for each
person the seed made, and keeps them running. It prints `READY <origin>`.

The run folder, `.local/sandbox.runs/<run>/`, has the layout the walk helpers read:
- `state.json`: `origin`, `worktree` (`--browser-checkout`, whose frontend packages they load),
  `connector_exe`, `phase`, `job`;
- `accounts.json`;
- `connectors/<role>/`;
- `logs/connector-<role>.log` and `logs/forward.log`.

A stack is held for at most 120 minutes, the fleet's checkpoint limit, so split a longer round.
`down`, the job's end or the forward's end makes the connectors forget the stack and cancels the
job, and the job's own logs come back into `job/`.

## How it works

- **The job** ([job.py](job.py)) declares kind `dmw.sandbox`, its cores and memory, and git
  inputs: the tool's commit, the app's when it differs, and RG_data's when the seed needs it.
  Nothing names a host. Its step starts containers itself, so the fleet places it only where it
  sweeps Docker.
- **On the host** ([job_body.py](job_body.py)) it puts the app's files into one of the gate's
  snapshot slots (`gate_runner.snapshot`), so installed packages carry over between jobs, installs
  only what changed, and adds this tool's walk driver. It stops itself at its deadline (60 min)
  and on `fleet cancel`.
- **The stack** ([stack.py](stack.py)): MongoDB and mongot from `scripts/mongo_search.py`, capped
  at 1 GiB each, labelled with the job and `--rm`; the server from the app's local template
  (`scripts/templates/server.toml`) and the web app's dev server, on free loopback ports.
- **The seed** ([seeds.py](seeds.py)): the first job on a host builds it and stores it as a
  snapshot (`mongodump --archive`, the server's data folder, the seed files) in
  `~/fleet/cache/dmw-sandbox/seeds/`. Later jobs restore it in seconds, and each walks with its
  own copy of the seed files. Its key covers the code that writes it (the recipe's app paths, this
  folder), RG_data's commit and the MongoDB image, so every walk at one commit restores and a
  change to that code builds it once more. A snapshot older than a day is built again, since a
  world may hold what times out (invitations). A host keeps the three most recently used.
- **The walk** ([drive.ts](../../frontend/scripts/sandbox/drive.ts)): headless Chromium from the
  app's pinned playwright-core, signed in through the app's own `POST /api/accounts/sessions`.

## Extend

- **A seed:** add an `ApiSeed` or a `StagedSeed` to `RECIPES` in [seeds.py](seeds.py), with the
  app paths whose trees key it. A seed that needs another git source brings it as a job input, as
  RG_data does.
- **An action:** add it to `Step`, `step()` and `run()` in drive.ts, and to its header.
- **The held stack** ([held.py](held.py) on the host, [session.py](session.py) and
  [connectors.py](connectors.py) here) is the same stack and seed in a job of two steps: `up`
  seeds it and returns the accounts, `hold` holds the app on the forwarded port.
