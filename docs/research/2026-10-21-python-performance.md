# Python performance: measured paths and replacement priorities

**ID:** PERF-PY-2026-10-21. **Lane:** h18. **Date:** 2026-10-21.
**Measured source:** `8f42be744d8a46b1f858dfb6f2912630e03f0601`, archived from HEAD
into `.local/h18/snapshot`. No production code was changed.
The archive's Git PAX comment identifies this commit; the shared checkout moved between
the initial inventory and the archive command.

Johannes asked whether Python is a bottleneck before replacing performance-intensive
parts ([verbatim](../sources/johannes-intent-2026-10-21.md), “On moving the API tool loop
into GTA”). The answer is **yes for the current SHACL execution path; no evidence supports
replacing the Python server as a whole**. Corpus access also needs attention, principally
because it repeats whole-corpus work. Native libraries already do much of the RDF work.

## PERF-1: conditions and interpretation

- Windows 11 Education `10.0.26200`; Ryzen 7 7800X3D, 8 cores / 16 logical processors;
  Samsung 980 PRO 2 TB SSD; 63.15 GiB visible RAM, about 6.8 GiB free at inventory time.
  Other agents and containers were active. This was neither an idle machine nor a
  constrained-RAM acceptance test. Some small trials overlapped corpus fixture writes.
- CPython 3.13.3, 64 bit; rdflib 7.6.0, pySHACL 0.40.1, pyoxigraph 0.5.12,
  reasonable 0.4.4, pygit2 1.20.1, pymongo 4.19.0, pydantic 2.14.1.
  The existing interpreter supplied dependencies; `sys.path` selected snapshot sources.
  No shared environment was synced or modified. A disposable target directory supplied
  RapidFuzz 3.14.6 for experiments, not the tool's separately pinned 3.14.1 runtime.
- Only `dmw-h18-mongo`, loopback port 27071, Mongo 8, was used. WiredTiger's configured
  cache was 0.25 GiB. Its observed RSS was 136.7 MiB, **not a measured peak**. The
  Windows application RSS figures exclude Mongo, Docker/WSL, Node and model processes.
- `perf_counter` measured wall time; `process_time` measured application CPU across its
  threads. RSS is the largest working-set sample at 10 ms intervals, including both
  stage endpoints; very short spikes can be missed. CPU resolution is about 15.6 ms.
  Memory belongs to the whole process, including retained objects from preceding stages.
- Engine cProfile ran inside the native worker, not just the HTTP caller. Other profiles
  covered matching, corpus reads and serialization. Profiled times are diagnostic, never
  substituted for ordinary timers. Cumulative profile times overlap and must not be added.
- The real FastAPI application used the repository's `tests/seeding/in_process.py`, its
  fictional curator, disposable Mongo records and real Git repositories. Git fsync was
  **off**, as in that fixture; these are not production durability timings.
- RG library/history/items were loaded unchanged. The corpus was empty and the eight
  saved Thread recordings were excluded because their matching source documents are not
  in the archive. The model checks still include the seeded few-shot RDF, six competency
  questions and pinned library checks. This is **not a reproduction of the 551 s recipe**.

## PERF-2: measurements

Seconds below are unprofiled unless explicitly marked. RSS is MiB. Repeats share warm
application caches. Single measurements are observations, not statistical confidence bounds.

