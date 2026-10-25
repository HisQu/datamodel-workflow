# Stocktake 25 Oct: DMW v2 code structure

Area: code-structure. Read-only and static. Ref: branch `v2` at `df209584f268cb004704ddccce74c3d3cb797fe7`. HEAD had moved during the first
reads, so I froze the inventory at this commit. It stayed HEAD through all data collection. While the report was being written, one commit landed
(`d5b3d0cd`, ResearchSpace write-back, 42 files, +4,005 lines, mostly `data/knowledge/connected_apps` and generated protocol types). It isn't counted here. Everything was read
through git objects (`git ls-tree`, `git cat-file --batch`, `git show`, `git grep`), never from the working tree. Secret files and
`agent-profiles/` were filtered out before caching. Nothing was built, run or tested. Scripts and raw data are in `DMW/.local/structure-2026-10-25/`:
`inventory.py` (blob cache `head-text.json`, `inventory.json`, `analysis.json`, first test sample `sample-tests.txt`), `metrics.py`, `details.py`,
`extra.py`, `last.py`, `static-checks.py` / `schema-check.py` (→ `schema-static-checks.json`), `q1.py`–`q7.py`, `sample2.py` (→ `sample2-tests.txt`),
and outputs in `out-*.txt`. The method and the sections follow the OWL-RS stocktake of the same day (`Harness/notes/2026-10-25-stocktake/code-structure.md`).
Codex started this stocktake and Claude finished it, reusing the same cache.

**Marks.** "Fact" means a count or quote from the named script, command or file at `df209584`. "Inference" is my judgement. Line counts are
`str.splitlines()` of the blob.

## Summary (owner, read this)

1. **The module layering holds, and import-linter checks it.** Every import edge between server modules is one that architecture §4.3 allows (Fact:
   `inventory.py` edges). `server/pyproject.toml` has 20 contracts covering module direction, private internals and 9 external libraries behind ports.
   Unchecked: `pygit2` (named in §4.3 but has no contract), the layers *inside* each module, and the `tools/` packages. 4 of 5 tools
   import server submodules such as `dmw.content.corpus.segmenter`, which the "internals-private" contracts forbid inside the server.
2. **TypeScript has no import-direction rule at all.** Both packages enforce file size (fail above 500), the connector enforces a provider-SDK boundary,
   the frontend checks duplicate class names, and `core_boundary.toml` bans feature terms. Nothing stops features importing `app/`: 103 imports do,
   102 of them `app/appPaths`. The frontend has 27 two-way folder cycles, the connector 6.
3. **The size rule works where it's checked.** There are 0 hand-written TS files over 500 lines (largest 480). Python has no size check, and 17 hand-written files
   are over 500. The worst are `kernel/config.py` (964 at this HEAD; the brief's 995 was an older count) and `content/__init__.py` (906 lines, 406 exported names).
4. **Two god modules come from good rules.** The private-internals contract makes `content/__init__.py` the single door for 162 importers.
   `kernel/config.py` holds 47 settings classes for every module. Inside content, `services/` (39 files) imports 16 sibling sub-packages. In threads,
   `domain` imports the wire protocol (12 imports), and `connector_hub` forms cycles with `domain`, `service` and `persistence`.
5. **Generated code is well marked, but drift is checked only partly on the local gate.** Every generated file names its generator and source. My
   static check found the 5 embedded schema constants equal to their JSON sources. `just check` catches drift for the server-exported JSON schemas and the
   frontend validators only. `openapi.json`, `openapiSchema.ts` and the connector's generated types are diffed only by cloud CI, which doesn't run on push.
6. **Duplication is low inside Python, but there are a few cross-cutting helpers.** There are 5 identical-body pairs in the server and 4 record guards in the connector.
   There are 2 deliberate canonical-JSON forms, plus a third ad-hoc one in `threads/batching/plan.py`. The `sha256:` prefix is built inline in 8 server files, beside the
   kernel helper. `docs/research/tools` holds adapted copies of OWL-RS literature tools.
7. **Tests are mostly spec tests, but a third of the server suite is gated.** In a seeded sample of 40 tests out of 1,787, 36 are spec-backed, 0 are tautological, 3 are weak
   and 1 partly mirrors its fixture. Structural issue: 324 of 952 server tests (95 files) skip unless `DMW_TEST_MONGO_URL` is set.
   `just check` stays green without it, and only `just verify` and the out-of-repo `relay2/gate4.sh` run them. Three seed tests pass vacuously on a missing folder.
8. **Pins are mostly declared once; GTA and QLever aren't.** The ResearchSpace fork digest is declared once and read by its tool. The GTA commit is
   hand-written in two files (server defaults and the connector schema). The QLever digest appears 3 times in 2 compose files, and the digest refresher doesn't cover them.
   The Embedding version is in `tool_wheels.toml` and the `justfile`.
9. **Process tooling sits outside the repo.** `relay2/safe-commit.sh` and `gate4.sh` hard-code host paths. Only `docs/requirements-agent-backbone.md:132–134`
   and Harness notes refer to them, and both already propose moving them. `docs/research` (18.7 MB of 23.5 MB in docs, `meta/` 786 JSON files) is a deliberate
   literature knowledge base, but neither `docs/README.md` nor the root README links to it.
10. **Proposal (§7):** add checks first (Python size ratchet, a `pygit2` contract, a local drift check, non-empty guards), then move-only fixes (`appPaths`,
    split the config package, protocol out of `connector_hub`), then contract changes that need an owner decision (facade shape, `tools/` boundary, gate scope).

---

## 1. Module map and boundaries

### 1.1 Server modules (Fact: `metrics.py`, `q4.py`; architecture §4.2)

| Module (arch) | Files | Lines | Facade `__init__` lines / `__all__` | Fan-in of facade | Notes |
|---|---:|---:|---|---:|---|
| `kernel` (K) | 24 | 4,064 | 5 / 0 (importers use submodules) | `ids` 324, `errors` 262, `refs` 238 | `config.py` 964 lines |
| `accounts` (A) | 56 | 7,393 | 222 / 96 | 73 | |
| `content` (B) | 199 | 33,922 | **906 / 406** | 162 | 16 sub-packages; `services/` 39 files |
| `threads` (C) | 159 | 29,172 | 318 / 147 | — | 18 sub-packages |
| `data` (D) | 59 | 6,366 | 141 / 63 | — | |
| `api` | 115 | 17,794 | 5 / 0 | — | `routes/content` 31 files |
| `seeding` | 13 | 2,793 | — | — | HTTP client of the API |

The containers in arch §4.1 map one-to-one onto `server/`, `frontend/` and `connector/` (Fact). `tools/` holds five reviewed tool packages:
`rg`, `annual-reports`, `text-corpus`, `nrese-check-ab` and `researchspace-config`. The architecture doesn't place them (Inference: they are project
content in the processes-as-data sense, `core_boundary.toml` header).

