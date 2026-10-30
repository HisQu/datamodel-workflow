# `just sandbox`: walks on disposable DMW stacks, as fleet jobs

A walk drives the web app headless as the fictional people of a seeded DMW, and returns its
screenshots, logs and verdict. Each walk runs as one fleet job on a host the fleet picks, never
on the PC that asks: the job brings up its own stack, restores a prepared seed, walks, and
removes the stack on every exit.

## Use

```sh
just sandbox walk scripts/sandbox_runner/walks/smoke.json      # one job per walk file
just sandbox walk a.json b.json --commit 4010b984b              # any commit; default HEAD
just sandbox walk a.json --dry-run                              # print the jobs, submit nothing
```

It waits for every job (`--deadline MINUTES`, default 120), copies each job's results into
`.local/sandbox.results/<run>/<job id>/` beside the shared checkout, and prints one verdict per
walk. It exits 0 only if every walk ran to its end. Ctrl-C cancels its jobs. `fleet why <id>`
says what a waiting job waits for. Set `FLEET_OWNER` to your own thread, as for every fleet job.

What a job's results hold:

| Path | What |
|---|---|
| `summary.json` | commit, host, walk name and SHA-256, the seed (restored or built, seconds), each segment's actions done and the first that failed, the outcome |
| `shots/` | `<segment>-<role>-NN-<name>.png` per `shot`, and `<segment>-<role>-failed.png` |
| `logs/` | `drive.log` (TEXT, CONTROLS, URL and PAGE ERROR lines), `server.log`, `web.log`, `seed.log` when the seed was built |
| `gate.log` | the job's own output, ending with the host's memory peak during the job |

## A walk file

```json
{
  "seed": "rg-texts",
  "segments": [
    {"actions": [{"goto": "/workflows", "shot": "workflows"}], "as": "administrator"},
    {"actions": [{"click": "Neuer Thread", "role": "button"}], "as": "historian", "locale": "de-DE"}
  ]
}
```

A segment runs as its role, `administrator` (Ada Curator) or `historian` (Konrad Quellenfeld,
contributor in RG and texts). A role's first segment opens its browser in the segment's locale
(default `de-DE`); its later segments go on where the last one ended. The actions and their
options are listed at the top of [`frontend/scripts/sandbox/drive.ts`](../../frontend/scripts/sandbox/drive.ts),
the format's one owner. The walk stops at the first action that fails. Files on the asking PC
don't reach the host, so there is no upload action.

## How it works

- **The job** ([job.py](job.py)) declares kind `dmw.sandbox`, its cores and memory, and git
  inputs: the commit, and RG_data's commit when the seed needs it. Nothing names a host. Its step
  starts containers itself, so the fleet places it only where it sweeps Docker.
- **On the host** ([job_body.py](job_body.py)) it takes one of the gate's snapshot slots
  (`gate_runner.snapshot`), so installed packages carry over between jobs, and installs only what
  changed. It stops itself at its deadline (60 min) and on `fleet cancel`.
- **The stack** ([stack.py](stack.py)): MongoDB and mongot from `scripts/mongo_search.py`, capped
  at 1 GiB each, labelled with the job and `--rm`; the server from the repo's local template
  (`scripts/templates/server.toml`) and the web app's dev server, on free loopback ports.
- **The seed** ([seeds.py](seeds.py)): the first job on a host seeds the stack with the repo's own
  recipes and stores it as a snapshot (`mongodump --archive`, the server's data folder, the
  accounts) in `~/fleet/cache/dmw-sandbox/seeds/`. Later jobs restore it in seconds. Its key covers
  the code that writes it (`server/src`, `server/seed`, `tools/rg`, this folder), RG_data's commit
  and the MongoDB image, so every walk at one commit restores and a server change builds it once
  more. A host keeps the newest three.
- **The walk** ([drive.ts](../../frontend/scripts/sandbox/drive.ts)): headless Chromium from the
  pinned playwright-core, signed in through the app's own `POST /api/accounts/sessions`.

## Extend

- **A seed:** add a `SeedRecipe` to `RECIPES` in [seeds.py](seeds.py), naming the repo's seed
  recipes it runs and Konrad's role in each project. A recipe that needs another git source
  brings it as a job input, as RG_data does.
- **An action:** add it to `Step`, `step()` and `run()` in drive.ts, and to its header.
- **A held stack** for interactive walks with connectors on the asking PC is the next shape: the
  same stack and seed, held until cancelled, reached through a fleet forward. It waits for the
  fleet to offer one.
