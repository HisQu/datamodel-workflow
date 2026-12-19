# Setup verification: a fresh clone, following the README

Run on 2026-10-19 on Johannes's Windows 11 PC, for the new root [README.md](../README.md)
and `justfile`. Goal: a literal reader gets from an empty folder to a tool turn on both
setup paths. Fictional data only (`ada.curator@example.invalid`).

## What was run

- **Code:** `git clone --branch v2` of `origin/v2` at `b5b7ba8d` into
  `%TEMP%\dmw-verify`, outside the working checkout. The new setup files were not pushed
  yet, so these four were copied in from the working checkout: `README.md`, `justfile`,
  `scripts/local_setup.py`, `compose.yaml`. Nothing else was changed in the clone.
- **Tools already on the PC:** Git 2.42, uv 0.9.17, Node 24.19, npm 11.17, just 1.43,
  Docker Desktop (Engine 28.5). No native MongoDB: on Path A, `just db-start` started the
  container `dmw-mongo` instead. The native MongoDB install and the WSL/Docker Desktop
  install commands were checked for correct package IDs (`winget show`), not run.
- **Ports:** 5173 was taken by another agent's dev server, so Path A used the README's
  override: `just web_port=5191 server_port=8091 mongo_port=27091 configure-local`.
- **Path B** used its own compose project name: `COMPOSE_PROJECT_NAME=dmw-setup-verify`.
- **Browser steps** (first administrator, pairing approval, the Thread) ran in T3's
  preview browser. Seeding read the password with `--password-stdin` through the recipe's
  pass-through flags, since no one could type at the prompt.

## Path A, no Docker (MongoDB in a container)

| Step | Recipe | Result | Time |
|---|---|---|---|
| A1 | `just check-prerequisites` | all `ok`; MongoDB "not running; `just db-start` starts it" | 2 s |
| A2 | `git clone` | done | 4 s |
| A3 | `just install` | `uv sync` and both `npm ci` passed | 38 s (warm package caches) |
| A4 | `just configure-local` (then with port overrides) | wrote `.local/dmw/`, printed token; second run kept the token; `git status` clean | 1 s each |
| A5 | `just db-start` | container started and answered; second run: "already answers" | 3 s (image present) |
| A6 | `just server` | `Application startup complete.`, `/api/health/ready` = ready | 2 s |
| A7 | `just web` | Vite ready on 5191, API forwarded | 1 s |
| 1 | `just setup-token`, app `/setup` | administrator created, signed in, "Server connected" | |
| 2 | `just seed-mvp1 …` | `Items: 41 added`; second run `0 added, 41 already there` | 4 s |
| 3 | `just seed-mvp2 …` | **failed on `origin/v2`**, see problem 1 | |
| 4 | `just connector-status`, `connector-pair`, `connector-run` | `claude-code (user profile): ready`; paired after **Approve pairing**; connected | 4 s + approval |
| 5 | Thread "Build the annotation guideline", Go live with claude-code | tool ran on the connector in 71 ms, proposed a change set | |
| | `just reset-local-data` | first run left `.local/dmw/data` behind (problem 2, fixed); then clean | 3 s |
| | `just db-stop` | container stopped | 1 s |

Wall clock from clone to the finished tool turn: about 5 minutes.

## Path B, Docker Compose

| Step | Recipe | Result | Time |
|---|---|---|---|
| B1 | `just check-prerequisites docker` | all `ok` | 2 s |
| B4 | `just configure-local docker` | origin `http://127.0.0.1:8080`, token in `compose.env` | 1 s |
| B5 | `just up` | built both images (dependency layers rebuilt, base images cached), all three containers healthy; `setup_open: true` | 30 s |
| 1 | app `/setup` on 8080 | administrator created (the page came up in German, the browser's language) | |
| 2 | `just seed-mvp1 …` | `Items: 41 added` | 3 s |
| 4 | `just connector-pair`, `connector-run` | paired, connected | |
| 5 | same Thread | tool ran in 77 ms, proposed a change set | |
| | `just down`, `just reset-local-data` | containers removed; then volumes removed | 10 s |

Wall clock from `just up` to the finished tool turn: about 2 minutes. On a PC without
the base images, the first `just up` downloads about 1 GB and takes several minutes.

## Checks

`just check` in the clone passed in 120 s: server (ruff, format, mypy, import rules,
483 tests passed, 105 MongoDB integration tests skipped as documented), web app (197
tests, build), connector (117 tests, build), `tools/rg` (27 tests) and
`tools/annual-reports` (30 tests). The new `scripts/local_setup.py` passes the server's
ruff rules and `mypy --strict`.

## Problems found

1. **`just seed-mvp2` fails on `origin/v2` (not a setup bug).** `--with-prepared` and
   seeds without `corpus/` exist only as uncommitted work in the main checkout
   (`server/src/dmw/seeding/`, `server/README.md`, `server/seed/annual-reports/README.md`).
   On `origin/v2` the command stops with "unrecognized arguments: --with-prepared", and
   without the flag with "seed\annual-reports\corpus\segmentation.json" missing. The
   recipe matches the uncommitted code; it works once that work lands. Not fixed here.
2. **Fixed: `reset-local-data` left the content repositories behind on Windows.** Git
   writes object files read-only, and the delete ignored the error. It now clears the
   flag and retries, and a real failure is reported.
3. **Fixed: `rg-convert` and `reports-convert` resolved relative paths to a Cygwin-style
   `/tmp/...` path on Windows.** They now use `invocation_directory_native()`.
4. **Fixed in `compose.yaml`: Path B had no way to create the first administrator.** The
   compose file set no setup token, so `/setup` was closed. The server container now
   reads `.local/dmw/compose.env`, which `just configure-local docker` writes; the file
   is optional, so plain `docker compose up` still works.
5. **README wording, fixed:** the setup form asks for the password twice; the app follows
   the browser's language.

## Not covered

- Native MongoDB, WSL and Docker Desktop installs, and the macOS and Linux commands.
- The interactive password prompt of the seed command (the run used `--password-stdin`).
- `just open` (it opens the PC's default browser) and `just reports-convert` (it
  downloads the annual reports). `just rg-convert` ran on the converter's test fixture.
- An agent turn with a model: the tool turn needs none.

## Clean-up

Stopped every process the run started (server, web app, connector and their children),
removed the `dmw-mongo` container and volume (210 MB), the compose project's containers,
network and volumes, the connector keys for both origins, the clone (1.6 GB, mostly
`node_modules` and `.venv`) and the logs: about 1.8 GB freed. Kept for reuse: the images
`dmw-setup-verify-server` (366 MB), `dmw-setup-verify-web` (53 MB) and `mongo:8.0`, and
the uv and npm caches.
