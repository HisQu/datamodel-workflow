# Real-engine exchange acceptance (Q-79)

Fictional fixtures only. These targets are disposable and bind to loopback. Never
point these tests at a shared or production repository: they replace named graphs.

## Builds and official setup

- QLever: official `adfreiburg/qlever:latest`, resolved on 2026-10-20 to
  `sha256:3ee963c632eca979f708e5e93aa8fc6ca3c7f3dfcc0078774c4f78f3ad620e56`;
  `qlever-server --version` reports `8317448`. The compose file pins that digest.
  The image contains the CLI and index/server binaries. We build a one-triple
  fictional bootstrap index, then serve it with `--persist-updates` (the binary
  equivalent of `PERSIST_UPDATES = true`) and a fictional access token.
  [Official image](https://hub.docker.com/r/adfreiburg/qlever),
  [setup](https://docs.qlever.dev/quickstart/),
  [update API](https://docs.qlever.dev/update/),
  [persistence configuration](https://docs.qlever.dev/qleverfile/).
- NRESE: [Krarilotus/OWL-RS](https://github.com/Krarilotus/OWL-RS), version 0.1.0,
  source `fcd512258ecbc43f50c0fed91e95220a3c83d6e1` (development branch
  `refactor/engine-v2`). Build its own Dockerfile as `dmw-nrese:q79-fcd5122`.
  Upstream's `images.yml` supports publishing `ghcr.io/krarilotus/nrese`, but a
  workflow's tag is not evidence of a published release: this run builds source.
  Its image selects on-disk storage under `/var/lib/nrese/data`; our named volume
  retains its WAL and checkpoints. We select `owl2-rl` and a union default graph.
  [Pinned API docs](https://github.com/Krarilotus/OWL-RS/blob/fcd512258ecbc43f50c0fed91e95220a3c83d6e1/docs/ops/http-api.md),
  [configuration](https://github.com/Krarilotus/OWL-RS/blob/fcd512258ecbc43f50c0fed91e95220a3c83d6e1/docs/ops/config-reference.md),
  [DMW protocol](https://github.com/Krarilotus/OWL-RS/blob/fcd512258ecbc43f50c0fed91e95220a3c83d6e1/docs/integration/datamodel-workflow.md).

Both accept Graph Store `PUT ?graph=` with an N-Triples body; PUT replaces the
graph. QLever uses the server root and `Authorization: Bearer …`; NRESE uses
`/dataset/data`. SPARQL query/update endpoints are QLever's root and NRESE's
`/dataset/sparql`, with `application/sparql-query` or `application/sparql-update`.
No exporter content-type, authentication or graph-name change was needed.

## Repeat the acceptance

From `v2`, with Docker and the installed server dependencies:

```powershell
just qlever-up
just nrese-build
just nrese-up
# Wait for QLever's ready log and NRESE's GET /readyz before testing.
docker run -d --name dmw-exchange-test-mongo -p 127.0.0.1:27029:27017 mongo:8.0
$env:UV_NO_SYNC = '1'
$env:DMW_TEST_MONGO_URL = 'mongodb://127.0.0.1:27029'
$env:DMW_TEST_QLEVER_URL = 'http://127.0.0.1:7019'
$env:DMW_TEST_QLEVER_TOKEN = 'fictional-exchange-token'
$env:DMW_TEST_NRESE_URL = 'http://127.0.0.1:7020/dataset/data'
$env:DMW_TEST_EXCHANGE_RESTART = '1'
uv run --no-sync --directory server pytest tests/data/knowledge/test_real_exchange.py -v -rs
just qlever-down
just nrese-down
docker compose -f compose.exchange.yml down --volumes
docker rm -f -v dmw-exchange-test-mongo
```

`nrese-build` defaults to the pinned upstream commit. Its optional `source` argument
can use a local checkout for development; then record that checkout's actual commit
and dirty state instead of claiming the pinned build. Initial source compilation
can take several minutes. Images and build caches are retained for reuse.

The tests capture only their explicit environment flags before pytest clears DMW
configuration. Without the target flags they skip with the variable to set;
exchange tests also need the disposable MongoDB flag. Docker startup and restart
are outside `just check`. Restart requires its own opt-in and checks the fixed
local endpoint before restarting the corresponding compose service.

## Evidence and limits

On 2026-10-20, all three real-engine tests passed with both target URLs and
`DMW_TEST_EXCHANGE_RESTART=1`. Both containers restarted during
the run. The knowledge-data suite without target flags passed 36 tests and
skipped the three real-engine tests with explicit setup messages. Ruff and mypy
pass for the new test module. NRESE's locally built image ID is
`sha256:789bddfa744ce2f4166d4bcedfe17d95b70ba9e35793bf53f48d858da399d6fc`
(`docker image inspect`, Docker's containerd image store).

`test_real_release_exchange` creates an accepted fictional extraction and an
immutable dataset release through DMW services. The production package builder
and `DatasetExporter` port send its assertion, provenance and release metadata
graphs. It compares unchanged push receipts, counts each named graph, joins source
segments to the generating model through explicit `GRAPH` clauses, restarts when
requested and repeats the query. It then sends a changed graph containing one
triple, verifies the old triples are gone, and restores the original package.
It also inserts a stale fact through each engine's SPARQL Update endpoint and
proves that another exporter push removes it.
This last step exercises adapter replacement; it does not mutate a stored DMW
release. A new release keeps its own version metadata graph by design.

The isolated NRESE reasoning test negotiates `dmw-store-check/1`, pins the build,
semantics and schema hash, and asks for a fictional unsatisfiable class. This is
API compatibility evidence, not a replacement of DMW's embedded `CheckEngine`.
NRESE's draft endpoint currently offers RL consistency and EL unsatisfiability,
SHACL Core and asserted ASK/SELECT queries. It is not full DL draft checking and
does not yet match DMW's SHACL-SPARQL, inferred queries or CONSTRUCT/DESCRIBE checks.

Beyond DMW's RL closure, NRESE documents DL classification and realisation, QL
existential query rewriting, completeness-qualified DL answers, maintained
inferences on commit and explanation services. Its separate classification API
uses DL engines; the isolated draft contract remains narrower. Those broader
claims are upstream capabilities, not all exercised by this acceptance run.
An adapter must map unsupported, incomplete, timeout and failed outcomes into
DMW's check result types and must never treat them as a pass.

ResearchSpace was not part of this run. Its default-graph policy remains a separate
deployment question; the acceptance uses explicit named graphs.

## Verification and cleanup

The final real-target run passed all three tests in 6.26 seconds. The 36 existing
knowledge-data tests, new-module ruff/mypy checks, frontend checks (320 tests),
converter checks and live Codex ACP probe also passed. `just verify` was run with
a disposable MongoDB. The final retry passed server lint, formatting, typing and
import contracts, then finished with 692 passing tests, 15 failures, 164 setup
errors and three skips. The shared configuration acquired a `[threads.batches]`
section during the run; the already imported settings model rejected it as extra
input. Earlier retries stopped at unrelated shared-checkout lint/type errors.
A separate connector check failed in its ACP
timeout fixture (`acpTurnRoute.test.ts`); the live Claude probe failed because its
OAuth session expired and could not refresh. The full gate is therefore not green.

Both exchange containers, their named volumes and network, and the owned test
MongoDB with its anonymous volumes were removed. About 201 MiB of allocated test
data was reclaimed (measured with `du` before removal). Images and build caches
were kept for reuse. No other container or volume was touched.
