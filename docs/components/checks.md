# C-D1 · Check contract and the embedded check engine

Status: draft for M2 · Owner: module D (`dmw.data`) · Container: DMW server ·
Language: Python 3.13

The part of knowledge data (module D, architecture §4.2) that runs checks. The rest of D
(extracted graphs, provenance, exports) is [knowledge-data.md](knowledge-data.md) (M6).

## Responsibility

Answer one question in one call: "run these shapes, these competency-question queries and
these consistency checks on this model version plus this data", and return one typed
report with a status per check, within configured size and time limits.

## Satisfies

FR-DATA-7 (one check contract, native low-memory engines now, NRESE later); FR-MODEL-2
(SHACL), FR-MODEL-4 (competency questions as SPARQL), FR-MODEL-5 (basic consistency and
unsatisfiable classes, as far as OWL 2 RL shows them); NFR-5, NFR-10, NFR-12.

## The contract

The types live in the kernel (`dmw.kernel.checks`), because B calls the contract and may
not import D (architecture §4.3). D owns them: it provides the engine and this
specification. A different engine (NRESE, or a bounded worker, Q-39) implements the same
`CheckEngine` protocol and changes no other part of DMW (FR-DATA-7's criterion).

```python
class CheckEngine(Protocol):
    async def run_checks(self, request: CheckRequest) -> CheckReport: ...
```

**Request** (`CheckRequest`):

| Field | Meaning |
|---|---|
| `model` | RDF graphs of the model version: `RdfGraphSource(name, turtle)`; `name` is what the graph is, such as a `VersionRef` |
| `data` | further RDF graphs to check together with the model (examples, extracted data); empty in M2 |
| `shapes_checks` | `ShapesCheck(check_id, shapes, inference)`, one per shapes graph |
| `competency_question_checks` | `CompetencyQuestionCheck(check_id, query, expected, inference)` |
| `run_consistency_checks` | whether to add the two consistency checks below |

`inference` is `none` (the graphs as written) or `owl_2_rl` (with the OWL 2 RL closure).
`expected` is `None`, `BooleanAnswer(value)`, `AtLeastOneSolution()` or
`ExactSolutions(variables, rows)` (content spec D-10).

**Report** (`CheckReport`): the engine's name and versions, the number of asserted triples,
the number after inference (if inference ran), and exactly one `CheckResult` per
requested check, in request order, then the consistency checks. Its overall status is
`fail` if any check failed, else `cannot_run` if any could not run, else `pass`.

**Result** (`CheckResult`): `check_id`, `kind` (`shapes`, `competency_question`,
`consistency`, `unsatisfiable_classes`), `status`, a one-line `summary`, and:

| Status | Means | Carries |
|---|---|---|
| `pass` | the check ran to the end and found nothing | for a query without an expected result: the solution count |
| `fail` | the check ran to the end and found problems | findings |
| `cannot_run` | the check did not run, or not to the end | a `CannotRunReason` and a message |

A check never passes partly: anything that stops it early is `cannot_run`.

`CannotRunReason`: `input_too_large`, `inference_too_large`, `time_limit_exceeded`,
`result_too_large`, `invalid_input` (a model or data graph does not parse),
`invalid_shapes`, `invalid_query`, `invalid_expected_result`, `engine_failed`.

**Finding** (`CheckFinding`): a message, a severity (`violation`, `warning`, `info`), the
focus term, the rule or constraint that found it, and the triples involved, each in
N-Triples syntax and marked asserted or inferred. FR-MODEL-5 asks for "the axioms
involved": a disjointness violation lists the disjointness axiom and both type
assertions. At most `maximum_findings_per_check` are listed; `finding_count` is always
complete.

Engine defects (a malformed request) raise `DmwError`; everything about the checked
content is a result, never an exception.

## The embedded engine (MVP)

`EmbeddedCheckEngine`, built by `build_data_module(settings.data)`; no Java, native
libraries only (Q-4, C-2).

1. **Load.** Parse every model and data graph with rdflib into one asserted graph,
   counting triples. Over `maximum_input_triples`: every check is `cannot_run`
   (`input_too_large`). A graph that does not parse: every check is `cannot_run`
   (`invalid_input`, naming the graph).
2. **Infer, once, only if a check needs it.** `reasonable` (Rust) materialises the OWL 2 RL
   closure. Two kinds of bookkeeping triples it adds are dropped, because they are true of
   everything and would trip shapes: `?x rdf:type owl:Thing`, and triples about the W3C
   vocabularies' own terms (`owl:Thing a owl:Class`). Over `maximum_inferred_triples`:
   checks that need inference are `cannot_run` (`inference_too_large`).
3. **Shapes.** pySHACL validates the asserted or the inferred graph against each shapes
   graph, with pySHACL's own inference off, SHACL-AF off (so no shape can add triples)
   and SHACL-SPARQL constraints on. Only `sh:Violation` fails a check; warnings and infos
   are listed as findings of a passing check.
4. **Competency questions.** The asserted or inferred graph is loaded into an in-memory
   Oxigraph store (read-only use) and the query runs there. `ASK` gives a boolean;
   `SELECT` gives solutions, read one by one up to `maximum_query_solutions` (more:
   `result_too_large`); `CONSTRUCT` and `DESCRIBE` count triples. Compared with the
   expected result if given (`pass` or `fail` with what differs); otherwise `pass` with
   "ran, N results". Syntax errors and federated queries (`SERVICE`): `invalid_query`.
5. **Consistency** (on the inferred graph). OWL 2 RL detects inconsistency only through
   its rules whose head is *false*. DMW runs those as SPARQL over the closure, because
   `reasonable` materialises but never reports them: `cax-dw` and `cax-adc` (an individual
   in two disjoint classes), `cls-nothing2` (a member of `owl:Nothing`), `cls-com` (in a
   class and its complement), `prp-irp` (irreflexive property used reflexively),
   `prp-asyp` (asymmetric property both ways), `prp-pdw` (disjoint properties on one
   pair), `eq-diff1` (same and different).
6. **Unsatisfiable classes** (on the inferred graph): a named class that is a subclass of
   `owl:Nothing`, or of two disjoint classes. Full DL classification is out of reach of
   RL; NRESE (or Konclude) fills it behind the same contract (Q-4).

Inferred graphs, Oxigraph stores and parsed shapes are built at most once per run and
dropped when the run ends.

## Limits and scheduling (NFR-10)

Section `[data.checks]` in `configuration_defaults.toml`:

| Setting | Default | Meaning |
|---|---|---|
| `maximum_input_triples` | 200000 | asserted triples of model plus data |
| `maximum_inferred_triples` | 1000000 | triples after OWL 2 RL closure |
| `maximum_run_seconds` | 60 | wall-clock budget of one run |
| `maximum_query_solutions` | 10000 | solutions (or triples) one query may return |
| `maximum_findings_per_check` | 100 | findings listed per check |
| `maximum_concurrent_runs` | 1 | runs at the same time; others wait their turn |

- A run executes on an engine thread, so the server stays responsive. The engine owns
  `maximum_concurrent_runs` threads, so at most that many runs execute at once and memory
  is bounded by that many runs; the others wait their turn.
- The time budget starts when the run starts. Before each step the engine checks it;
  checks not started in time are `cannot_run` (`time_limit_exceeded`). A step that has
  started (one pySHACL validation, one query, the closure) cannot be interrupted inside
  the process, so a run can overshoot by that step. The triple limits keep each step
  bounded in practice; a hard bound needs a separate worker process (Q-39).
- Memory: rdflib holds roughly 1 KB per triple, so the defaults keep a run in the
  hundreds of megabytes. The limits are settings, so a small server can lower them.

## Threading model

pyoxigraph and `reasonable` objects are unsendable: they must be created, used and freed on
one thread, or they crash or leak. So a whole run executes on one engine thread, from
parsing to the report, and only DMW's plain, immutable values leave it: the report, or a
fresh `DmwError` without a cause. Native objects are released on that thread before the
run ends; none sits in a module constant, a stored exception or a logged traceback (their
frames are cleared), so neither a reference cycle nor the garbage collector on another
thread can free one there. The engine's threads exist between `start` and `stop`, which
the app's lifespan calls (`open_data_module`); the status is a state machine
(`not_started`, `running`, `stopped`), and an engine that is not running refuses a run
with `dependency_unavailable`. `stop` refuses new runs at once and returns when the
accepted ones have ended. Because everything native stays behind this one call boundary
with plain values on both sides, a separate worker process (Q-39) could take the threads'
place without changing the contract.

## Quality

- **NFR-5:** every outcome is a typed result; an unknown library error inside one check
  is `cannot_run` (`engine_failed`) with the cause logged, never a pass.
- **NFR-12:** rdflib, pySHACL, `reasonable` and pyoxigraph are imported only under
  `dmw.data.checks` (import-linter); the contract types name none of them.
- **Security:** queries are read-only (`query`, never `update`) on an in-memory store
  built for the run. Oxigraph would follow `SERVICE` to other servers over HTTP, so a
  query naming `SERVICE` (outside strings, IRIs and comments), or using `\u` escapes that
  could hide it, is `cannot_run` (`invalid_query`) before it runs: a check never makes the
  server call out. Shapes run without SHACL-AF and without JavaScript.

## Testing

Fictional ontologies only. SHACL pass and fail, with and without RL inference (an
`rdfs:domain` entailment, because SHACL's `sh:targetClass` already follows
`rdfs:subClassOf`); competency questions that pass, fail and cannot run (invalid query,
`SERVICE`, too many results, an expected result that does not fit);
consistency violations (disjoint classes) and an unsatisfiable class; limits producing
`cannot_run` for every affected check, never a partial pass. Every run executes on the one
engine thread; repeated runs (passing, failing, over the closure limit, with a logged
engine failure) leave no native object for the garbage collector on another thread; an
engine that is not running refuses work.

## Open points

Q-79's [real-engine acceptance](../demo/2026-10-21/exchange.md) verified NRESE's
isolated `dmw-store-check/1` reasoning endpoint: build and semantics negotiation,
pinned inputs, consistency and unsatisfiable-class results. This is evidence for
a later `CheckEngine` adapter, not a configured replacement of the embedded engine.
The upstream draft API's narrower query and SHACL support still needs explicit
mapping to `cannot_run`; full DL draft checking must not be inferred from its
separate DL classification and realisation services.

Q-39 (bounded worker process), Q-40 (merging with failing checks); NRESE as the engine
(Q-4).

## Carry-over

None. v1's capability-based store check (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/store_check.py`)
was read as evidence that a narrow request/report contract is enough; nothing is carried.