| Operation and scope | Wall s | CPU s | Peak sampled RSS MiB |
|---|---:|---:|---:|
| Library seed, including its history | 70.504 | 59.594 | 198.3 |
| RG seed, including history; exclusions above | 80.171 | 72.547 | 278.4 |
| Full RG check API, model plus process, repeat 1 | 43.039 | 41.641 | 282.9 |
| Same, repeat 2 | 44.144 | 43.000 | 283.1 |
| Same, repeat 3 | 45.004 | 43.156 | 283.7 |
| Conflict API, warm existing head, three repeats | 0.110–0.401 | 0.109–0.375 | 274.6–282.5 |
| Actual RG class-label edit: conflict computation, cold | 0.330 | 0.313 | 109.6 |
| Same label edit, two warm repeats | 0.166–0.168 | 0.156–0.172 | 109.4–110.6 |
| Parse/canonicalize all RG ontology modules and build term cards | 0.033 | 0.031 | 71.5 |
| Ten new terms against RG's 228 existing terms | 0.099 | 0.109 | 71.5 |
| Same workload against ten replicated RG term sets, 2,280 targets | 0.793 | 0.781 | 72.6 |
| Triple set difference, 2,638 triples, ten removals, 100 repetitions | 0.0054 | 0.016 | 71.6 |
| Seed export, all current RG items with history | 11.046 | 7.141 | 281.6 |
| Fictional corpus: write 72,070 documents through the Git adapter | 669.353 | 114.844 | 196.3 |
| PC lexical BM25 tool kernel, 10,000 fictional text units | 0.184 | 0.188 | 39.6 |
| PC term tool ranking kernel, ten quotes × 20,000 fictional term records | 13.927 | 12.922 | 58.6 |

The actual label-edit conflict trial read the full RG item set and produced one finding.
It used in-memory record persistence, **no head report and no base regression check**.
The HTTP trial includes Mongo persistence but revisits an already checked head. Neither
means that a cold conflict check requiring a new baseline model run costs 0.17 seconds.
The two PC-tool rows execute the committed script functions with an SDK stub under
CPython 3.13. They exclude connector launch/transfer and the production tool's pinned
3.12 environment. Term ranking uses two candidate forms and one trigger per record;
20,000 records is its declared maximum, not RG's current vocabulary size.

The corpus and export fixtures below use fictional data, not a new run over RG text.

| Full-scale corpus operation | Wall s | CPU s | Peak sampled RSS MiB |
|---|---:|---:|---:|
| Write 57,326 modified documents plus 626 additions | 430.268 | 89.969 | 176.7 |
| Read and decode all 72,696 stored documents | 140.075 | 29.703 | 196.9 |
| Plan an unchanged 2,000-document upsert after state is loaded | 0.100 | 0.094 | 200.8 |
| First review page, 500 changed rows | 1.928 | 1.406 | 209.0 |
| All 116 review pages, 57,952 rows exactly once | 323.625 | 181.000 | 210.7 |

| Segment comparison / replacement control | Wall s | CPU s | Peak sampled RSS MiB |
|---|---:|---:|---:|
| Read both stored versions and compare all 57,952 changed documents | 551.912 | 59.047 | 172.7 |
| Repeat comparison of one loaded short pair 57,952 times | 2.339 | 2.313 | 64.9 |
| Common-prefix replacement, 100,000 characters × 100 comparisons | 0.561 | 0.531 | 159.0 |

The complete stored-version comparison visited 173,856 descendant segments. Its 59 s
of CPU in 552 s of elapsed time contrasts with the 2.34 s in-memory short-pair control.
The control is not identical to every stored document, but it rules out short-span
hashing alone as an explanation for the observed wait. Reuse decoded immutable blobs,
read only the requested pair/page, and investigate Git/OS storage behavior before
considering a Rust segment-diff implementation. Repacking and read caches were not
benchmarked as interventions. The optional final full-state cProfile pass was stopped
after these timers completed; the completed page profile supplies the corpus diagnosis.

| Export kernel / adapter, 100,000 fictional quads in ten graphs | Wall s | CPU s | Peak sampled RSS MiB |
|---|---:|---:|---:|
| Group quads and produce canonical N-Quads plus TriG | 0.639 | 0.641 | 143.0 |
| Directory exporter, package already built | 0.414 | 0.438 | 139.1 |
| Graph Store exporter, package already built, local HTTP stand-in | 0.733 | 0.734 | 203.2 |

The files held 13,677,780 N-Quads bytes and 10,278,189 TriG bytes. The adapter timer
includes serialization per graph and the stand-in's native Oxigraph ingestion in the
same process. It excludes production dataset verification, target persistence, network
distance, QLever indexing and actual NRESE execution. Subsecond adapter costs here do
not establish subsecond full-extraction exports. Avoiding unused output formats can
save allocations; no alternate serializer's speedup was measured. The package profile
shows Python character-by-character escaping as a cost, repeated for the two formats.