### 1.2 Edges against §4.3 (Fact: `inventory.py` → `analysis.json`, import counts)

| From → to | Imports | §4.3 | | From → to | Imports | §4.3 |
|---|---:|---|---|---|---:|---|
| content → kernel | 446 | allowed | | api → accounts | 73 | allowed |
| threads → kernel | 313 | allowed | | api → content | 72 | allowed |
| api → kernel | 167 | allowed | | api → threads | 41 | allowed |
| data → kernel | 114 | allowed | | api → data | 12 | allowed |
| accounts → kernel | 113 | allowed | | seeding → content / kernel | 7 / 5 | allowed (contract) |
| threads → content | 83 | allowed | | entry_point → api / kernel | 1 / 3 | allowed |
| threads → data | 2 | allowed | | data → content | **0** | allowed, unused |

**Fact:** no forbidden edge, and no cycle between modules. `exclude_type_checking_imports = false`, so imports under `TYPE_CHECKING` count too. That is strict, and correct.

### 1.3 What the 20 contracts cover, and what they don't (Fact: `q1.py`–`q3.py`, `server/pyproject.toml`)

Covered: module direction (8 contracts), private internals of A/B/C/D (4 `protected` contracts), and libraries behind ports (8 contracts): FastAPI/Starlette/uvicorn,
pymongo/bson, argon2, cryptography, sqlite3, re2, pyoxigraph, and rdflib/pySHACL/pyrudof/reasonable. Each port contract names its allowed adapters in `ignore_imports`.

| Unchecked edge | Evidence (Fact) | Risk (Inference) |
|---|---|---|
| `pygit2` | named in arch §4.3; no contract; used in `content/hosting/mirror.py` and `content/versioning/pygit2_store.py` only | low today; nothing stops a third user |
| Layers inside a module | no `layers` contract. Sub-package 2-cycles: content 8 (e.g. `conflicts↔services`, `model↔process`, `process↔project`), threads 7 (`connector_hub↔domain/service/persistence/events/source_inputs`, `live↔service`, `memories↔service`), accounts 1 (`email↔ports`), api 1 (`mcp↔routes`), kernel 1 (`errors↔ids`, one side under `TYPE_CHECKING`) | domain logic depends on wire types; "stateless domain" (AGENTS.md) isn't checkable |
| `threads.domain → connector_hub.protocol` | 12 imports in 8 files, e.g. `domain/path_rules.py:12`, `domain/turn_entries.py:17`, `domain/recording_mapping.py:20` | the protocol is a value layer living inside the hub package |
| `tools/*` → server internals | `rg`: `dmw.content.corpus.segmenter`, `dmw.content.model.segmentation`, `dmw.kernel.config`; `nrese-check-ab`: `dmw.data.checks.engine`, `dmw.content.process.graph.*`; `annual-reports` and `text-corpus` similar; `researchspace-config` none. `root_package = "dmw"` doesn't analyse `tools/` | the strongest unchecked edge: a server refactor breaks tools silently, and `check-tools` catches it only if the tool's tests cover the import |
| "No module reads another's collections" | no tool checks it | Inference: it is enforced only by the private-internals contracts, indirectly |
| `httpx`, `mcp`, `pydantic_settings` | not listed; `pydantic_settings` only in `kernel/config.py` | low |

### 1.4 TypeScript boundaries (Fact: `eslint.config.js` ×2, `package.json` scripts, `q7.py`)

