# NRESE against DMW's check engine: an A/B on reasoning

**ID:** NRESE-AB-2026-10-21. **Lane:** h27. **Date:** 2026-10-21.
**Measured:** DMW `c48eda4c` (its check engine, `server/src/dmw/data/checks`, is unchanged since
`940a951a`); NRESE `37263eb9` (engine-v2), built from a `git archive` of that commit with its
own `Dockerfile` into the local image `dmw-h27-nrese:37263eb9` (`sha256:980771e798d4…`).
No production code was changed. The tool is [tools/nrese-check-ab](../../tools/nrese-check-ab/README.md).

Johannes approved the harness ([verbatim](../sources/johannes-intent-2026-10-21.md), “NRESE
check-engine A/B harness”). It answers the NRESE agent's assessment
(`Desktop/Harness/notes/2026-10-21-dmw-check-engine-assessment.md`, §5): a bounded HTTP A/B on
approved RG inputs, with RL parity and DL compared explicitly. It covers **reasoning only**:
consistency, unsatisfiable classes and closure size. It does not cover SHACL or competency
questions (AB-6).

## AB-1: Method

| Arm | What runs |
|---|---|
| DMW `engine` | `EmbeddedCheckEngine.run_checks` on a request that asks only for the consistency and unsatisfiable-classes checks (pySHACL on Oxigraph is the SHACL setting, unused here). A fresh Python process per repeat; wall and CPU time inside the process, peak working set of the process. |
| DMW `phases` | The same steps by hand with a clock between them (parse, closure, store load, the 8 consistency rules, the 3 unsatisfiable-class rules). |
| NRESE draft | `POST /api/v1/draft-check`, operation `reasoning`, profile `owl2-rl`, model as `schema` and data as `data`, hashes pinned. An `ASK {}` query on the same triples is the **load-only probe**. |
| NRESE repository | `PUT /data` into the default repository (the RL commit gate), then `GET /classification` (OWL 2 DL). Gives the server's own clock for RL and DL, and DL consistency. |

**The draft route has no switch between RL and DL.** One reply carries the RL verdict
(`logical_consistent`, the inferred count) and the DL classification's unsatisfiable
classes. So “RL parity” reads `logical_consistent` and the counts; “DL mode” reads
`unsatisfiable_classes` (draft) and `consistent` and `unsatisfiable` (repository).

**Inputs.** Both sides get the same triples: the harness parses the Turtle with rdflib,
as DMW's engine does, and sends N-Triples.

| Case | Triples | What it is |
|---|---:|---|
| `rg-model` | 1,907 | The RG project's model, rebuilt from the seed's items as PERF-3 did: six ontology modules and DMW's terms vocabulary. |
| `rg-model-with-taxonomy` | 8,332 | The same plus the historians' taxonomy **as data**. A stress input: in a check run the taxonomy is a context graph and is never reasoned over (checks.md TA-2). |
| `library-process-graph` | 2,660 | The DMW library's items as the process graph, with the process vocabulary. |
| 16 fictional fixtures | 1 to 14 | One per OWL 2 RL false rule, an inferred clash, RL- and DL-visible unsatisfiable classes, a DL-only inconsistency, a consistent control. Each has its RL and DL answer by construction (`fixtures.py`); DMW's tests hold the RL answers. |
| 2 chains | 399, 899 | A subclass chain of 100 or 250 classes with 200 or 400 individuals: the closure grows to about 25 and 132 thousand triples. |

**Not reproduced: PERF-3's 3,832 triples.** The checked-in seed's `main` holds 1,907 model
triples; PERF-3 measured an earlier `main` (before the ontology move). The `.local` folder
with PERF-3's request is gone, and no script for it is in the repository. The
context graphs and the change context of that request are not rebuilt either, because they
are never reasoned over.