A separate Mongo-backed entry-repository fixture held 10,000 fictional messages of
1,000 characters each. Three indexed 100-entry reads plus typed decoding took
0.00330–0.00356 s (CPU rounded to 0–0.016 s); an unbounded 10,000-entry read took
0.485 s, 0.422 CPU s. End-of-read RSS was 191.6 versus 253.9 MiB, respectively,
**not separately sampled peaks**. This tests one unforked log's storage/decoding,
not the API, fork traversal, compaction or a model's tokenization/provider context.

The upsert-planning timer excludes state loading and request construction/validation.
The 323.625 s review traversal excludes fixture creation and segment comparison. Its
profiled page traversed 72,070 old file entries and parsed 57,952 changed-row IDs just
to return 500 rows. Native Git object lookup and page-blob reads were also substantial.
This is mixed Python traversal/sorting and Git/storage work, not simply slow hashing.
An immutable comparison index can remove 115 of 116 repeated global scans/sorts; that
is an operation-count bound, **not a measured 116× end-to-end speedup**.

## PERF-3: why the check run is slow

The three full API runs spent 33.54–34.26 s in the model engine and 9.17–10.32 s in the
process engine. The model held 3,832 asserted triples and 5,710 triples after closure;
the process graph held 2,877 asserted triples. The pure ontology term-card graph is
smaller: 2,638 triples, 228 declared terms. These counts describe different inputs.

The profiled model run made **950 SHACL-SPARQL evaluations**. Its two shape checks used
82.41 s of 83.95 s profiled runtime; SPARQL parsing alone accumulated 45.46 s. Shape
queries are parsed repeatedly for individual focus nodes. After query preparation was
cached, rdflib's Python join/filter/context-graph evaluation became the main cost.
This is an interpreter/library execution problem amplified by per-focus-node work,
not a Mongo wait, provider request, Git transport or OWL reasoner's language.
In the full-context cached profile, the six CQ handlers accumulated 0.008 s and the
native reasoner bridge 0.006 s. Those are diagnostic profile figures, not separate
unprofiled latency measurements.

The diagnostic profile exceeded the normal 60 s engine budget. Later checks correctly
returned `cannot_run`; this was profiling overhead, not a passing full profiled run.
The comparative experiments below used a 600 s diagnostic budget and completed all ten
model checks, including the six questions and both consistency checks.

### Measured alternatives, without changing production code

| Same reconstructed RG model request | Wall s | CPU s | RSS MiB | Evidence |
|---|---:|---:|---:|---|
| Current path, real bound reference and change-context graphs | 32.906 | 31.469 | 173.3 | All ten checks pass |
| Same request, bounded prepared-query cache | 10.483 | 9.891 | 181.1 | Identical complete report; 945 cache hits, five misses |
| Cached baseline in native-backend comparison process | 11.068 | 10.375 | 125.4 | All ten checks pass |
| Existing pySHACL Oxigraph backend, guarded default graph | 2.755 | 2.656 | 128.4 | Identical complete report; 24 engine/context tests pass |

The reconstructed request reads the seeded project's main Git tree, pinned library model
checks, and `model_context_graphs` against its first parent. It includes the actual
reference taxonomy graph and trigger-property context. It is a model-engine comparison,
not the full HTTP/process/persistence path. An earlier empty-context control improved
25.113 s to 1.262 s; **that 20× figure must not be used for the real RG request**.

**Cheapest first step:** prepare the five recurring queries once per run, keyed by query
text and namespaces; keep focus-node bindings separate. The measured model gain is 3.1×,
about 22 s saved. If everything else stayed equal, the 44 s API path would approach
22 s. That API estimate is an inference, not an end-to-end result. Test cache scope and
prepared-algebra reuse before enabling it across concurrent workers.

**Stronger small replacement:** this installed pySHACL already supports an Oxigraph
backing store. Loading checked triples into its default graph and references into named
graphs, while refusing pySHACL's default-union switch, gave the 2.755 s result. That is
about 12× faster than the 32.906 s current model path. No Java or new Rust engine is
needed for this experiment. It uses pySHACL's internal graph adapter, so the pinned
version and adapter behavior need explicit coverage before adoption.