| Check | connector | frontend |
|---|---|---|
| File size (warn 400, fail 500; `generated/` excluded) | `scripts/check-file-size.mjs` | `scripts/check-file-size.cjs` |
| Provider boundary (ADR-0020: no provider SDK, hosts or wire fields outside `gta/`) | `scripts/provider-boundary.mjs` | — |
| Duplicate `className` strings (≥36 chars, ≥3 uses) | — | `scripts/check-duplicate-patterns.cjs` |
| Feature terms banned in core (`scripts/core_boundary.toml`) | yes | yes |
| Import direction (`no-restricted-imports`, `eslint-plugin-boundaries`, dependency-cruiser) | **none** | **none** |

**Fact (`q7.py`):** frontend has 33 folder groups, 212 cross-group edges and 27 two-way cycles. Most are `app ↔ features/*`: `app` composes the
features (fine), and features import back into `app`. That's 103 imports, 102 of them `app/appPaths` and 1 `app/RequireSession`. `api/invitationsApi.ts` imports
`app/appPaths`, and `api` ↔ `shared` is a cycle. Feature → feature: 43 edges, 122 imports. The connector has 22 groups, 95 edges and 6 cycles (`capabilities↔routes`,
`gta↔runtime`, `hub↔runtime`, `routes↔runtime`, `routes↔turns`, `tools↔turns`).
**Inference:** `appPaths` is a shared routing table that lives in the composition root. Moving it to `shared/` removes almost every upward edge.

### 1.5 Generated code (Fact: first line of each file under `*/generated/`; `package.json` scripts; workflows; `schema-static-checks.json`)

| Output | Generator (owner) | Source | Drift check in `just check` | Elsewhere |
|---|---|---|---|---|
| `schema/connector-protocol/*.schema.json` (2) + `schema/error-codes.schema.json` | `dmw-export-schemas` (`server/src/dmw/api/schema_export.py`) | server Pydantic models, kernel error registry | **yes**: byte-equal, `server/tests/threads/test_connector_protocol.py:153` | `connector.yml:80` |
| `schema/thread-live/*.schema.json` (2) | same | server live models | **yes**: `test_thread_live_schema.py` | `api-schema.yml:57` |
| `schema/openapi.json` | `dmw-export-openapi` | FastAPI app | **no** | `api-schema.yml:57` (cloud only) |
| `connector/src/protocol/generated/` (5) | `connector/scripts/generate-types.mjs protocol` | `schema/connector-protocol`, `schema/error-codes.schema.json` | no (static: 2 schema consts equal) | `connector.yml:80` |
| `connector/src/config/generated/` (2) | `generate-types.mjs config` | `connector/schema/connector-config.schema.json` (hand-written) | no (static: equal) | `connector.yml:80` |
| `connector/schema/gta/` (20) | `connector/scripts/export-gta-schema.mjs` | the pinned GTA's export | `test/gta/gtaContract.test.ts:15`, but `describe.skipIf(!uvIsInstalled())` | — |
| `connector/src/gta/generated/` (20) | `generate-types.mjs gta` | `connector/schema/gta/` | `gtaContract.test.ts:31` (runtime schemas only) | none |
| `frontend/src/api/generated/openapiSchema.ts` (30,242 lines) | `openapi-typescript` (`api:types`) | `schema/openapi.json` | **no** | `api-schema.yml:57` |
| `frontend/src/api/generated/threadLive/*.ts` (4) | `frontend/scripts/generate-live-types.mjs` | `schema/thread-live` | no (static: 2 consts equal) | `api-schema.yml:57` |
| `…/threadLive/validators.mjs` (22,317 lines), `.d.mts` | `generate-live-validators.mjs` | `serverToBrowserSchema.ts` | **yes**: `--check` in `build`, `liveValidators.test.ts:9` | |

**Hand edits:** every generated file has the "Do not edit; regenerate" banner (Fact). The 5 embedded schema constants parse equal to their JSON sources
(Fact, `schema-check.py`). I couldn't prove type-file equivalence without running the generators, so that part is not shown. **Inference:** no sign of hand edits,
but a hand edit to `openapiSchema.ts` or `connectorToServer.ts` would pass `just check`.

### 1.6 Cross-repo contracts and pins (Fact: `git grep` of each value at `df209584`)

| Contract | Declared in (hand-written) | Copies / readers | Once? |
|---|---|---|---|
| GTA commit `8844849e…` | `server/src/dmw/kernel/configuration_defaults.toml:438` (`gta_requirement`, server keys) **and** `connector/schema/connector-config.schema.json:760` (default) | generated `connectorConfigurationSchema.ts:764`; `localSetupTemplate.test.ts` checks the template equals the connector default | **no**: 2 hand-written |
| GTA wire contract | `connector/schema/gta/` (export of the pin) | `src/gta/generated/` | yes; checked only where `uv` is present |
| NRESE (OWL-RS) commit `fcd51225…` | `justfile:196` (`nrese-build` default) | image tag `dmw-nrese:q79-fcd5122` in `justfile:197` **and** `compose.exchange.yml:20`; `docs/demo/2026-10-21/exchange.md` ×4 | commit once; tag twice; local tag, no digest |
| ResearchSpace fork image | `compose.researchspace.yml:8` (`ghcr.io/hisqu/rs-dmw-fork@sha256:fddf86a9…`, "dmw/4.1.0 at 0b34eaf2") | read by regex in `tools/researchspace-config/dmw_researchspace/prepare.py:61` | **yes** |
| QLever image `3ee963c6…` | `compose.exchange.yml:6`, `compose.researchspace.yml:33,46` | docs ×2 | **no**: 3 places. `scripts/refresh_image_digests.py:18` covers only `compose.yaml` and 2 Dockerfiles |
| MongoDB image | `compose.yaml:59` digest | `relay2/gate4.sh` uses `mongo:8.0` by tag | in repo once; the out-of-repo gate differs |
| Embedding | `scripts/tool_wheels.toml` (version `0.5.0`, commit `7144980d…`) | `justfile:25` `embedding_package_version := "0.5.0"`; tool items pin `embedding[…]==0.5.0` (`embed-units.py:35`, `vector-query.py:46`, by design NFR-17); `test_tool_wheels.py:41` asserts the literal | version twice on the build side |

