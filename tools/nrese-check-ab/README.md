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
| GraphDB Free (internal) | `graphdb.py`: OWL 2 RL with consistency checks; query entailed subclasses/equivalents of `owl:Nothing`; seed SHACL-SPARQL and prepare/rollback probes |

Cases (`cases.py`, `fixtures.py`): the RG project's model rebuilt from the server's seed, the
same with the historians' taxonomy as data, the DMW library's process graph, and fictional
fixtures whose RL and DL answers are known by construction. Nothing here reads a database,
a user record or a secret.

## Running it

Build the NRESE image from a checkout of its repository at the commit under test (no registry
tag is assumed; `docker build` of its `Dockerfile`, as `just nrese-build` does for the exchange
image), then, from this folder:

The harness speaks the draft-check protocol `store-check/1` with semantics `nrese:draft-check/2`,
so it needs an NRESE build from OWL-RS `8db7db374` on (ADR-0049 binds DMW to that name). Under
`draft-check/2`, `logical_consistent` is the RL and DL verdict together; the measured tables of
21 Oct describe `draft-check/1`, where it was RL alone.

```
uv run --no-sync --project ../../server python -m dmw_check_ab --image IMAGE --out OUTDIR --repeats 5
uv run --no-sync --project ../../server python -m dmw_check_ab.closure_diff --image IMAGE --case rg-model
```

`--case ID` (repeatable) picks cases. The harness starts containers named `dmw-h27-nrese-*`
and removes them when each arm ends; it never touches another container. Run it when the
machine is quiet: memory is the scarce resource and the times are only as good as the
conditions listed in `results.md`.

## Running it on the fleet

Measurement runs go to a fleet host, not the shared Windows PC (docs/research/2026-10-21-nrese-check-ab.md,
AB-8 and AB-9). Since 21 October the fleet refuses a Docker job unless every container its steps start
is started in the step itself (`docker run …`, not inside a script) with `--memory` and `--cpus` equal to
the job's `requires.ram_gb` and `requires.cores`, so containers stay inside the host's memory envelope.
Write the arms' `docker run` lines into the job's steps accordingly.

## Checks

The third engine has a separate entry point so it can reuse a licensed fleet host without
requiring GraphDB for ordinary A/B runs. **Internal, not for publication.** On office-pc:

```
python -m dmw_check_ab.graphdb --license-path /home/krarilotus/nrese-bench/licenses/graphdb.license --out OUTDIR
```

Image: `ontotext/graphdb:11.5.1`. The harness never reads the license. Docker mounts it
read-only at `/license/graphdb.license` and passes `-Dgraphdb.license.file` to Java.
One CPU, 1536 MiB heap, 3 GiB container, serial requests (Free permits two concurrent
queries). It removes its own container, volumes and repositories. The server stays warm;
each case gets a fresh repository. Load+reasoning excludes startup, repository creation,
client N-Triples conversion and cleanup. Rejected loads cannot supply a classification;
an HTTP error without consistency evidence is a failure, never an inconsistent verdict.
There is no DL classifier in this arm. The OWL 2 RL unsatisfiable-class query is deliberately
not supplemented with DMW's rules, so missing answers remain visible.

Use `--functional` outside the host's 16:00–06:00 timing window: it omits all timing figures.
The SHACL repository has the `empty` ruleset to match the seed's `inference: none`.
It stages matching library data in a transaction, requests `PREPARE`, saves the response,
then rolls back with `DELETE` and checks that the committed triple count did not change.
A tiny SPARQL control also probes message interpolation, a valid rollback and a named-graph
target. Raw responses accompany `graphdb.json`; a failed probe is not a SHACL pass.

`graphdb_daytime.py` runs DMW, stock GraphDB, GraphDB with DMW's additional queries,
and both NRESE routes serially in one job. The fair variant imports the actual
`UNSATISFIABLE_CLASS_RULES` and uses the identical SPARQL DMW submits after materialization
(three original queries plus the intersection rule from `ff5f737d`). Stock results measure
a default configuration, not GraphDB's ceiling. `fleet-graphdb-daytime.toml` records the
owner's one-run daytime permission. It uses shareable placement, one CPU and 3 GiB per
container, reuses the verified host-cached NRESE binary read-only and labels the measurements
**daytime, shared host, indicative**. It never opens a host-wide timing window.

`graphdb_memory.py` measures the five larger cases with the same limits and NRESE cache.
It uses a fresh GraphDB container per case and variant, recording cgroup `memory.current`
after startup and repository creation, plus lifetime `memory.peak` before/after the check.
Fresh containers avoid cumulative peaks and the cgroup reset's same-file-descriptor rule.
The container's read-only reset probe and optional `jcmd 1 GC.heap_info` output are retained;
no GC is forced or diagnostic package installed. Peaks include startup and probe overhead.
`memory.json` preserves byte counts and memory.stat's anonymous/file/kernel split. GraphDB
is a resident server: idle memory remains charged with no check running; heap cap 1536 MiB.
NRESE's cgroup totals accompany the existing process-RSS peaks; these metrics are distinct.

```
uv run --no-sync --project ../../server ruff check
uv run --no-sync --project ../../server ruff format --check
uv run --no-sync --project ../../server mypy
uv run --no-sync --project ../../server pytest
```

(`just check-tools` does not run them yet; adding the four lines to `check-tools` is for the
owner of the `justfile`.)