A naive backend switch took 4.778 s and happened to give the same RG report, but failed
**three of 24** engine/context tests: reference terms became validation targets and plain
patterns saw context triples. The guarded variant passed all 24. Do not trade those
semantics for speed. Neither backend trial establishes behavior for every possible shape,
nor a low-RAM limit. RSS was similar in the paired native trial, not demonstrably lower.

## PERF-4: inventory and diagnosis

All paths are under `server/src/dmw/` unless stated otherwise.

| Path | What actually runs; likely limiting factor | Cheapest response |
|---|---|---|
| `data/checks/engine.py`, `shapes.py`, `check_graphs.py` | rdflib parsing and in-memory graphs; pySHACL with inference, advanced features and JavaScript disabled. SHACL-SPARQL takes the rdflib path today. | Prepared queries first; evaluate the measured guarded Oxigraph adapter. |
| `check_graphs.py`, `consistency.py` | `reasonable.PyReasoner` materializes OWL 2 RL in native Rust. Python converts its returned triples into rdflib, filters bookkeeping and runs consistency queries through Oxigraph. | Keep it for the measured graph. At scale avoid repeated graph copies and list materialization; benchmark larger ABoxes before engine replacement. |
| `competency_questions.py` | SPARQL uses native Oxigraph, not rdflib's query evaluator. Bounded result iteration and Python finding construction follow it. | No rewrite justified here. Profile individual expensive questions on full extraction data. |
| `content/rdf/{canonical_graphs,triple_diff,oxigraph_syntax}.py` | Native Turtle parsing/RDFC-1.0, Python blank-node component grouping, set difference and changed-triple sorting. | Set difference is already cheap at RG model size. Cache canonical module versions; test pathological blank-node components separately. |
| `content/conflicts/{conflict_checker,term_changes,item_usage}.py` | Two model versions; changed-term signatures; connected-item reads; duplicate checks; optional baseline checks. Python scans plus Git I/O; a missing baseline inherits SHACL cost. | Reuse immutable model/index caches and baseline reports. No separate language replacement now. |
| `content/candidates/lexical.py`, `services/candidate_matching.py` | New terms × same-kind existing terms × all label/local-name pairs; pure-Python Jaro–Winkler and repeated normalization. Not every existing pair is compared. | Precompute normalized names; block candidates only with recall tests. Native scoring is a scale option, subject to compatibility below. |
| `content/corpus/{import_input,import_planning,corpus_repository}.py`, `services/corpora.py` | JSON/Pydantic, segmentation, Git blob writes, Mongo item locations/search indexing. Each chunk reads/parses the whole old corpus and rebuilds its key map. | Index keys/blob IDs and read changed documents; batch record writes; retain immutable-version correctness. Faster Python cannot remove repeated whole-corpus work. |
| `services/corpus_change_set_reads.py`, `corpus/segment_changes.py` | Every document page recomputes all changed files, sorts them, and lists the old corpus; only page bodies are decoded. Segment comparison hashes spans; text replacement scans common prefix/suffix in linear time. | Reuse a bounded comparison index/cursor for immutable commit pairs. Do not restore quadratic general-purpose text matching. |
| `seeding/{process_seeding,saved_run_seeding,seed_export}.py` | Serial HTTP client, history replay, checked proposals/merges, item reads and provenance/history walks. | Reduce duplicate checks and batch immutable item/provenance reads. Keep history and pin verification. |
| `data/knowledge/services/{datasets,exports}.py`, `exporters/{directory,graph_store}.py` | Build/verify package quads in Python; sorted/deduplicated N-Quads and TriG byte copies; sequential graph PUTs. Directory output feeds QLever indexing; Graph Store PUT supports QLever/NRESE. | Avoid building unused formats, stream/chunk large packages, bound parallel independent PUTs if target semantics allow. Target indexing/query/reasoning is external. |
| `content/services/term_alignments.py`, `term_alignment/{context_graphs,alignments}.py` | Bound taxonomy Turtle, new-term/imported-module differences, mapping cards and trigger evidence; alignment rules are the expensive library SHACL above. | Fix that shared query path; cache parsed reference vocabularies by immutable blob/version. Do not replace curator semantics with fuzzy scoring. |
| `content/process/{definition_checks,flattening}.py`, `services/process_graphs.py` | Python definition/pin/cycle/depth checks; process RDF generation; pySHACL/process questions. Existing caches retain up to 20,000 item versions and 64 graphs. | Reuse the caches. Measure byte usage, not just entry counts, before increasing their limits on a low-RAM server. |
| `api/mcp/{endpoint,tools/process_items}.py` | Resolve item, JSON/Pydantic serialization, log the tool call, then enforce result size. The 624,102-byte taxonomy exceeds the default 100,000-character MCP result cap. Tool input has a separate 262,144-byte inline cap. | Search and page the reference by term/card. This is an interface/context budget, not slow Python. An earlier campaign's 413 is not a latency benchmark. |
| `threads/{persistence/entries,service/log,service/runner}.py` | Mongo indexed `(thread_id, number)` ranges, Pydantic entry decoding, fork ancestry; bounded UI reads. Runner calls `read_path(thread)` without a limit before preparation/compaction. | Keep keyset paging; bound/select context before loading long histories. Retaining fewer old entries or memories does not make unbounded reads free. |
| `server/seed/library/items/tools/{embed-units,vector-query,lexical-match,match-term-candidates}.py` | PC-side tools, not server inference. Embedding/FAISS use native model libraries through `embedding`; BM25 tokenizes/counts in Python; term matcher already uses native RapidFuzz `WRatio` plus rdflib reference parsing. | Reuse embedding indexes/models; cache reference parses/BM25 candidate statistics. Measure cold model load, encoding and transport separately before any rewrite. |