---

## 2. File size

### 2.1 By area (Fact: `q5.py`; `.py .ts .tsx .mjs .cjs .css`)

| Area | Files | Lines | >400 | >500 | Max | Size check |
|---|---:|---:|---:|---:|---:|---|
| `server/src` | 623 | 100,756 | 35 | **12** | 964 | **none** |
| `server/tests` | 268 | 44,954 | 11 | 3 | 573 | none |
| `connector/src` (hand-written) | 138 | 11,873 | 0 | 0 | 357 | fail >500 |
| `connector/test` | 57 | 5,651 | 0 | 0 | 253 | fail >500 |
| `frontend/src` (hand-written) | 696 | 56,962 | 5 | 0 | 480 | fail >500 |
| `tools/` | 138 | 17,164 | 3 | 1 | 512 | none |
| `scripts/` | 10 | 1,928 | 1 | 1 | 692 | none |
| generated (connector + frontend) | 33 | 73,619 | 11 | 11 | 30,242 | excluded, rightly |

**Inference:** the contrast is the clearest result of this stocktake. TS sits under 500 because a check fails, and Python doesn't because nothing does.

### 2.2 Hand-written files over 500 lines (Fact)

`kernel/config.py` 964 · `content/__init__.py` 906 · `scripts/local_setup.py` 692 · `threads/server_host/service.py` 590 ·
`tests/content/test_process_item_checks.py` 573 · `tests/threads/test_batch_runs.py` 529 · `threads/server_host/turns.py` 527 ·
`content/services/project_change_sets.py` 525 · `threads/domain/path_view.py` 520 · `content/versioning/pygit2_store.py` 518 ·
`tools/researchspace-config/stack/store.py` 512 · `content/records/mongo.py` 511 · `content/process/definition_checks.py` 510 ·
`tests/content/process_graph/test_process_shapes.py` 509 · `content/process/graph/item_triples.py` 508 · `threads/preparation/turn_builder.py` 507 ·
`threads/service/runner.py` 507. A further 23 files in `server/src` are between 401 and 500 lines.

**God modules (Fact: `metrics.py` outline, `q4.py`):**
- `kernel/config.py`: 47 settings classes (lines 70–808) for every module, from `ServerSettings` and `AccountsSettings` (277–313) to `ContentSettings` (405–467),
  `ThreadsSettings` (625–675) and `DataSettings`, then 8 loader functions (811–964). **Inference:** it has one concern (configuration) but every owner's section. It splits
  move-only into a `kernel/config/` package with one file per module section and a loader, re-exported from `kernel.config`.
- `content/__init__.py`: no code, 406 re-exported names. **Inference:** this is the cost of `content-internals-private`: one door for 162 importers. It can't shrink
  while the contract allows only the package root (owner question 2).

### 2.3 Crowded folders (Fact: `analysis.json` "crowded"; verdicts are Inference)

| Folder | Files | Verdict |
|---|---:|---|
| `docs/research/meta` | 783 (786 with subfolders) | by design: one JSON per paper key (§6) |
| `server/tests/content` | 65 | flat; doesn't mirror the 16 sub-packages of `content/`. Split by sub-package |
| `server/tests/threads` | 57 | same; split by sub-package |
| `content/services` | 39 | a hub: imports `process` 66, `model` 62, `project` 61, `versioning` 27, `corpus` 22 times; cycles with `conflicts` and `impact` |
| `frontend/src/features/threads/entries` | 36 | one renderer per entry kind; group by entry family |
| `frontend/src/i18n/locales/{de,en}` | 36 each | by design, one namespace per file, mirrored |
| `server/tests/api` | 35 | acceptable |
| `schema/connector-protocol/examples` | 31 | by design, one per message type, enforced by a test |
| `api/routes/content`, `threads/service` | 31 each | split by resource / by use case |
| `content/process` | 30 | borderline |

---

## 3. Duplication (Fact: `metrics.py` exact-body groups, `git grep` of helper names; owners are Inference)