**Conditions.** Windows 11, Ryzen 7 7800X3D (PERF-1's machine), 16 logical processors, Docker
Desktop. Other agents were active, so times compare the arms within one run and are not
benchmarks. NRESE ran in a fresh container per case and arm (`--memory 6g`, CPUs not limited,
in-memory store, `NRESE_REASONING_MODE=owl2-rl`, query timeout raised to 900 s), so its
process high-water mark (`VmHWM` of PID 1) belongs to that arm alone; its CPU is that
process's user plus system time. DMW: 5 repeats, median wall and CPU, highest peak. NRESE
draft: 5 calls on one server, the median (the first is cold; the repository arm runs once, cold).
The NRESE draft reply carries no timing, so the **store build and load** is the probe call's
time, and **reasoning plus classification** is the reasoning call minus the probe (both include HTTP
and JSON). Build id as the server reports it: `nrese-server 0.1.0 nrese:draft-check/1`, with
no revision, because the image build sets no `NRESE_BUILD_REVISION`.

## AB-2: Answers

All 21 cases ran on all arms; no arm failed. The per-case table is in the tool's
`results.md`; this is its content.

**Consistency by the OWL 2 RL rules (RL parity).** DMW and NRESE agree on every fixture,
including the eight false-headed rules DMW checks and the inferred clash (18 of 18 right each against
the known answer), and on `rg-model` and the library graph (consistent). They disagree on
one real input: **AB-3 a**.

**Unsatisfiable classes.** Judged against the known answer on the 8 fixtures that are
consistent in DL, 5 of which hold an unsatisfiable class:

| Fixture | Known | DMW (RL) | NRESE draft | NRESE repository |
|---|---|---|---|---|
| two disjoint superclasses | `C` | `C` | `C` | `C` |
| `C ≡ A ⊓ B`, A and B disjoint | `C` | none | `C` | `C` |
| `C ⊑ A ⊔ B`, C disjoint with both | `C` | none | `C` | `C` |
| `C ⊑ ∃p.A ⊓ ∀p.B`, A and B disjoint | `C` | none | `C` | `C` |
| `C ⊑ ≥2 p ⊓ ≤1 p` | `C` | none | `C` | `C` |
| three controls (no unsatisfiable class) | none | none | none | none |

NRESE is right on 8 of 8; DMW on 4 of 8. The union, existential and cardinality cases are
what the assessment expected: beyond RL. The intersection case is not: it is
RL-visible (`scm-int`), and DMW misses it because `reasonable` 0.4.4 derives
`C ⊑ D` and `D ⊑ C` from the `equivalentClass` axiom but not `D ⊑ A` and `D ⊑ B`. This is
a gap in DMW's closure, recorded in the harness tests as a known gap.

**DL consistency.** One fixture is inconsistent in DL and not in RL (an individual of the
existential case's unsatisfiable class). **Only the repository route finds it.** DMW says
consistent, as RL cannot see it. The draft route also says consistent, because its
`logical_consistent` is computed from RL violations alone (assessment §3); its reply does not
carry the DL classification's `consistent`. Against the known answer: DMW 1 wrong, NRESE
draft 1 wrong, NRESE repository 0 wrong.

**An inconsistent graph makes every class unsatisfiable.** On the 9 fixtures that are inconsistent in RL the
draft route lists 0 to 3 unsatisfiable classes, in the four that declare classes: all of
them (`A`, `B`, …), where DMW lists none. That is correct DL semantics (an inconsistent
ontology entails everything) but useless as a finding; an adapter must not show that list
when the graph is inconsistent. The repository route does not classify an RL-inconsistent graph,
because the commit gate refuses the load.

**Closure size.** The counts never match, and the difference is explained by closure
content, not by missing inferences (`closure_diff`, bnode-free triples):

| Case | DMW closure (kept) | NRESE all triples | In both | Only DMW | Only NRESE |
|---|---:|---:|---:|---:|---:|
| `ok-small` | 5 | 47 | 5 | 0 | 42 |
| `rg-model` | 1,788 | 2,475 | 1,779 | 9 | 696 |
| `closure-chain-100` | 25,050 | 25,683 | 25,050 | 0 | 633 |

Only-NRESE triples are: reflexive schema axioms (`C ⊑ C`, `C ≡ C`, `p ⊑ p`, `p ≡ p`: 189,
62, 61 and 61 on `rg-model`), `rdfs:domain` and `rdfs:range owl:Thing` for properties
without one (149 and 99), `rdf:type owl:Thing` and a few typings of datatypes (66 together),
which DMW drops as bookkeeping (34 of the `rg-model` ones are in `reasonable`'s raw output).
The 9 only-DMW triples are one thing: `"0.7.0"^^xsd:string` against NRESE's simple
`"0.7.0"` (the literal-form difference SE-1 already handles for SHACL). Net of NRESE's 32
axiomatic triples on an empty graph, the inferred counts still differ by these
categories. Among triples without blank nodes, NRESE's closure is a **superset** of DMW's
except for that literal form.

## AB-3: Differences explained

**a. `dt-not-type` on the taxonomy (NRESE adds a real finding).** NRESE rejects
`rg-model-with-taxonomy` as RL-inconsistent: *“dt-not-type … "RG X"@de, xsd:string”*, two
violations. The taxonomy declares `:bezieht_sich_auf_RG-Band rdfs:range xsd:string` and uses
`"RG V"@de` and `"RG X"@de` as values; a language-tagged literal is not in the value space
of `xsd:string`, so `prp-rng` plus `dt-not-type` makes the graph inconsistent. DMW says
consistent because `reasonable` does not apply `dt-not-type` and DMW's eight rules do not
include it. This is a data fault in the historians' taxonomy, harmless for checks today
because the taxonomy is context, but a case where NRESE's RL is more complete than DMW's.
The draft reply says only “2 consistency violations”; the rule and terms came from the repository
route's rejection message.

**b. DL findings** (union, existential, cardinality, DL-only inconsistency): NRESE gains what the
assessment predicted. On `rg-model` and the library graph neither side finds an unsatisfiable
class, so for today's RG data DL adds nothing.

**c. Reading the draft route.** `logical_consistent` is RL; `unsatisfiable_classes` is DL.
Anything built on the route must treat them as two different strengths and never show
the first as the second.

## AB-4: Cost

Real inputs and the two chains. Wall and CPU in seconds, memory in MiB. Peak for DMW is the
process's peak working set, **including the 64 MiB the interpreter and libraries hold
before the run** (the server holds it anyway); for NRESE it is the server process's
`VmHWM`, including its 25 to 27 MiB idle.

| Case | Side | Wall s | CPU s | Peak MiB | Peak less baseline |
|---|---|---:|---:|---:|---:|
| `rg-model` | DMW engine | 0.112 | 0.125 | 75 | 11 |
| | NRESE draft call | 0.035 | 0.126 | 71 | 44 |
| | NRESE repository, load + classify | 0.031 | 0.090 | 70 | 43 |
| `library-process-graph` | DMW engine | 0.145 | 0.141 | 100 | 12 |
| | NRESE draft call | 0.038 | 0.124 | 79 | 53 |
| | NRESE repository | 0.047 | 0.090 | 69 | 43 |
| `rg-model-with-taxonomy` | DMW engine | 0.530 | 0.500 | 107 | 41 |
| | NRESE draft call | 0.067 | 0.200 | 123 | 97 |
| | NRESE repository | rejected at load (a) | | | |
| `closure-chain-100` | DMW engine | 0.560 | 0.562 | 101 | 37 |
| | NRESE draft call | 0.033 | 0.122 | 77 | 50 |
| | NRESE repository | 0.077 | 0.280 | 138 | 111 |
| `closure-chain-250` | DMW engine | 6.356 | 6.094 | 234 | 170 |
| | NRESE draft call | 0.106 | 0.290 | 131 | 103 |
| | NRESE repository | 0.774 | 4.290 | 835 | 809 |

**Where the time goes** (seconds, same runs):

| Case | DMW: parse, closure, store load, 8 rules, 3 rules | NRESE draft: store build and load, then RL + DL |
|---|---|---|
| `rg-model` | 0.042, 0.040, 0.022, 0.0006, 0.0004 | 0.009, 0.026 |
| `library-process-graph` | 0.058, 0.052, 0.025, 0.0005, 0.0002 | 0.008, 0.030 |
| `closure-chain-100` | 0.010, 0.284, 0.098, 0.0006, 0.150 | 0.002, 0.031 |
| `closure-chain-250` | 0.029, 2.276, 0.795, 0.0006, **3.580** | 0.003, 0.103 |

The repository arm's own clock on `closure-chain-250`: RL 0.71 s, DL classification 0.012 s.

What this says, and does not say:

- **At RG size the reasoning is cheap on both sides.** The RG model and the library graph take
  about 0.11 to 0.15 s in DMW and 0.03 to 0.04 s in an NRESE call. In PERF-3 the RG model run took 1.8 to 30 s
  depending on the SHACL engine (checks.md); the reasoning is under 0.15 s of it. Swapping the reasoner alone would save
  about 0.1 s a run. The case for NRESE is not speed at RG size.
- **The NRESE time excludes the client's Turtle-to-N-Triples conversion**, which DMW's engine
  includes as its parse step (0.04 s for `rg-model`). The harness measured the conversion once,
  cold, at 0.075 s (`rg-model`), 0.24 s (taxonomy) and 0.12 s (library); counted in, an
  NRESE call is about as fast as DMW's engine on `rg-model` and the library graph (0.110 against
  0.112 s, 0.153 against 0.145 s) and 1.7 times faster on the taxonomy (0.31 against 0.53 s). A
  DMW adapter would have to convert once per run, as the harness does; the cold figure is
  an upper bound. Process start is not in either figure.
- **Scale is where it differs.** From 25 thousand closure triples up, DMW's time grows
  with the closure: 0.56 s at 25 thousand, 6.4 s at 132 thousand; 3.6 s of that is the
  three unsatisfiable-class SPARQL rules on the closure, and 2.3 s `reasonable` plus
  converting its triples to rdflib. NRESE's draft call took 0.03 s and 0.11 s on the same
  chains, about 60 times faster at 132 thousand. A typical RG model is far below this
  size today.
- **Memory.** At RG size DMW's engine adds about 11 MiB inside a process that exists anyway;
  an NRESE sidecar is a second process: 25 to 27 MiB idle, 70 to 80 MiB peak, so about 60 MiB more RAM
  in total than DMW's in-process run. At 132 thousand closure triples DMW's peak is 234 MiB
  and the NRESE draft's 131 MiB. **The repository route's peak is 835 MiB** on the same
  closure (CPU 4.3 s against 0.29 s for the draft call): the shared-store path that
  the assessment proposes for a grouped run is, on this input, 6 times the memory of the
  throwaway store. That needs a look before it is the design.
- The NRESE draft call's CPU (0.12 to 0.29 s) exceeds its wall time because the DL
  classification and the load use several threads. On a shared low-RAM server that is a cost of its
  own.

## AB-5: What NRESE would need (cross-check of SE-4)

SE-4 lists six needs for NRESE as a `ShaclValidator`. This harness did not run SHACL, so it
confirms or adds as follows.

| SE-4 | Status after this run |
|---|---|
| (1) checked graph as the data graph, context graphs readable by `GRAPH <iri>` and never targeted | Not exercised. The draft route puts every input in one default graph (`store_with`); the repository route classifies every graph (`ReadScope::All`). Context graphs stay untested. |
| (2) DMW's closure read as asserted | Confirmed necessary: NRESE's own closure is a superset of DMW's (reflexive schema axioms, `owl:Thing` domains and ranges), so a validator on its own closure would see triples DMW's does not. Send DMW's closure as `data`. |
| (3) pySHACL's messages | Not exercised. |
| (4) blank-node labels | Not exercised. The compared closures dropped blank-node triples (`rg-model`: 497 of NRESE's 2,972 triples have one). |
| (5) a run's time budget and cancellation | Partly: `max_seconds` is accepted up to the server's query timeout (30 s by default; by its code, a larger value is refused as `unsupported`; this harness raised the server's limit to 900 s). Whether work stops after a timeout was not tested. |
| (6) validate-only call with a posted shapes graph | Not exercised. |

New needs this run shows for the reasoning checks:

- **N-1.** The draft reply should carry the DL classification's `consistent`. Today only
  the repository route has it, and that route cannot be used for a draft that contains an RL
  contradiction.
- **N-2.** The draft reply should name each violation: rule, focus and involved triples.
  DMW's findings need them (`CheckFinding.rule`, `involved_triples`); today the reply says
  “2 consistency violations”, and the rule came from the repository rejection text.
- **N-3.** When the graph is inconsistent, the draft reply should not list every class as
  unsatisfiable (or should flag the list as vacuous).
- **N-4.** The build id should carry the revision: the image reports `nrese-server 0.1.0
  nrese:draft-check/1`, so an adapter that pins it cannot tell commits apart. The Dockerfile
  does not set `NRESE_BUILD_REVISION`.
- **N-5.** Document the closure: which reflexive and `owl:Thing` triples it adds, and the
  count of an empty graph (32 inferred), so a caller can compare closures.
- **N-6.** A grouped run on one loaded store needs a memory profile at least as good as the
  throwaway store's (835 MiB against 131 MiB on the 132-thousand-triple closure).
- **N-7.** The `dt-not-type` result needs to stay in the profile if DMW adopts it (AB-3 a): it
  makes NRESE stricter than the current engine, and that should be a stated, versioned
  change of semantics (`nrese:draft-check/1` → a new identifier), not a silent one.

On DMW's side (not NRESE's): `reasonable` lacks `scm-int` and `dt-not-type`, and the three
unsatisfiable-class rules dominate DMW's time on large closures. Both are findings for the
checks owner; neither is changed here.

**After the measurement (2026-10-21, lane h29).** The `scm-int` gap is closed in DMW's own
SPARQL rule step: the unsatisfiable-class rule `subclass-of-disjoint-intersection`
(`server/src/dmw/data/checks/consistency.py`) finds a class below an intersection of
disjoint classes without needing `reasonable` to derive `D ⊑ A`, `D ⊑ B`. DMW's arm on the
harness fixtures now finds `C` in `rl-unsat-intersection`, so it is right on 5 of the 8
fixtures of AB-2's table instead of 4; the other answers are unchanged, and the harness's
`RL_GAPS` exception is gone. The measured tables above are not rerun; they describe
`c48eda4c`. `dt-not-type` is still open.

## AB-6: What this does not cover

- **SHACL, competency questions, context graphs, shapes-only triples.** The assessment's other
  gaps (draft SHACL refuses SHACL-SPARQL; draft queries read asserted data only) are untouched.
  The DMW RG run's cost is mostly SHACL (PERF-3, checks.md SE), not reasoning.
- **The whole-head request.** Each NRESE draft operation builds its own store; a complete
  head would repeat the load for every shape check and question. Only the reasoning
  operation was measured.
- **Concurrency, cancellation, long-run memory, the DL budgets** (30-minute default timeout,
  no memory limit) were not exercised. Inputs were small; DL stayed under 0.03 s.
- **DL mode of the server.** The server ran in `owl2-rl` mode; “DL” here is the `/classification`
  service and the draft reply's classification. The commit-gated `owl2-dl` mode was not run.
- **PERF-3's exact request** (AB-1). The tool rebuilds the model from the current seed.
- Times are one run on a shared machine, five repeats; a ratio under about 2 is within noise.

## AB-7: Reproducing

```
cd tools/nrese-check-ab
uv run --no-sync --project ../../server python -m dmw_check_ab --image IMAGE --out OUT --repeats 5
uv run --no-sync --project ../../server python -m dmw_check_ab.closure_diff --image IMAGE --case rg-model
```

Build `IMAGE` from NRESE at the commit under test with its `Dockerfile`
(`docker build --build-arg CARGO_BUILD_JOBS=4 -t dmw-h27-nrese:37263eb9 .`; about 20 minutes).
The existing `dmw-nrese:q79-fcd5122` has the same draft-check and classification sources
(identical files at that commit) but 119 fewer commits; it was not measured.
The harness removes its containers (names `dmw-h27-nrese-*`) when each arm ends.

## AB-8: Measurement host run

**Lane:** h31. **Fleet job:** `dmw-nrese-ab-37263eb9-h31-b` (priority 650, exploratory),
13:32 to 13:38 on 2026-10-21. Johannes asked for one short run on a measurement host instead of
the shared Windows PC. GraphDB is not part of it (no licence yet).

**Host.** `office-pc` (`sus-ai`): Ryzen 9 5950X, 32 threads, 31 GiB, Ubuntu 24.04.4, kernel
7.0.0-38, Docker 29.6.1, governor `powersave` (amd-pstate-epp, the administrators' setting).
`khaleesi-wsl` was busy (its owner present, eight jobs queued) and has no Docker, which the
harness needs for NRESE.

**Conditions, from the job's manifests.** Nobody at the host: no RETREAT file at the start
or the end. Load average 0.36 at the start of the run and 1.05 at the end, CPU 99 % idle in
both snapshots. No other fleet job ran on the host meanwhile. The job was shareable, not
exclusive, and CPUs were not pinned, so the host's quiet-window timing rules did not apply. The
harness ran 71 s with `--repeats 3` (the PC run: 5).

**What was built.**

- NRESE `37263eb9`: a `git archive` of the paths its `Dockerfile` copies. Built on the host
  as that Dockerfile does (release profile, fat LTO, `-C target-cpu=x86-64-v3`), with
  `NRESE_BUILD_REVISION=37263eb9`: 180 s, rustc 1.98.1, `nrese-server` sha256 `42d4271f…`.
- The image `dmw-h31-nrese:37263eb9` (`sha256:16673826cc54…`) is that binary on `ubuntu:24.04`
  (the host's glibc), committed from a container. It has no console (the API does not use it),
  runs as root and leaves no build cache.
- The gate's binary of the same commit on that host was not reused, because it was built
  without the revision.
- The harness does not record the build id it reads, so this run does not show that the id
  names the revision (N-4).
- DMW: `55eaf144`, Python 3.13.13 by uv 0.11.11, from `uv.lock`. Its check engine includes
  h29's `scm-int` rule, so DMW's arm is not the code the PC run measured (`c48eda4c`).

**Answers.** All 21 cases ran on every arm; no arm failed. The answers are the PC run's,
with h29's fix:

- DMW is right on 5 of the 8 unsatisfiable-class fixtures (the intersection case is now
  found); NRESE draft and repository are right on 8 of 8.
- Only the repository route finds the DL-only inconsistency.
- NRESE rejects `rg-model-with-taxonomy` by `dt-not-type`.
- The draft lists every class of an inconsistent graph as unsatisfiable.
- The inferred counts differ by the closure content AB-2 explains.

**Cost next to the PC run.** Medians; wall and CPU in seconds, peak in MiB. "+ conv." adds
the client's Turtle-to-N-Triples conversion.

| Case | Side | Office wall | Office CPU | Office peak | PC wall | PC CPU | PC peak |
|---|---|---:|---:|---:|---:|---:|---:|
| `rg-model` | DMW engine | 0.087 | 0.087 | 82 | 0.112 | 0.125 | 75 |
| | NRESE draft call (+ conv.) | 0.018 (0.061) | 0.190 | 80 | 0.035 (0.110) | 0.126 | 71 |
| | NRESE repository | 0.020 | 0.150 | 82 | 0.031 | 0.090 | 70 |
| `library-process-graph` | DMW engine | 0.119 | 0.119 | 111 | 0.145 | 0.141 | 100 |
| | NRESE draft call (+ conv.) | 0.022 (0.077) | 0.207 | 121 | 0.038 (0.153) | 0.124 | 79 |
| | NRESE repository | 0.023 | 0.190 | 91 | 0.047 | 0.090 | 69 |
| `rg-model-with-taxonomy` | DMW engine | 0.386 | 0.386 | 113 | 0.530 | 0.500 | 107 |
| | NRESE draft call (+ conv.) | 0.042 (0.221) | 0.257 | 145 | 0.067 (0.31) | 0.200 | 123 |
| | NRESE repository | rejected at load | | | rejected at load | | |
| `closure-chain-100` | DMW engine | 0.439 | 0.439 | 111 | 0.560 | 0.562 | 101 |
| | NRESE draft call | 0.025 | 0.280 | 98 | 0.033 | 0.122 | 77 |
| | NRESE repository | 0.134 | 0.580 | 144 | 0.077 | 0.280 | 138 |
| `closure-chain-250` | DMW engine | 3.878 | 3.878 | 275 | 6.356 | 6.094 | 234 |
| | NRESE draft call | 0.096 | 0.630 | 159 | 0.106 | 0.290 | 131 |
| | NRESE repository | 0.501 | 3.320 | 854 | 0.774 | 4.290 | 835 |

On `closure-chain-250` DMW's phases were 1.66 s for the closure and 1.74 s for the
unsatisfiable-class rules (PC: 2.28 s and 3.58 s). The NRESE draft took 0.094 s for reasoning
and classification.

**What changed.**

- **The ratios hold.** At RG size both sides take under 0.12 s. With the conversion counted,
  the draft call is slightly faster than DMW's engine (0.061 against 0.087 s on `rg-model`).
  At 132 thousand closure triples DMW's engine is about 40 times slower than the draft call
  (PC: 60). The conclusions of AB-4 stand.
- **DMW is about 20 to 40 % faster here,** most on the large chain. Some of that may be the host
  (Linux, a quiet machine) and some h29's changed rule step. With one run each, the two
  causes can't be told apart.
- **NRESE uses more CPU for the same wall time.** The draft call's CPU is 1.3 to 2.3 times the
  PC's. On 32 threads its parallel load and classification spread wider. On a shared
  low-RAM server that is the cost AB-4 names.
- **Memory is about the same.** The repository route's peak on `closure-chain-250` is 854 MiB
  (PC: 835), against 159 MiB for the draft call. N-6 stands.
- Peaks are not comparable to the MiB: DMW's is the process's maximum RSS on Linux and its
  peak working set on Windows.

**Fleet notes for whoever runs it next.**

- The fleet checks out only a job's first git input. A second git input gets neither a
  checkout nor a `FLEET_INPUT_*` variable, so NRESE went as a `local` input.
- `submit` refuses `pin_reason` as an unknown field, yet warns when a pinned job lacks one.
- The coordinator restarted once while the job was queued. The job survived.

**Summary of the measurement host run.**

1. One short fleet job on office-pc: nobody present, load under 1.1, no other fleet job; NRESE `37263eb9` built there with its revision; DMW `55eaf144`; 21 cases, 3 repeats, no arm failed.
2. The answers are the PC run's with h29's `scm-int` fix: DMW 5 of 8 unsatisfiable classes, NRESE 8 of 8; only `/classification` finds the DL-only inconsistency; `dt-not-type` rejects the taxonomy case.
3. At RG size both sides reason in under 0.12 s. Counting the client's conversion, the draft call is slightly faster than DMW's engine (0.061 against 0.087 s on `rg-model`).
4. At 132 thousand closure triples DMW takes 3.9 s (PC: 6.4) and the draft call 0.10 s, about 40 times faster. The repository route's peak is still 854 MiB, against 159 MiB for the draft call.
5. NRESE's CPU per call rose 1.3 to 2.3 times on 32 threads; DMW's absolute speed-up can't be split between the host and h29's change.

## Summary for the NRESE agent

1. Same triples through DMW's engine and NRESE `37263eb9` (image built from that commit): 3 real inputs (RG model, RG model plus taxonomy, DMW library graph), 18 fictional fixtures with known RL/DL answers, 21 cases, no arm failed.
2. RL parity: both sides are right on all 18 fixtures' RL consistency and agree on the RG model (1,907 triples) and library graph (2,660).
3. DL gain: NRESE finds all 5 unsatisfiable classes in the known-answer fixtures (union, existential, cardinality, intersection, plain); DMW's RL finds 1, because `reasonable` also lacks `scm-int`. On today's RG data neither finds any.
4. Only `/classification` finds the DL-only inconsistency; the draft route says consistent because `logical_consistent` is RL-only (N-1). Please add the DL `consistent` to the draft reply.
5. `dt-not-type` makes NRESE reject the RG model plus the historians' taxonomy (`"RG X"@de` against `rdfs:range xsd:string`); DMW does not detect it. The draft reply says only “2 violations” (N-2: rule, focus, triples).
6. On inconsistent graphs the draft lists every class as unsatisfiable (N-3); the build id has no revision (N-4).
7. Closures: NRESE's is a superset of DMW's (reflexive schema axioms, `owl:Thing` domain/range/type; 32 axiomatic triples on an empty graph) except `xsd:string` literal form; counts differ by exactly that (N-5).
8. Time: at RG size (1.9 to 2.7 thousand triples) both reason in 0.03 to 0.15 s; counting rdflib's Turtle conversion, the draft call is about as fast as DMW's engine. At a 132-thousand-triple closure DMW takes 6.4 s (3.6 s in its own SPARQL rules) and the draft call 0.11 s.
9. Memory: draft peak 131 MiB at that size, but the repository route's peak is 835 MiB (CPU 4.3 s) on the same input (N-6); please profile it before a shared-store design.
10. Not covered: SHACL, CQs, context graphs, concurrency, cancellation, the server's `owl2-dl` mode; one run on a shared Windows machine.

## AB-9: GraphDB Free (internal)

**Internal, not for publication.** Lane h33. Initial functional job `dmw-h33-graphdb-1151`
pins `636b34de`; its queued quiet-window timing was cancelled. Johannes authorized the
daytime replacement `dmw-h33-graphdb-daytime-fair`: `90818b43`, priority 650, completed.
Both use `ontotext/graphdb:11.5.1`, image id `sha256:82926a89f52e6544604ba513f8dff03be57627746a882f2ada99d769ec0d1272`.
The read-only license mount follows OWL-RS `benches/competitors/scorecard.sh:283–297`:
`/license/graphdb.license`, `GDB_JAVA_OPTS=-Dgraphdb.license.file=/license/graphdb.license`.
The harness never reads, prints or copies license bytes.

**Method: daytime, shared host, indicative.** `office-pc` (`sus-ai`), Linux as in AB-8;
14:35:10–14:38:05 CEST, 21 October. Start/end load 8.75/2.65; initially 29,542 MiB RAM
available; RETREAT absent at both snapshots. `owlrs.any`, shareable, one core and 4 GiB
reserved, below the colleague's half-host envelope; no global policy or FREE-UNTIL change.
GraphDB: one CPU, `ActiveProcessorCount=1`, 1536 MiB heap, 3 GiB container cap. NRESE:
one CPU, 3 GiB, one Rayon thread; DMW inherits the one-thread environment. Arms run
serially inside the fleet slice. NRESE reuses the verified host `37263eb9` binary read-only
(sha256 `95c3dad22573…`), no rebuild/image needed; its build-id lacks the revision (N-4).

**Correctness: 21 cases, five arms, no failures.** DMW, GraphDB stock/fair and NRESE
draft/repository use the same cases: model 1,907 triples, model plus taxonomy 8,332,
library 2,836 (AB-8: 2,660), and all 18 fictional fixtures.

- Both GraphDB variants reject the nine RL contradiction fixtures, as DMW does; nine load.
  Rejections include rule ids and triples:
  `cax_dw_1/2`, `cls_nothing2_0`, `cls_com_2`, `prp_irp_0`, `prp_asyp_1`, `prp_pdw_2`,
  `eq_diff1_0`; the inferred clash is `cax_dw_1`.
- GraphDB accepts all three real inputs. Like DMW, it misses the taxonomy's datatype
  contradiction that NRESE finds (AB-3 a). This is not full RL datatype parity.
- **Stock `owl2-rl` measures a default configuration, not GraphDB's ceiling.** DMW adds
  queries to `reasonable`; the initial stock comparison did not give GraphDB those queries.
  The fair variant imports `UNSATISFIABLE_CLASS_RULES` and submits identical SPARQL against
  GraphDB's materialised repository: three original queries plus the intersection query
  from `ff5f737d` (four today). Output records each query; both use the stock materializer,
  without a custom `.pie` ruleset.
- GraphDB and DMW accept the DL-only inconsistent instance; NRESE's repository rejects
  it. The tested GraphDB variants do not add a DL classifier.

| Arm | Two RL-visible empty classes | Three DL-only empty classes | Correct class sets, 8 DL-consistent fixtures |
|---|---|---|---:|
| DMW (`reasonable` + its extra rules) | `C` in both | none | 5/8 |
| GraphDB stock `owl2-rl` + entailed-Nothing query | none | none | 3/8 |
| GraphDB `owl2-rl` with DMW's extra rules | `C` in both | none | 5/8 |
| NRESE draft | `C` in both | `C` in all three | 8/8 |
| NRESE repository | `C` in both | `C` in all three | 8/8 |

The remaining three fixtures in this subset are consistent controls with no empty class;
all arms get those right. Inconsistent fixtures are excluded from this class-set score.

**Initial adapter correction.** `636b34de` misparsed nine rule errors; unchanged raw
responses recover them. Later runs parse `Consistency check cax_dw_1 failed:` correctly.

**Seed SHACL-SPARQL and dry run.** A SHACL repository with `empty` ruleset matches the
seed's `inference: none`. Complete shapes load (204); matching library data passes both
engines with zero findings. `ADD`/`PREPARE` succeeds (200), rollback `DELETE` returns 204,
committed count stays zero. No `COMMIT` is sent. A negative SPARQL control gives both
engines one violation at `urn:h33:x`: GraphDB PREPARE 500 returns `sh:ValidationReport`,
`sh:conforms false`, `rdf4j:truncated false`; rollback leaves zero triples. A valid control
also prepares and rolls back to zero. Successful PREPARE has an empty body.

**Capabilities and limits.** The control's `sh:message "bad value {?value}"` becomes
`bad value 7` in **both** engines. Interpolation works in the tested 11.5.1 build, contrary
to the stated limitation in the [11.5 SHACL documentation](https://graphdb.ontotext.com/documentation/11.5/shacl-validation.html#sparql-capabilities-in-shacl-shapes).
A named-graph-only target is validated and rejected (`context-prepare.txt`). DMW context
nodes must never be targets (TA-2): this default is not equivalent. GraphDB supports
data/shape graph mappings and experimental union; read-only `GRAPH` lookup across excluded
context was not verified. This is not a claim that named graphs are unsupported.

**Timings: daytime, shared host, indicative.** One pass per case, all columns from the
same replacement job. Wall seconds; GraphDB includes load+RL commit and the class query;
NRESE draft includes the client's measured Turtle-to-N-Triples conversion.

| Case | DMW engine | GraphDB stock | GraphDB + DMW rules | NRESE draft + conversion | NRESE repository |
|---|---:|---:|---:|---:|---:|
| `rg-model` | 0.097 | 2.427 | 1.800 | 0.049 | 0.013 |
| `library-process-graph` | 0.130 | 1.221 | 1.149 | 0.069 | 0.017 |
| `rg-model-with-taxonomy` | 0.394 | 2.502 | 2.125 | 0.212 | rejected (0.037) |
| `closure-chain-100` | 0.433 | 2.167 | 2.165 | 0.030 | 0.152 |
| `closure-chain-250` | 3.908 | 15.519 | 15.760 | 0.118 | 1.573 |

GraphDB load+RL alone: 2.291/1.720 s on RG, 15.510/15.747 s on the large chain (stock/fair).
It commits a file repository; NRESE is in-memory, DMW embedded. Startup, GraphDB repository
creation, its conversion and cleanup are excluded. GraphDB stays warm, stock before fair;
NRESE gets fresh servers. Shared load and warmup vary across the fixed order: these single
passes compare service work, not isolated reasoner speed or the extra queries' overhead.

**Memory: resident server, internal.** Job `dmw-h33-graphdb-memory`, commit `9c174eac`,
ran all five cases/arms without failure, 15:00:56–15:05:30 CEST, under the same caps and
NRESE binary. One core, 4 GiB reserved, shareable; start/end load 0.37/0.97, RETREAT absent.
GraphDB's **heap cap is 1.5 GiB (1536 MiB)**; its container cap is 3 GiB. Idle current memory
after startup was 778.7–810.6 MiB; after repository creation, 932.8–958.8 MiB. `jcmd`
reports 397.5–402.5 MiB of used heap then, without forced GC. **The server remains resident:
that roughly 0.9 GiB idle container footprint counts even while no check runs.**

MiB (2^20 bytes). GraphDB paired values are **stock / with DMW rules**; CG = container
cgroup memory, RSS = process resident peak. Idle means after repository creation.

| Case | GraphDB idle CG | GraphDB peak CG | GraphDB JVM peak RSS | DMW peak RSS | NRESE draft RSS / CG | NRESE repository RSS / CG |
|---|---:|---:|---:|---:|---:|---:|
| `rg-model` | 944.1 / 942.0 | 1097.7 / 1076.8 | 1091.9 / 1072.4 | 80.1 | 63.8 / 48.9 | 58.3 / 44.2 |
| `library-process-graph` | 934.2 / 935.9 | 1079.2 / 1091.9 | 1075.3 / 1087.5 | 125.2 | 67.7 / 54.0 | 60.0 / 45.2 |
| `rg-model-with-taxonomy` | 933.8 / 937.2 | 1217.8 / 1154.6 | 1211.9 / 1148.8 | 113.0 | 102.1 / 86.5 | 83.1 / 69.6 (rejected) |
| `closure-chain-100` | 932.8 / 933.1 | 1218.8 / 1216.3 | 1215.2 / 1212.0 | 154.5 | 59.7 / 43.9 | 133.9 / 119.1 |
| `closure-chain-250` | 958.8 / 938.0 | 1243.7 / 1226.4 | 1233.6 / 1215.2 | 274.1 | 111.7 / 96.2 | 823.6 / 812.0 |

Reset was refused: `memory.peak: Read-only file system`. Every GraphDB case/variant used
a fresh container; lifetime peaks include startup, repository creation and diagnostic
probes, before cleanup. Before/after `memory.peak` and `memory.current`, heap output and
anonymous/file/kernel breakdowns remain in `memory/memory.json`. NRESE also uses fresh
containers; the taxonomy repository peak covers its rejected load. DMW uses fresh processes.
CG totals include charged file cache/kernel memory; RSS includes mapped/shared pages with
different charging, so CG can be lower than RSS. These are distinct footprint measures,
not an RSS-to-CG ratio comparison ([kernel definitions](https://docs.kernel.org/admin-guide/cgroup-v2.html)).
Single fresh-server samples do not attribute stock/fair differences to query overhead.

All h33 containers/repositories/anonymous volumes were removed: three remaining container
counts zero; no unfinished h33 jobs. Fleet removes ended staged checkouts; images, host
binary cache and license remain. Evidence: `.local/h33/results/`; 86,023 scratch bytes
reclaimed earlier. Webhook and notice task are retired after fetching each completed run.