The connector is Node. Moving its API tool loop into GTA concerns orchestration and
duplication; it does not remove the server SHACL work measured here. Model encoding,
provider latency, connector traffic, QLever indexing and NRESE/OWL-RS execution were
not measured as if they were Python interpreter time.

### Matching compatibility and scale

The profiled small matching workload spent 0.171 s of 0.231 s in 6,540 Python
`jaro_winkler` calls; normalization accumulated 0.041 s. Caching normalization reduced
an ordinary run from 0.099 to 0.079 s. A positive-match fixture cloned ten named RG
classes under fictional IRIs and returned 24 proposals: 0.099 s normally, 0.093 s with
normalization cached, 0.016 s in a native scoring trial.

**The native trial changed the answer.** DMW boosts prefixes even for low Jaro scores,
unlike usual thresholded Jaro–Winkler. Using native Jaro plus DMW's prefix formula still
differed on 2,541 of 9,156 tested name pairs and changed the proposal report. An earlier
zero-proposal fixture's equal output was therefore not compatibility evidence.
Do not silently substitute RapidFuzz. Preserve the current algorithm in PyO3 only if
exact behavior is required and large workloads justify it; otherwise review the intended
scoring behavior and thresholds first. Ten new terms × 2,280 targets took 0.793 s;
growth follows added terms, targets, names and string lengths. This is a future scale
issue, not the present 44 s wait.

The PC term tool is a separate workload: at its 20,000-record cap, ten quotes took
13.927 s even with native `WRatio`. Profiling one quote found **40,002 regex compilations**:
`edge_match` builds candidate-specific boundary expressions and churns the regex cache.
A paired trial replacing them with prefix/suffix and Unicode word-character checks on
the already normalized single-line inputs reduced 12.345 s to 1.501 s, about **8.2×**.
Its rankings were identical, with zero discrepancies on 50,007 additional boundary probes.
This is not a general multiline regex replacement. Precompute normalized forms and keep
only the best three candidates as further proposals. The BM25 probe completed in 0.184 s
for 10,000 short units; it does not establish performance on 32 MiB of text.

## PERF-5: scale, evidence limits and priority for Johannes