| What | Copies (Fact) | Owner (Inference) |
|---|---|---|
| Identical function bodies (≥3 statements) in `server/src` | 5 pairs: `api/routes/content/curation.py:178` ≡ `review_collaboration.py:228` `_change_set`; `content/corpus/corpus_repository.py:224` ≡ `content/project/project_repository.py:97` `required_blob`; `threads/service/builtin_tools.py:181` ≡ `tool_turn_results.py:368` `_request`; 2 `__init__` pairs | the nearest shared parent; low priority |
| Canonical JSON, storage form | `content/model/canonical_json.py:16`, mirrored in `frontend/src/features/reviews/diff/fieldDiff.ts:123` for diffs | deliberate pair (D-4) |
| Canonical JSON, RFC 8785 wire form | `threads/connector_hub/protocol/jcs.py:23` ≡ `connector/src/protocol/canonicalJson.ts:10`, cross-tested (`test_connector_protocol.py:149`) | deliberate pair |
| Canonical JSON, ad hoc | `threads/batching/plan.py:101`: `json.dumps(sort_keys, separators)`, ASCII-escaped, Python float text | should use `jcs`, but the plan digest is stored and compared (`batches/service/planning.py:158`), so the switch isn't behaviour-neutral (owner question 6) |
| `sha256:` digest string | `kernel/rdf.py:119` `sha256_digest` used by 8 files; 8 more files inline `f"sha256:{hashlib.sha256(…)}"`; 37 prefix sites in server, 24 in connector, 24 in frontend | `kernel/digests.py` (it sits in `rdf.py` today) |
| Record guards (`isRecord`-style) | connector 4 (`gta/jsonRpcConnection.ts:145`, `routes/acp/personalLayer/personalLayerFiles.ts:80`, `tools/outputUploads.ts:78`, `tools/toolIoFormat.ts:78`); frontend 2 (`artifactTables.ts:240`, `fieldDiff.ts:83`) | one per package in its shared folder |
| Literature tools | `docs/research/tools` (8 files) are adapted copies of `OWL-RS/literature/tools` (`docs/research/README.md`, "Catalog and provenance") | a cross-repo copy; one home (Harness?) |
| Shared-checkout commit tool | `relay2/safe-commit.sh` here, `tools/slot/slot.sh` in Harness (`Harness/notes/2026-10-25-dmw-backbone-response.md:27`) | Harness (already agreed there) |

**Inference:** the duplication is small and mostly deliberate pairs, each with a cross-test. Python ↔ TS message shapes are generated from one source, which is the right design.
The frontend's duplicate checker looks only at `className` strings.

---

## 4. Tests

### 4.1 Count (Fact: AST `test_*` functions; regex `it(`/`test(` for TS)

Python: 1,097 test functions (server 952, tools 145). TS: 690 (connector 218, frontend 472). In all, 1,787.

### 4.2 Sample: 40 tests, seeded (`random.Random(20261025)`); bodies in `sample-tests.txt` (12) and `sample2-tests.txt` (28)

Criteria as in the OWL-RS stocktake (spec-tests skill): a test is spec-backed when it states a behaviour and its expected value doesn't come from the code under test.
Quota: Python 26, connector 5, frontend 9.

| Verdict | n | Tests (file:line) |
|---|---:|---|
| **Spec / contract, independent expectation** | 36 | threads: `test_process_mcp_tools.py:295` (exact bound versions recorded), `test_capability_resolution.py:132` (model fact before route fact), `test_runner_decisions.py:90`, `test_change_set_mcp_tools.py:252` (idempotent client key), `test_memories.py:140` (policy per scope, limits), `test_batch_rules.py:199` (ETA, hand-worked 20 s / 40 s), `test_batch_runs.py:313` (F-3 in docstring), `test_source_updates.py:136`, `test_source_inputs.py:126`, `test_memory_cleanup_tools.py:127`, `test_server_host_rules.py:225`, `test_connector_protocol.py:187`. content: `test_versioned_edits.py:98` (hand-counted triples), `test_review_collaboration.py:236`, `test_review_marks.py:122`, `test_vocabulary_types.py:166`, `test_ingestion_items.py:60` and `:141`, `test_corpus_segment_changes.py:126` (reconstruction invariant). api: `test_problem_responses.py:110` (422 without echoing input) and `:132`, `test_health.py:22` and `:47`. setup: `test_mail_setup.py:142` (key never printed). connector: `toolConsent.test.ts:184`, `toolTurns.test.ts:164`, `agentProfiles.test.ts:107` (no values leak), `sourceVersions.test.ts:168` (bounds before any read). frontend: `routeChoices.test.ts:75` and `:122`, `serverConnection.test.ts:23`, `ActionMenu.test.ts:38` (a11y), `answeringState.test.ts:22`, `toolValues.test.ts:16`, `workflowEditing.test.ts:171`, `useApprovalPage.test.ts:20` |
| **Weak assertion** | 3 | `test_dmw_vocabularies.py:42` (`terms >= 3`, `startswith`); `problemResponses.test.ts:35` (checks only `kind`); `test_local_setup.py:187` (a real security contract, checked by splitting `compose.yaml` text) |
| **Partly mirrors its fixture** | 1 | `localSetupTemplate.test.ts:14`: the GTA-default comparison is real; the route lists and URL repeat the template |
| **Tautological** | 0 | — |

**Estimate (Inference, n=40):** tautological 0% (95% Wilson CI 0–9%). Weak + mirror 10% (CI 4–23%). Names state behaviour, fixtures are fictional,
and errors are asserted by `ErrorCode`, not message text. As in OWL-RS, the waste is structural:

### 4.3 Tests that pass while testing nothing (Fact)

