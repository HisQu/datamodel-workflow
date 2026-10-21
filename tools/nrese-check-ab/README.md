# Check-engine A/B harness: DMW against NRESE

A dev and benchmark tool, not product code. It runs the same graphs through DMW's embedded
check engine and through NRESE, compares the answers and the cost, and writes Markdown tables.
Johannes approved it on 2026-10-21
([verbatim](../../docs/sources/johannes-intent-2026-10-21.md)); the results and what they mean
are in [docs/research/2026-10-21-nrese-check-ab.md](../../docs/research/2026-10-21-nrese-check-ab.md).

## What it compares

| Arm | What runs |
|---|---|
| DMW `engine` | `EmbeddedCheckEngine.run_checks` on a request with the consistency and unsatisfiable-classes checks only (`dmw_runner.py`), one process per repeat |
| DMW `phases` | the same steps by hand with a clock between them |
| NRESE draft | `POST /api/v1/draft-check`, operation `reasoning`, and an `ASK {}` query on the same data as the load-only probe (`nrese_draft.py`) |
| NRESE repository | `PUT /data` through the RL commit gate, then `GET /classification` (OWL 2 DL) (`nrese_repository.py`) |

Cases (`cases.py`, `fixtures.py`): the RG project's model rebuilt from the server's seed, the
same with the historians' taxonomy as data, the DMW library's process graph, and fictional
fixtures whose RL and DL answers are known by construction. Nothing here reads a database,
a user record or a secret.

## Running it

Build the NRESE image from a checkout of its repository at the commit under test (no registry
tag is assumed; `docker build` of its `Dockerfile`, as `just nrese-build` does for the exchange
image), then, from this folder:

```
uv run --no-sync --project ../../server python -m dmw_check_ab --image IMAGE --out OUTDIR --repeats 5
uv run --no-sync --project ../../server python -m dmw_check_ab.closure_diff --image IMAGE --case rg-model
```

`--case ID` (repeatable) picks cases. The harness starts containers named `dmw-h27-nrese-*`
and removes them when each arm ends; it never touches another container. Run it when the
machine is quiet: memory is the scarce resource and the times are only as good as the
conditions listed in `results.md`.

## Checks

```
uv run --no-sync --project ../../server ruff check
uv run --no-sync --project ../../server ruff format --check
uv run --no-sync --project ../../server mypy
uv run --no-sync --project ../../server pytest
```

(`just check-tools` does not run them yet; adding the four lines to `check-tools` is for the
owner of the `justfile`.)