1. **Now: SHACL query execution.** A CPU-heavy 43–45 s interactive check is material.
   Trial a run-local prepared-query cache, then the guarded existing native adapter.
   Keep exact findings, severity, context isolation and native-thread ownership.
2. **Now and at full corpus size: repeated corpus scans and storage waits.** Use the
   corpus evidence above to improve access patterns before changing language. The
   72,070-document Git write spent only 114.844 CPU s in 669.353 wall s. Python CPU
   cannot explain most of that wait; filesystem/native calls, scheduling and competing
   I/O were not separated. Do not claim a Rust rewrite yields the wall/CPU ratio.
3. **Now: bounded reference tools and Thread reads.** Prevent huge model context and
   whole-history loads. Search/page the taxonomy. This is independent of execution speed.
4. **Many users: admission, reuse and memory.** The default engine runs one request at a
   time. At today's costs, concurrent independent users queue for tens of seconds each.
   Do not solve that by adding many 283 MiB application working sets on a small server.
   Caches must be bounded by memory and immutable input/version, including library pins,
   context graphs and engine version. Preserve per-request outcomes and provenance.
5. **Full RG extraction: package size and engine boundaries.** Full ABox size is not
   demonstrated by this 3,832-triple model. Current input limit is 200,000 triples;
   closure limit is 1,000,000; one already-running check can exceed the 60 s budget.
   The reasoner builds its returned list before the closure-size check. Use partitioned
   checks and explicit instance-vs-model scope before raising limits.
6. **Later: QLever / NRESE / OWL-RS.** QLever is a candidate for large read/query work;
   NRESE/OWL-RS is a Rust engine candidate where its actual supported semantics fit.
   Require identical workload, entailment, findings and provenance tests plus wall/CPU/RSS
   on full ABox data. No new comparison of those engines ran here; **no numerical gain
   is established for either**. Neither automatically replaces SHACL or DMW review rules.
7. **At large vocabulary size: remove repeated PC boundary-regex compilation.** The
   measured string-boundary trial saved about 11 s per ten quotes at the tool's cap,
   without replacing native `WRatio`. Verify normalized-input and ranking behavior before
   adopting it. This is a cheaper change than introducing another native scorer.
8. **Later: native server matching / PyO3.** Only after scale measurements and the compatibility
   decision above. Native scoring can be faster, but the measured fast trial was not
   equivalent. A language rewrite does not fix all-pairs complexity.
9. **No action now: triple set difference, current term-card parsing, warm conflict
   bookkeeping, already-native CQ SPARQL and OWL reasoning.** Keep profiling when input
   shape or scale changes. No Java-based replacement is proposed.