| Issue | Count | Where |
|---|---:|---|
| Skipped unless `DMW_TEST_MONGO_URL` is set | **324 of 952** server tests, 95 files | `server/tests/conftest.py:32–40`; `-ra` lists them, the run stays green |
| `just check` doesn't require it; `just verify` does | — | `justfile` `_require-test-mongo` (verify only) |
| Exchange tests (QLever, NRESE, restart) | env `DMW_TEST_QLEVER_URL`, `…_NRESE_URL`, `…_EXCHANGE_RESTART` | set only by `relay2/gate4.sh`, outside the repo |
| Other env-gated skips | `pytest.skip(` 7, `skipif` 2; TS `describe.skipIf` 9, `it.skipIf` 3 (uv/GTA, Hydra, ResearchSpace, API key) | e.g. `gtaContract.test.ts:15` |
| Subset / disjoint checks over `rglob` without a non-empty guard | 3 | `test_rg_seed.py:198` (`<=`), `test_text_corpus_seed.py:91–100` (`isdisjoint`), `test_seed_items.py:66` (pinned ⊆ upcoming). A renamed folder makes each pass |
| Glob-parametrised tests, guarded | — | `test_connector_protocol.py:48` is safe: `:79` asserts the example set equals the message types |

---

## 5. Path handling (Fact: `git grep` counts over `server/src connector/src frontend/src scripts tools justfile`)

| Pattern | Hits | Where |
|---|---:|---|
| `cygpath`, `/mnt/`, WSL translation | 0 | — |
| Host-absolute paths | 3 | `tools/nrese-check-ab/fleet-graphdb{,-daytime,-memory}.toml:67/71` `git = "C:/Users/Johannes/Documents/DMW/v2"` |
| Sibling-folder defaults | 2 | `justfile:117` `../components/RG_data` (overridable by `RG_DATA_DIRECTORY`); `tools/rg/README.md:72` |
| Home directory | 4 | `connector/src/config/paths.ts:20` (the one config helper); `cli/commands/agentsCommand.ts:27,39` call `os.homedir()` directly for the launch cwd |
| Containment checks | — | connector `workspaces/workspaceBoundary.ts` (5 users); Python `is_relative_to` in `scripts/local_setup.py:452`, `tools/text-corpus/…/conversion.py:55` |
| Cross-OS shell | — | `justfile:12–13` sets `sh` and `windows-shell` PowerShell; recipes use `invocation_directory_native()` and `join()` |

**Inference:** the product code is clean. There's one config-path helper per package, there's no OS conversion code, and repo-internal paths are POSIX strings
(`content/versioning/sharded_paths.py`). The path risk sits outside the repo: `relay2/*.sh` hard-code `/c/Users/Johannes/…` (Fact), and the 3 fleet TOMLs tie a
tool to one host. The recorded shared-checkout failures were about index files, not paths (memory `shared-checkout-commits.md:25`: `relay2/h21-index` overwritten, 62717ef7).

---

## 6. Repo top level (Fact: `git ls-tree -r -l`; files / KB)

| Entry | Files / KB | Verdict (Inference) |
|---|---|---|
| `server/` (`src` 633 / 3,780; `tests` 271 / 1,687; `seed` 314 / **8,665**) | | right place. `seed/rg` is 45 files / 7.1 MB of corpus sample data in git |
| `frontend/` (`src` 777 / 5,313; `public` 59 / **4,701**) | | `public/icons` is 8 files / 3.2 MB and `favicon.ico` 401 KB: worth a look |
| `connector/` (`src` 165 / 909; `test` 57 / 289; `schema` 21 / 133; `tool-sdk` 3) | | right place |
| `schema/` | 38 / 1,650 | the cross-package contracts; clear owner (server export) |
| `tools/` (5 packages) | 173 / ~1,055 | reviewed tool items; boundary unchecked (§1.3) |
| `scripts/` | 16 / 83 | setup, distribution, boundary checks, digest refresh; fine |
| `docs/` | 1,864 / 23,473 | `research/` is 18,695 KB of it |
| root: `AGENTS.md`, `CLAUDE.md`, `README.md` (30 KB), `justfile`, 3 compose files, `.github/` (4), `.claude/` (13) | | fine |

**`docs/` (Fact):** `research/wiki` 814 files, `research/meta` 786, `components` 29, `adr` 27, `demo/2026-10-21` 22, then small folders (`carry-over`, `outlines`,
`notes`, `sources`, `mvp2`). `docs/README.md` (42 lines) mentions research 0 times, and the root README links to `docs/research` 0 times.
**`docs/research/meta` is the literature knowledge base by design** (Fact: `docs/research/README.md` layout: "`meta/<key>.json` curated metadata with separate
discovery provenance"; the README counts 745 LIT IDs and 741 canonical records). It has its own entry points (`research/README.md`, `index.md`, the generated
`wiki/Papers by area.md`). **Inference:** it's findable once you're in `docs/research`, but not from the docs index. The folder also holds dated records
(`rg-baseline-chunk-timings-2026-10-20.jsonl`, `rgdata-unified-xml-json.patch`, a baseline manifest), which are records rather than knowledge.

**Process tooling outside the repo (Fact: `ls`, `wc -l`, `grep` over memory, Harness notes and the repo):**

