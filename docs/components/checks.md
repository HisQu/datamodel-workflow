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
3. **Shapes.** The configured SHACL engine (`shacl_engine`, see
   [SHACL engines](#shacl-engines-fr-data-7)) validates the asserted or the inferred graph
   against each shapes graph, with SHACL-SPARQL constraints on and no inference, SHACL-AF
   or JavaScript of its own (so no shape can add triples). Only `sh:Violation` fails a
   check; warnings and infos are listed as findings of a passing check.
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
| `shacl_engine` | `pyshacl_oxigraph` | which library runs shapes: `pyshacl_oxigraph`, `pyshacl_rdflib` or `rudof` ([SHACL engines](#shacl-engines-fr-data-7)) |

- A run executes on an engine thread, so the server stays responsive. The engine owns
  `maximum_concurrent_runs` threads, so at most that many runs execute at once and memory
  is bounded by that many runs; the others wait their turn.
- The time budget starts when the run starts. Before each step the engine checks it;
  checks not started in time are `cannot_run` (`time_limit_exceeded`). A step that has
  started (one shapes validation, one query, the closure) cannot be interrupted inside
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
- **NFR-12:** rdflib, pySHACL, rudof, `reasonable` and pyoxigraph are imported only under
  `dmw.data.checks` (import-linter); the contract types name none of them.
- **Security:** queries are read-only (`query`, never `update`) on an in-memory store
  built for the run. Oxigraph would follow `SERVICE` to other servers over HTTP, so a
  query naming `SERVICE` (outside strings, IRIs and comments), or using `\u` escapes that
  could hide it, is `cannot_run` (`invalid_query`) before it runs: a check never makes the
  server call out. A SHACL-SPARQL query is read the same way before any engine runs
  (`federation.py`), because rdflib and Oxigraph both follow `SERVICE`: such shapes are
  `cannot_run` (`invalid_shapes`). Shapes run without SHACL-AF and without JavaScript.

## Testing

Fictional ontologies only. SHACL pass and fail, with and without RL inference (an
`rdfs:domain` entailment, because SHACL's `sh:targetClass` already follows
`rdfs:subClassOf`); competency questions that pass, fail and cannot run (invalid query,
`SERVICE`, too many results, an expected result that does not fit);
consistency violations (disjoint classes) and an unsatisfiable class; limits producing
`cannot_run` for every affected check, never a partial pass. Every run executes on the one
engine thread; repeated runs (passing, failing, over the closure limit, with a logged
engine failure) leave no native object for the garbage collector on another thread; an
engine that is not running refuses work. The SHACL tests run on every SHACL engine, and
the differential test holds the engines to identical results
([SHACL engines](#shacl-engines-fr-data-7)).

## SHACL engines (FR-DATA-7)

Status: approved by Johannes 2026-10-21 ("Python performance",
[verbatim](../sources/johannes-intent-2026-10-21.md)): move SHACL from pure Python to a Rust
engine behind this contract, rudof now and NRESE later, without changing results. Measured
first by [PERF-3](../research/2026-10-21-python-performance.md#perf-3-why-the-check-run-is-slow):
SPARQL parsing and rdflib's evaluation of about 950 SHACL-SPARQL queries per RG run.

### SE-1 · One setting, one interface, the same findings

`data.checks.shacl_engine` picks the engine; `shacl/validators.py` hides it behind
`ShaclValidator.validate(shapes, graphs, inference)`. Every engine returns pySHACL-shaped
results graphs, so `shapes.py` builds findings one way. The report's `engine` names the
choice and the library versions (`dmw-embedded-checks/1 (SHACL engine pyshacl_oxigraph;
pyshacl 0.40.1, reasonable …)`); `EmbeddedCheckEngine.cache_identity` adds the limits, for
callers that store reports.

| Engine | What runs | When to choose it |
|---|---|---|
| `pyshacl_oxigraph` (default) | pySHACL with its Oxigraph data graph: SHACL-SPARQL runs natively in Oxigraph | always, unless a difference shows |
| `pyshacl_rdflib` | pySHACL on rdflib graphs, pure Python | the reference the differential test compares with |
| `rudof` | rudof (Rust, `pyrudof`, optional extra `dmw[rudof]`) for the shapes SE-3 routes to it; pySHACL on Oxigraph for the rest | for Core-heavy shapes; it gains nothing on DMW's shapes today |

**Guards on `pyshacl_oxigraph`** (`shacl/oxigraph_dataset.py`): the checked graph is the
store's default graph and the context graphs (TA-2) are named graphs; pySHACL's switch to
the union default graph is ignored, so context nodes never become targets. A naive switch
failed 3 of 24 engine tests for exactly that (PERF-3). Blank nodes keep their labels
(`pyoxigraph.parse`, not `Store.load`, which renames them), so focus nodes and involved
triples name the run's own blank nodes. N-Triples are read leniently: the historians'
taxonomy holds an IRI rdflib accepts and Oxigraph's strict parser refuses. A SPARQL
constraint resolves the prefixes rdflib would: its `sh:prefixes`, else those of the graph
the rdflib path queries (a shape that leans on the data's prefixes runs, or fails, alike).
String literals in native results take rdflib's form (`shacl/literal_forms.py`): Oxigraph
and rudof write `"a"^^xsd:string` where rdflib keeps `"a"`, which would name another term
and mark an asserted triple as inferred.

### SE-2 · What DMW's shapes use

Shapes sets in the repo: the library's process shapes (14 node shapes, PS-1 to PS-13), the
term alignment shapes (AL-1 to AL-5), the petitions and intangibles shapes (4 and 5), and
"RG core shapes" in the RG history (13 node shapes, 30 property shapes; off `main` since
the ontology move). Test shapes add nothing beyond these.

| Feature | Used by | pySHACL (both) | rudof 0.3.29 | NRESE N11 |
|---|---|---|---|---|
| `sh:targetClass` through `rdfs:subClassOf` | all | yes | SPARQL mode only; native mode misses subclasses | yes |
| `sh:targetSubjectsOf` | intangibles | yes | yes | yes |
| `sh:minCount`, `sh:maxCount`, `sh:datatype`, `sh:in` | all Core sets | yes | yes, identical | yes |
| `sh:class` | petitions, intangibles, RG core | yes | runs, but drops the shape's message | yes |
| `sh:maxLength`, `sh:pattern`, `sh:nodeKind` | PS-1, PS-5, intangibles | yes | not routed: blank nodes reach rudof as IRIs (SE-3) | yes |
| `sh:inversePath`, `sh:alternativePath` | RG core | yes | not routed (untested) | yes |
| `sh:xone` with a node-shape message | intangibles | yes | ignores the node shape's message | yes |
| `sh:sparql` `sh:select`, `$this` pre-binding | PS-1 to PS-13, AL, intangibles | yes | fails on a blank focus node (`VALUES _:b`) | yes (W3C 22 of 22) |
| `sh:prefixes`, `sh:declare` | process shapes | yes | not tried | yes |
| `GRAPH <iri>` over context graphs | AL-1 to AL-5 | yes (guarded) | no: named graphs merge into the default graph | one selected data graph; context graphs untested |
| aggregates (`GROUP BY`, `GROUP_CONCAT`) | AL-5 | yes | yes | yes |
| message templates `{$this}`, `{?var}` | PS, AL | yes | yes | yes |
| `sh:severity` (violation, warning, info) | all | yes | yes | yes |
| default messages (no `sh:message`) | intangibles | pySHACL's wording | its own wording | its own; reports compared without messages |
| `sh:closed`, SPARQL targets, `sh:node`, `sh:and`/`or`/`not`, `sh:qualifiedValueShape`, `sh:deactivated` | none | | | |

Findings rely on the focus node, `sh:resultPath` and `sh:value` (the involved triple),
`sh:sourceConstraintComponent` (the rule), `sh:resultSeverity` and every `sh:resultMessage`.

rudof 0.3.29 (PyPI `pyrudof`, MIT or Apache-2.0): abi3 wheels for Python 3.10 and later on
Windows x64, Linux x64 and arm64 (glibc 2.34) and macOS x64 and arm64, so 3.13 is covered;
about weekly releases (0.3.14 to 0.3.29 between 27 August and 20 October 2026); 19 to 25 MB
per wheel, 44 MB installed, hence an optional extra.

### SE-3 · rudof gets only what it runs faithfully

`shacl/shape_routing.py` decides per shape, as a pure function of the shapes graph. rudof
gets a node shape with class, subjects-of or objects-of targets whose property shapes each
have one IRI path, exactly one `sh:message`, a standard severity and only `sh:minCount`,
`sh:maxCount`, `sh:datatype`, `sh:in` or `sh:hasValue`. Any other shape stays with pySHACL,
and the check's summary says how many shapes each engine ran and why, such as "rudof ran 4
of 13 shapes; pySHACL ran 9 (a property path other than one IRI, sh:class in a property
shape)". rudof runs in its SPARQL mode; blank nodes reach it as IRIs under a prefix unique
to the call and are mapped back, and only the shape's own message is kept. A rudof error,
or a result without the shape's message, makes pySHACL run every shape of that check, with
a note and a log line: nothing is skipped silently.

Today that gives rudof 1 of 14 process shapes, none of the AL or intangibles shapes, 1 of
4 petitions shapes and 4 of 13 RG core shapes: DMW's shapes are mostly SHACL-SPARQL.

### SE-4 · NRESE later

NRESE's SHACL (OWL-RS `docs/design/shacl.md`, slices C1a to C3 done) covers SHACL Core and
SHACL-SPARQL and passes the W3C suites. As a `ShaclValidator` behind this contract it
would need: (1) the checked graph as the data graph and the context graphs readable by
`GRAPH <iri>` in SPARQL constraints, never targeted; (2) the closure DMW computed, read as
asserted (its own reasoner's closure could differ); (3) pySHACL's messages or a documented
message mapping, since DMW shows them and NRESE leaves defaults free; (4) blank-node
labels kept or mapped in the report; (5) a run's time budget and cancellation; (6) a
validate-only call with a posted shapes graph (it has one: C1b). It runs as a server, so it
fits the bounded worker of Q-39. The differential test decides, as for rudof.

### As built (2026-10-21)

- **Default `pyshacl_oxigraph`**, chosen by the differential test: identical findings on
  every case, fastest and lowest in memory. rudof is kept behind the setting for later
  versions; its gain on DMW's shapes is nil today. pySHACL is pinned to 0.40 because the
  Oxigraph data graph is pySHACL's own adapter.
- **Differential test** (`tests/data/test_shacl_engine_parity.py`, in `just check`): the
  process shapes on the process graphs of the processes, annual-reports and RG seeds and
  on a thinned RG graph; the AL shapes on the RG model with the historians' taxonomy and a
  change context; the petitions and intangibles shapes on their ontologies and examples;
  RG core shapes from the history on the old RG core and its examples, with and without
  OWL 2 RL. Thinned copies drop every n-th triple so the shapes find something (7 to 115
  findings per case). It compares severity, focus node, path (by structure), value,
  component and messages, then the findings with their involved triples. It found two
  differences, both fixed in the adapter, not excepted: `xsd:string` literal forms and
  prefix resolution (SE-1). No difference remains; no exception is needed. `python -m pytest -p tests.data.shacl_parity_plugin` does the same for every
  shapes check the whole suite runs.
- **Security fix on the way:** a SHACL-SPARQL query naming `SERVICE` used to run (rdflib
  follows it too); it is now `cannot_run` (`invalid_shapes`), as competency questions are.
- **Not built:** PERF-3's prepared-query cache. It speeds up only rdflib's evaluator, and
  `pyshacl_oxigraph` parses SPARQL natively.

**Measured** on PERF-3's reconstructed RG model request (3,832 asserted, 5,710 inferred
triples; two shapes checks, six competency questions, consistency; real reference and
change-context graphs), each engine in its own process, three to five runs, Windows 11, Ryzen 7
7800X3D, other agents active. Peak working set includes Python and the libraries
(66 MiB before the run). The reports are identical apart from rudof's routing note.

| Engine | Wall s | CPU s | Peak working set MiB |
|---|---:|---:|---:|
| `pyshacl_rdflib` (before) | 29.1–30.5 | 28.2–29.5 | 136–138 |
| `pyshacl_oxigraph` (default) | 1.76–2.41 | 1.72–2.23 | 109 |
| `rudof` | 1.83–1.96 | 1.83–1.95 | 119–120 |

The model run is 12 to 17 times faster and its peak 27 MiB lower. PERF-2's 43–45 s
API run spent 33.5–34.3 s in the model engine and 9.2–10.3 s in the process engine, both
mostly SHACL-SPARQL; the end-to-end API figure after the change was not measured.

## Term alignment against reference vocabularies (TA)

Status: **accepted by Johannes 2026-10-20** ("then do that and upgrade the workflow step
that way", [verbatim](../sources/johannes-intent-2026-10-20.md#term-alignment-enforced-by-dmw-same-day-verbatim)).
Owners: the contract and the engine here (module D); the requests, the reference graph and
the review read in module B; the shapes, conventions and Workflow items are reviewed
content in the DMW library and the project.

**Why.** The RG modelling run on 10605564 proposed `BullReading` and `GraceExtension`
(change set `01a15a07…`). The historians' taxonomy has both: *Gnadenerweiterung* (triggers
`exten.`, `extensio`, `amplificatio`; parent `Nachbesserung` → `Gnadenerweis`) and „(Korrektur-)
Lesung einer Bulle" (*lectio bulle*, `l. b.`; the reading of the bull **or the payment of the
seal tax**, in the tax registers). The proposal put the first under `Event` with one trigger
and defined the second so that it excludes correction. Johannes: that judgement must not be
made in chat; DMW must model and enforce it, encodable in the Workflow. The campaign audit's
proposals 2 and 3 ([campaign-audit-2026-10-20.md](../demo/rg/campaign-audit-2026-10-20.md#2-single-entry-terms-wrong-modules-and-accidental-core-repairs))
asked for the same: recorded candidates, and triggers with original-text evidence.

### TA-1 · Reference vocabularies are bound by role

A project binds the role `reference_vocabularies` (process-governance.md PG-5) to an
artifact of schema `dmw-reference-vocabularies/1`, which names one or more vocabularies:
each an artifact holding the vocabulary as Turtle, with the properties that hold its
trigger forms. For the RG it names the historians' taxonomy. Daniel Motz's FCO and RGO are not a
reference vocabulary: they are the RG model itself, as pinned upstream modules (TA-2). Library
items know only the role. A reference vocabulary is **bound, never imported**: it never
becomes an ontology module, and its triples never enter the model or its closure.

### TA-2 · Context graphs in the check contract

`CheckRequest` gains `context_graphs`: named graphs that checks may read but never check.

| Field | Meaning |
|---|---|
| `context_graphs` | `ContextGraph(iri, sources)`: named graphs a SHACL-SPARQL constraint or a competency question reads with `GRAPH <iri> { … }`. They are not part of the checked graph, so no shape targets their nodes, the OWL 2 RL closure leaves them out, and a plain pattern does not see them. Their triples count towards `maximum_input_triples`; one that does not parse makes every check `cannot_run` (`invalid_input`). |

Module B fills two of them for the model's request; their IRIs are fixed, so shapes can
name them:

| Graph | Holds |
|---|---|
| `urn:dmw:check-graph:reference-vocabularies` | every vocabulary the project binds by role (TA-1), merged, and `?p a dmwt:TriggerProperty` for each of their trigger properties |
| `urn:dmw:check-graph:change-context` | `?t a dmwt:NewTerm` for each class, object property and datatype property declared at the change set's head but not at its base, and `?p a dmwt:TriggerProperty` for each property the project's term properties (`term_properties` role) list under `trigger` |

A run with no change set (a base the conflict check compares with) gets no change context;
a project that binds no reference vocabulary gets an empty reference graph. Both graphs are
derived per run, never stored.

**Pinned upstream modules** (built provisionally 2026-10-20 for the RG ontology move,
OM-P-2 and OMQ-8 in [ontology-move.md](../demo/rg/ontology-move.md), awaiting Johannes). A
project that builds on another team's ontology records each module item's upstream file
(repository, commit, path, SHA-256, licence) in an artifact of schema
`dmw-upstream-modules/1`, bound by the role `upstream_modules`
(`content/term_alignment/upstream_modules.py`). In the change set that adds or moves a
module's pin (an import or a repin), the terms that module declares are not `dmwt:NewTerm`:
they are the upstream owner's, and aligning them is a later Workflow run. A change set that
edits a pinned module without moving its pin gets every rule, so a local edit cannot slip a
term past them. An unreadable pins artifact exempts nothing.

**Library model shapes.** A pinned library's shapes and questions with `graph: model` join
the project's model request, as its process checks already do (PG-5), so a generic shape is
written once in the library and checks every project that pins it.

### TA-3 · Every new term records its alignment in the ontology

Reviewable RDF in the proposed module, next to the term:

| What | How |
|---|---|
| a mapping to each strong candidate | `skos:exactMatch`, `skos:closeMatch`, `skos:broadMatch` or `skos:narrowMatch` to the reference concept's IRI |
| or no counterpart | `dmwt:noReferenceMatch "<why none of the candidates fits>"` |
| trigger evidence | an OWL axiom annotation on each trigger value: `[] a owl:Axiom ; owl:annotatedSource :T ; owl:annotatedProperty <trigger property> ; owl:annotatedTarget "form"@la ; dmwt:attestedIn "<segment reference>"`, one `attestedIn` per exact original-text occurrence (`<document id>@<version>#<segment path>`) |
| a deliberate parent difference | `dmwt:parentDifference "<why the parent differs from the reference concept's parent>"` |

`dmwt:` is DMW's terms vocabulary at its final namespace `https://w3id.org/hisqu/dmw/terms#`
(identifiers.md ID-2; the provenance graphs move there with ID-6). No provenance or core
term fits: `rgo:hasSource` relates assertions to fragments, IAO's definition source cites a
definition, and both live in a project's model. **Accepted by Johannes 2026-10-20**
([statement](../sources/johannes-intent-2026-10-20.md#term-alignment-as-built-workflows-the-terms-dmws-own-model-same-day-verbatim)):
the three annotation properties and their names.

### TA-4 · Alignment shapes on every change set

A shapes item "DMW term alignment shapes" in the DMW library (`graph: model`), authored in
the app by the process engineer. Every rule fires only for terms in the change context, so
existing terms and other projects' unchanged models are unaffected.

| ID | Rule | Severity |
|---|---|---|
| AL-1 | A new term has a SKOS mapping into the reference graph or a `dmwt:noReferenceMatch` reason (only when the project binds a reference vocabulary). | violation |
| AL-2 | Every trigger value of a new term has at least one `dmwt:attestedIn` segment reference. | violation |
| AL-3 | A reference concept shares a trigger form with a new term (case and spacing ignored), and the term has no mapping to it. | violation |
| AL-4 | A new term mapped to a reference concept has a parent that is neither that concept's parent nor mapped to it, and no `dmwt:parentDifference`. | warning |
| AL-5 | A new term with an exact or close match lacks trigger forms the reference concept has. | warning |

A violation is an open finding the merging curator acknowledges (Q-40); a curator sends the
change set back or acknowledges a deliberate difference with a reason. Whether two
definitions mean the same is not checked by a rule: it is a human judgement (TA-6).

### TA-5 · Term candidates are a required input: PS-13

The propose step's `candidates` input, fed by "Find term candidates", is required. The
process check **PS-13** keeps it so for every step that proposes new terms:

| ID | Rule | Severity |
|---|---|---|
| PS-13 | Every use of a step that proposes `dmwp:OntologyModule` and has a required input feeds one of its required inputs from the output of a step that reads the role `reference_vocabularies`. Left out: a use whose required inputs all come from tool steps that run no model (an import or repin of pinned upstream modules). | violation if the Workflow or step is touched; warning otherwise |

The reference vocabularies are reference for proposing new terms only
([Johannes, 2026-10-21](../sources/johannes-intent-2026-10-21.md), "On PS-13"). Importing or
repinning pinned upstream modules proposes no new terms: "Import pinned ontology modules"
reads the files with a tool that runs no model and proposes them unchanged, and their terms
are left out of the alignment rules (TA-2). The rule is about what a Workflow feeds a step,
so a step with no required input, such as "Talk to the process assistant", is left out too:
it works from a conversation and searches the reference vocabularies itself
(`search_reference_vocabularies`). New terms it proposes still pass the alignment rules (TA-4)
and curator review. Built provisionally, awaiting acceptance.

It runs on the process graph like PS-1 to PS-12. To follow a data link back to the step that
produced it, the process graph states P-Plan's `p-plan:isOutputVarOf` from each output port
to its step use. The process graph does not record which MCP tools a step offers, so PS-13
cannot check that a conversational step offers the reference-vocabulary search.

### TA-6 · Review shows each mapped pair side by side

The review page lists, for each new term at the head with a SKOS mapping into a bound
reference vocabulary: the mapping, both labels, **both definitions side by side**, both
parents, and the evidence for each trigger. The AL findings appear in the checks panel as
any other finding. Read: `GET /api/content/change-sets/{change_set_id}/term-alignments`
(`read_project`, beside the other change-set reads), computed from the head's model and the
bound vocabularies.

### TA-7 · Module sketch

```text
kernel/checks.py           ContextGraph; CheckRequest.context_graphs
kernel/dmw_terms.py        DMWT namespace, the alignment terms, the two graph IRIs
data/checks/check_graphs   context graphs: parsed once per run, counted, kept out of
                           the checked graph and the closure
data/checks/shapes.py      a dataset view: the checked graph as default, context graphs
                           named; targets read the default graph only
content/process/reference_vocabularies.py
                           ReferenceVocabularies (dmw-reference-vocabularies/1), checked
                           at commit like dmw-bindings/1
content/project/term_alignment/
    context_graphs.py      the reference graph and the change context (pure)
    alignments.py          TermAlignment pairs for the review (pure)
content/services/check_runs.py
                           ChangeScope(project_id, base, touched); library model checks;
                           context graphs
content/services/term_alignments.py
                           the review read
frontend/src/features/reviews/alignment/
                           TermAlignmentsPanel: definitions side by side
```

Two shapes were compared. **(a) Context graphs** (chosen): the engine stays generic, the
rules are reviewed content a team can change, and the reference never mixes with the
model. **(b) Alignment findings computed in code** in module B: simpler to test, but the
rules would be code, not encodable in the Workflow, which is what Johannes asked for.
Merging the reference into the data graph was rejected: shapes would target the
reference's own classes.

### As built (2026-10-20)

Built after Johannes accepted the design (above). Departures and additions:

- **Role name.** The role is `reference_vocabularies`, the name lane B already used for the
  matcher's settings artifact (`dmw-reference-vocabularies/1`); the brief said
  `reference_vocabulary`. One artifact names one to four vocabularies, so the role stays
  one binding. DMW now validates that schema at commit (`content/process/reference_vocabularies.py`).
  Why the names differed, and how DMW's own model gets DMW's own checks: [Q-111](../open-questions.md#q-111--dmws-own-data-model-as-a-project-dmw-manages).
- **The vocabulary's Turtle** is the first fenced `turtle` block of its Markdown artifact.
  The descriptor's `sha256` names the workspace file the matcher reads (RGC-14); the
  artifact's block does not hash to it, so the checks do not compare the two.
- **An unreadable binding** (no artifact, no Turtle block, a descriptor off its schema)
  is `ContextGraph.problem`: every check of the run is `cannot_run` (`invalid_input`)
  naming the vocabulary, never a pass that read an empty reference graph.
- **DMW's terms vocabulary** is `server/src/dmw/kernel/dmw-terms.ttl` with the constants in
  `dmw.kernel.dmw_terms`; every model request includes it as the model graph "DMW terms
  vocabulary", so the alignment terms are declared wherever they are used. ID-6 adds the
  provenance terms to the same file.
- **New terms** are classes, object properties and datatype properties declared at the head
  and not at the change set's diff base (the merge base with `main`), from module B's model
  graph. The base run of the conflict check has no change context, so alignment findings
  show as new at the head.
- **Shapes and context graphs.** pySHACL validates a dataset whose default graph is a copy
  of the checked graph; `default_union` stays off, so targets and plain patterns read the
  checked graph only. Since 2026-10-21 the default engine keeps the same split in an
  Oxigraph store (SE-1). Competency questions see the context graphs as named graphs of the
  run's store.
- **Read.** `GET /api/content/change-sets/{id}/term-alignments` lists every term the
  change set adds, with mappings, both cards, the reasons and the trigger evidence; the
  review page's "Reference alignment" panel shows it. German texts wait for a translation
  pass (`npm run i18n:stale` lists them).
- **PS-13** is written into the library seed's "DMW process shapes" by hand, as lane A wrote
  the base shapes: the campaign stack predates the library split and holds no process
  shapes. The process graph now states `p-plan:isOutputVarOf`.
- **Run.** The RG campaign authored the shapes, conventions and step in the app and re-ran
  RG 6 10605564; the findings and what stays open are in
  [campaign.md](../demo/rg/campaign.md#term-alignment-enforced-by-dmw-2026-10-20-evening).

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