The seed's engine timers account for 49.53 of 70.50 s in the library stage and 52.18 of
80.17 s in the RG stage. Check improvements therefore have a real seeding opportunity,
but the whole 150.68 s run cannot be multiplied by the model-only speedup. The historical
[551 s load](../demo/rg/ontology-move-phase-2.md) also converted/imported its sample and
replayed saved Threads; it did not measure interpreter time. The prior full-corpus run
in [the RG walkthrough](../demo/rg/README.md#import-speed-evidence) consumed 4,910.668 s
of seed processes including an interrupted attempt and idempotent resume. Its request
timings are not CPU profiles or a clean uninterrupted-load benchmark.

## PERF-6: reproduction, verification and disposal

The scratch harness used existing production functions and repository fixtures:

```text
git archive --format=tar HEAD -> .local/h18/snapshot
Mongo: dmw-h18-mongo, 127.0.0.1:27071, mongo:8, 0.25 GiB WiredTiger cache
TestClientTransport + running_application; seed_libraries; seed_processes
read_process_seed(seed/rg, without_saved_runs=True); corpus empty
POST /content/change-sets/{latest-merged-id}/checks and /conflict-checks, three times
export_items(selection=all, with_history=True)
check_request_for + pinned library checks + model_context_graphs for engine comparisons
```

The corpus fixture used RG's committed segmentation rules and fictional short entries:
`Fictional petitioner {i}.`, a grant/refusal line and an unchanged line. UUID item IDs
stayed stable. Old count 72,070; modify 57,326; add 626; retain 14,744; new count 72,696.
`document_changes` was called at offsets 0, 500, …; every changed row was counted.
`compare_document_segments` read both stored versions for every changed document.
These counts reproduce M3-2's scale, not its historical text distribution. The prior
actual RG result—57,952 changed documents, 116 pages, 1,098.32 s including import and
proposal—is recorded in [content.md](../components/content.md#as-built-segment-changes-and-bounded-review-m3-2-2026-10-20).
It was not relabeled as a new h18 measurement.

Existing targeted tests on snapshot code: **57 passed in 73.33 s** across check engine,
conflicts, candidates, segment changes, seed export and dataset/export integration.
Experimental prepared-cache adapter: **24 passed in 0.45 s** for engine/context tests.
Experimental guarded native adapter: **24 passed in 0.35 s**; its unguarded predecessor
had three failures, retained above as evidence. No complete `just verify` or live ACP
provider run was needed for this documentation-only change; neither is claimed.

Unmeasured: actual full RG text import/diff in this lane, the full 551 s recipe with its
sample/recordings, full extraction ABox, real QLever/NRESE target cost, PC embedding/model
load, many-user load and hard low-RAM behavior. No user database, secret files, real
Threads or external provider calls were accessed. All speedup choices remain proposals.

**Question for Johannes:** should the current handwritten matching scores be preserved
exactly, or should native-library scoring become the intended behavior? Proposal: leave
matching unchanged now; address SHACL/corpus/context costs first, then decide with a
curated positive/negative term-pair fixture and reviewed thresholds.

**Disposal, partially blocked:** removed `dmw-h18-mongo` and both anonymous volumes;
its data held **210,613,347 logical bytes (200.9 MiB)** immediately before removal.
Removed the archive, **52,029,440 bytes (49.6 MiB)**. Total measured payload removed:
**250.5 MiB**. The scratch tree initially held 194,291,577 logical bytes in 136,142
files; about **135.7 MiB in 136,141 files remains** under
`C:\Users\Johannes\Documents\DMW\.local\h18\`, including the snapshot, fictional Git
repositories, exports and diagnostic files. Automatic approval review rejected both
recursive deletion and a checked file-by-file/empty-directory cleanup as **“blocked by
policy”**. That remaining cleanup could not be completed in this session.

Allocated filesystem blocks, container logs and physical Docker VHD shrinkage were not
measured. The shared Mongo image and shared dependency caches were retained; no Docker
prune ran. All owned benchmark processes ended. Only this report is committed; nothing
was pushed.

## PERF-7: after the corpus, cache and Thread-read changes (2026-10-21)

**Lane:** h21. Johannes approved fixing the heaviest paths by algorithm and batching
([verbatim](../sources/johannes-intent-2026-10-21.md), "Python performance"). Same machine
and the same kind of fictional corpus fixture as PERF-6 (fixed item IDs, RG's segmentation
rules), run by `.local/h21/bench_corpus.py`. Git fsync is **off**, as in PERF-2, except
where a row says otherwise.

| Operation | Before wall s | Before CPU s | After wall s | After CPU s | After RSS MiB |
|---|---:|---:|---:|---:|---:|
| Write 72,070 new documents through the Git adapter | 669.353 ¹ | 114.844 | 3.477 | 2.109 | 209.1 |
| Same, serialisation included | 450.660 ² | 113.969 | 5.434 | 4.063 | 209.1 |
| Same write with Git fsync **on** | not measured | | 4.100 | 1.125 | |
| Write 57,326 modified plus 626 added documents | 430.268 ¹ | 89.969 | 3.085 | 1.844 | 211.6 |
| First review page, 500 changed rows | 1.928 ¹ | 1.406 | 1.100 | 1.094 | 155.1 |
| All 116 review pages, 57,952 rows exactly once | 323.625 ¹ | 181.000 | 5.351 | 5.234 | 149.1 |
| Read both versions and compare all 57,952 changed documents | 551.912 ¹ | 59.047 | 13.783 | 13.656 | 186.9 |
| Corpus state for planning an import chunk, per chunk | 140.075 ¹ ³ | 29.703 | 0 (index kept) | 0 | |
| Same, first chunk only (index built cold) | | | 8.584 | 8.328 | 193.4 |
| Plan an unchanged 2,000-document upsert, state loaded | 0.100 ¹ | 0.094 | 0.075–0.083 | 0.078 | 189.1 |

¹ PERF-2, h18's measurement on `8f42be74`. ² h21's own rerun of the old code
(`5814bbb4`) with the same harness; its page and comparison stages were not rerun.
³ Before, every import chunk read and decoded the whole stored corpus to find its keys.

The Git trees are unchanged: the `documents` tree of both corpus versions has the same ID
before and after (`32b0d6ea…` and `1e736f9b…`), and `git verify-pack` accepts the packs.

### What changed

- **Blob packs** (`content/versioning/blob_pack.py`). A commit with 512 or more new files
  writes their blobs as one Git pack (v2, whole objects, no deltas) and its index, instead
  of one loose file each. Blob IDs, trees and commits stay identical; trees and commits
  are still written by libgit2. The index is written in Python, so the server needs no
  Git binary (its image has none). Each file is synced before it is renamed into place,
  the index last; a pack stays below 2 GiB. The 669 s were filesystem work per loose
  object, not Python: 115 CPU s.
- **Import index** (`content/corpus/import_indexes.py`). Planning an import needs each
  stored document's key, item ID and blob ID, not its text. They are read once per corpus
  version and kept for at most four versions and 200,000 documents in all; after a commit
  the index advances from the plan. A seed's chunks therefore no longer re-read the whole
  corpus. Document bodies are read only when a segmentation change must re-cut kept
  documents. Keys name the collection and the immutable commit, so concurrent imports
  still plan against their own head.
- **Review index** (`content/corpus/review_indexes.py`). The sorted changed-file list and
  counts of an immutable commit pair are computed once and reused by every page (at most
  four pairs, 200,000 changes in all). Tree listings read raw tree entries instead of
  opening every blob object.
- **Batched record writes.** Item locations are inserted 1,000 at a time; repeats are
  ignored, so a resumed seed stays idempotent, and other errors still fail.
- **Seed chunks** are streamed rather than split into a list of all lines first.
- **Check-result cache** (`content/services/check_result_cache.py`). A report is reused
  only for the same engine identity (the engine instance; its description and limits once
  the engine names them as `cache_identity`), the same scope (version,
  base and library pins) and a request with the same bytes: model, data, shapes, questions,
  expected answers and context graphs. Identical concurrent requests share one run, and a
  cancelled caller does not cancel the others. Reports with `cannot_run` results are not
  kept. At most 32 reports and 8 MiB. Every caller still records its own check run.
- **Thread search pages.** `search_threads` takes an `offset` and returns `next_offset`;
  titles come first, then entries, each hit on one page. The caller's own Thread is
  excluded in the query, so it no longer shortens a page. Entry hits read only the search
  fields, not whole payloads. `read_thread_entries` was already bounded (at most 41
  entries of 2,000 characters) and is unchanged.

### Verification

On a snapshot of `dc897a04` plus these changes, with a disposable MongoDB: the server suite
passed (1,197 tests), as did ruff, mypy, import contracts and the web app. Earlier, on
`c17a06f4`, core boundary, distribution, connector and tools passed too. On `0b7e39d0`
the static checks and the content, seeding and check tests were run again.

**Seed acceptance** (snapshot of `c17a06f4`). On an empty database: `just seed-rg`'s two
steps, 573 s, exit 0 (phase 3's last recorded run took 679 s on an earlier HEAD; not a
controlled comparison).
Exported again, every file equals the seed byte for byte; only `provenance.json` differs,
naming the new server's change sets.

### Not measured

The check-result cache saves a whole run on a repeat (PERF-2: 43–45 s for RG) but no
end-to-end figure was taken. Mongo time of the batched writes, a full-text RG import and
the 37-minute `seed-rg-full` were not rerun.