| File (`DMW/.local/relay2/`) | Lines, date | Does | Referred to by |
|---|---|---|---|
| `safe-commit.sh` | 65, 21 Oct | lock-serialised commit of given paths or patches into the shared v2 checkout; hard-codes repo and lock paths | `docs/requirements-agent-backbone.md:132` (move to Harness); `Harness/notes/2026-10-25-dmw-backbone-response.md:27` (merge with `tools/slot/slot.sh`) |
| `gate.sh` | 15, 20 Oct | `git archive HEAD` into `.local/gate`, keeps `.venv` and `node_modules`, runs `just check` | called by `gate4.sh` |
| `gate4.sh` | 14, 20 Oct | `gate.sh`, then Mongo (`mongo:8.0`), QLever and NRESE from `compose.exchange.yml`, then pytest with `DMW_TEST_*` set, then teardown | `docs/requirements-agent-backbone.md:133` ("`just gate` in v2, tracked") |
| scratch: 19 `gate*.log`, 78 `index*` / `h*-index`, `edits*.py`, `apply.py`, `replace.py` | | leftovers of past lanes | memory `shared-checkout-commits.md:25` |

`AGENTS.md` describes the temporary-index procedure in prose and names none of these files (Fact). **Inference:** the only full run of the database and
exchange tests lives in an untracked script, so the repo can't reproduce its own strongest gate.

---

## 7. Target structure (proposal, not executed)

### 7.1 Principles (DMW's AGENTS.md, plus common practice: import-linter `layers` contracts, ESLint `no-restricted-imports` / dependency-cruiser, size ratchets)

- **Keep** the A/B/C/D/K + API layering and the 20 contracts. Add checks before moving code.
- **Size:** one rule for all languages, matching the TS one (warn 400, fail 500), as a ratchet. A checked-in list of today's 17 Python files with
  their counts: nothing new over 500, and a listed file may not grow. The list only shrinks.
- **Layers inside modules:** one `layers` contract per module, with today's violations as `ignore_imports`, so it acts as a ratchet. In threads, move
  `connector_hub/protocol/` to `threads/protocol/`, which imports nothing else in threads. Then `domain → protocol` points downward (move-only).
- **TS direction:** move `app/appPaths` to `shared/routing/`. Then add one `no-restricted-imports` rule: `features/**` and `api/**` must not import `app/**`.
  The connector gets a declared order (e.g. `protocol < config < gta|runtime < tools|turns < routes < cli`), starting as a baseline.
- **`tools/`:** bring the tool packages under import-linter (`root_packages`), allowed to import only the module facades (`dmw.content`, `dmw.kernel.*`)
  or a stated tool SDK surface (owner question 3).
- **Generated code:** one `just check-generated` that runs every offline exporter and generator into a temp folder and diffs against HEAD, locally. GTA is
  excluded because it needs SSH.
- **Pins:** each external contract has one declaring file. Others read it, or a test asserts they equal it.
- **Process tooling:** the gate lives in the repo, and the commit serialiser lives in Harness.

### 7.2 Order of moves (each is its own reviewable commit and doesn't change behaviour; sizes are **estimates**, not measured)

| # | Move | Why it's safe | Size |
|---|---|---|---|
| 0 | Python size ratchet in `check-server` (script + baseline list); `pygit2` contract with its 2 adapters as `ignore_imports` | adds checks only | S: 1–2 h |
| 1 | Non-empty guards in the 3 vacuous seed tests (`assert others`, `assert upcoming_ids`, `assert folder.is_dir()`) | test-only; passes today if the data is there | S: 30 min |
| 2 | `just check-generated`: openapi, schemas, connector protocol and config types, live types, validators; diff only | adds a check; no output changes | S–M: 2–4 h |
| 3 | `appPaths` → `shared/routing/appPaths.ts` (103 import rewrites), then the ESLint rule | `git diff -M` shows the move and import lines only; `tsc` and tests unchanged | S: 1–2 h |
| 4 | `kernel/config.py` → `kernel/config/` package (`accounts.py`, `content.py`, `threads.py`, `data.py`, `server.py`, `loader.py`), with `__init__` re-exporting the same names | move-only; `known_environment_variable_names()` returns the same set (compare before and after) | M: 3–5 h |
| 5 | `threads/connector_hub/protocol/` → `threads/protocol/`; then a threads `layers` contract with the remaining cycles as the baseline | move-only; the schema export is byte-identical (existing test `:153`) | M: 4–6 h |
| 6 | Small dedups: `sha256_digest` → `kernel/digests.py` (re-export from `kernel.rdf`), 8 inline sites; the 3 identical private pairs; one record guard per TS package | identical output strings; existing tests | S each: 1–2 h |
| 7 | Pins: add `compose.exchange.yml` and `compose.researchspace.yml` to `refresh_image_digests.py` `FILES`; a test that the GTA commit in `configuration_defaults.toml` equals the connector schema default; derive the NRESE tag from the commit in one place | a test and script scope only; no pin values change | S: 1–2 h |
| 8 | Test folders mirror source: `server/tests/content/<subpackage>/`, `server/tests/threads/<subpackage>/` | `pytest --collect-only -q` lists the same node IDs, apart from the path prefix | M: 3–4 h |
| 9 | `docs/README.md` links `research/README.md`; dated records move from `docs/research/` to a `records/` subfolder | docs only | S: 30 min |
| 10 | Bring `gate4.sh` into the repo as `just gate` (pinned Mongo digest, no host paths), as `requirements-agent-backbone.md:133` already proposes; `safe-commit.sh` goes to Harness | adds a recipe; `just check` unchanged | M: 0.5 d |
| 11 | Needs an owner decision first: the `content` facade shape (Q2), the `tools/` boundary (Q3), the gate scope (Q4), splitting `content/services`, `api/routes/content` and `threads/service` by use case | design note → owner → move-only commit | L |

Steps 0–3 and 9 touch no product logic. Steps 4–8 are move-only and need `just verify`. Step 11 changes contracts, so per AGENTS.md it goes to
`docs/open-questions.md` first. I'm read-only, so I haven't filed it.

### 7.3 Fields an architecture manifest would need for DMW (schema-neutral)

| Field | DMW content today | Where it lives now |
|---|---|---|
| Components | id, path globs, arch reference (A/B/C/D/K, API, seeding, connector, frontend, `tools/<name>`), owner | arch §4.1–4.2; owner is implicit |
| Layers and allowed dependencies | from → allowed targets; "public surface only" flag; type-checking imports count | `server/pyproject.toml` (Python only) |
| Public surface | facade module(s) per component | `protected` contracts |
| External libraries behind ports | library → allowed adapter modules | 9 `forbidden` contracts with `ignore_imports` |
| Concept bans | forbidden terms, imports and patterns, with exact-line exceptions and reasons | `scripts/core_boundary.toml`, `connector/scripts/provider-boundary.mjs` |
| Generated outputs | output glob, generator command, sources, drift-check command, where the check runs (local / cloud / skipped), "never hand-edit" | file banners, `package.json`, workflows |
| External contracts and pins | name, kind (git commit, image digest, package version, schema export), the one declaring file and key, readers, refresh command, consistency check | scattered (§1.6) |
| Size thresholds | warn/fail lines per language; folder fan-out (~20); baseline exceptions with reason and owner | TS scripts; AGENTS.md prose |
| Gate profile | commands per gate (`check`, `verify`, `gate`); required env (`DMW_TEST_MONGO_URL`, exchange URLs); allowed skips | `justfile`, `relay2/gate4.sh` |
| Out-of-repo dependencies | path, purpose, owner, retirement target | `requirements-agent-backbone.md:132–134` |
| Docs entry points | index per question, knowledge bases | `docs/README.md` (incomplete) |

---

## 8. What worked (keep it)

- **import-linter as the boundary of record.** 20 named contracts that cite §4.3, `exclude_type_checking_imports = false`, and port contracts that list each allowed
  adapter. The real edges follow the architecture exactly, and the allowed but unused `data → content` edge shows the modules aren't over-coupled.
- **A size check that fails.** TS has 0 hand-written files over 500 lines. The same script, ported to Python, is the cheapest big win.
- **Concept-level boundaries** (`core_boundary.toml`, the ADR-0020 provider boundary) with exact-line exceptions and a reason on each.
- **Generated code with provenance.** Banners name the generator and source. Server exports are byte-tested locally. The validators carry a `--check` in `build`.
  The Python ↔ TS wire digest has a cross-language test (`test_connector_protocol.py:149`).
- **Tests:** 36 of 40 sampled are spec-backed, with behaviour names, fictional data, and assertions on error codes rather than message text.
- **Pins with one home:** the ResearchSpace fork digest is declared once and read by regex. The Embedding commit is in one TOML with its reason.
- **No path hacks** in product code: no `cygpath`, no WSL code, and one config-path helper per package.

## Questions for the owner

1. **Python file size: how strict?**
   - (a) A ratchet: nothing new over 500, no growth without a reason.
   - (b) A hard cap now, with 17 splits first.
   - (c) Advisory, as today.

   **Recommendation: (a).** It matches the TS rule, and TS shows that it works.
2. **The `content` facade (906 lines, 406 names):**
   - (a) Keep one package root.
   - (b) Allow a few named public sub-facades (e.g. `dmw.content.corpus`, `dmw.content.process`) and change `content-internals-private` to match.
   - (c) Keep one root, but generate `__init__` from per-area lists.

   **Recommendation: (b)**, via an open question first. It changes a boundary contract.
3. **What may `tools/` import from the server?**
   - (a) Only the module facades, checked by import-linter.
   - (b) A small, stated tool SDK surface.
   - (c) Anything, as now.

   **Recommendation: (a)** now; consider (b) once the tools stabilise.
4. **Which gate runs the 324 MongoDB tests and the exchange tests before a push?**
   - (a) `just check` requires `DMW_TEST_MONGO_URL`.
   - (b) As now: `verify` before commit, `check` before push.
   - (c) A tracked `just gate` (today's `gate4.sh`) before push.

   **Recommendation: (c).** It's already proposed in `requirements-agent-backbone.md`.
5. **Pins:**
   - (a) One root pins file that the server defaults, the connector schema and the `justfile` read.
   - (b) Keep the declarations where they are, plus consistency tests.

   **Recommendation: (b) now, (a) when the manifest schema lands.**
6. **The batch plan digest** uses its own JSON form (`threads/batching/plan.py:101`) and is stored as `scope_digest`. Should it switch to RFC 8785?
   - (a) Yes, with a plan format version.
   - (b) Keep it, and document it as a third canonical form.

   **Recommendation: (a)**, after the MVP rows that use batches are signed off.
7. **`docs/research` (18.7 MB; its tools are copies of OWL-RS's):**
   - (a) Keep it in v2 and link it from `docs/README.md`.
   - (b) Move the literature base and its tools to one place shared with OWL-RS.

   **Recommendation: (a) now. (b) is a Harness-level question.**
