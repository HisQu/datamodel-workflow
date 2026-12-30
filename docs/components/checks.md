# C-D1 · Check contract and the embedded check engine

Status: draft for M2 · Owner: module D (`dmw.data`) · Container: DMW server ·
Language: Python 3.13

The part of knowledge data (module D, architecture §4.2) that runs checks. The rest of D
(extracted graphs, provenance, exports) is [knowledge-data.md](knowledge-data.md) (M6).

## Responsibility

Answer one question in one call: "run these shapes, these competency-question queries and
these consistency checks on this data model version plus this data", and return one typed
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
| `model` | RDF graphs of the data model version: `RdfGraphSource(name, turtle)`; `name` is what the graph is, such as a `VersionRef` |
| `data` | further RDF graphs to check together with the data model (examples, extracted data); empty in M2 |
| `shapes_checks` | `ShapesCheck(check_id, shapes, inference, title)`, one per shapes graph |
| `test_data_checks` | `TestDataCheck(check_id, title, data, expected_violations)`: data checked alone with the model (X-05, below) |
| `competency_question_checks` | `CompetencyQuestionCheck(check_id, title, query, expected, inference, test_data)`; `query` may be `None` |
| `run_consistency_checks` | whether to add the two consistency checks below |

`inference` is `none` (the graphs as written) or `owl_2_rl` (with the OWL 2 RL closure).
`expected` is `None`, `BooleanAnswer(value)`, `AtLeastOneSolution()` or
`ExactSolutions(variables, rows)` (content spec D-10).

**Report** (`CheckReport`): the engine's name and versions, the number of asserted triples,
the number after inference (if inference ran), and exactly one `CheckResult` per
requested check, in the pipeline's order (F72): the consistency checks, then the shapes
checks, then the test data, then the competency questions, each group in request order;
unless the run asks for more checks than `maximum_checks_per_run`: then none runs and the
report has one result of kind `run`, `cannot_run` (`too_many_checks`). Its overall status is
`fail` if any check failed, else `cannot_run` if any could not run, else `pass` if any
passed or none was asked, else `not_checked`: questions alone never make a pass.

**Result** (`CheckResult`): `check_id`, `kind` (`shapes`, `test_data`, `competency_question`,
`consistency`, `unsatisfiable_classes`, `run`), `status`, a `title` saying what was checked in
words (a question's text, a shapes item's or test data's name; `None` for the engine's own
checks; H-01), a one-line `summary`, for a reasoning
check that ran the `rule_set` it ran (the engine's name for it and every rule, so a pass
claims no more than those rules show; D4, 2026-10-26), and:

| Status | Means | Carries |
|---|---|---|
| `pass` | the check ran to the end and found nothing; a question gave its expected answer | for a question: the solution count |
| `fail` | the check ran to the end and found problems | findings |
| `cannot_run` | the check did not run, or not to the end | a `CannotRunReason` and a message |
| `not_checked` | a competency question with nothing to compare: no query, or no expected answer (H-01) | for a query that ran: the solution count |
| `not_checked`, of kind `run` | module B's, never an engine's: a run whose process checks its caller left out holds `process:run` alone, from engine `none` with no triples (ADR-0037, amendment 4) | nothing |

A check never passes partly: anything that stops it early is `cannot_run`. A question
passes only by giving its expected answer. One without a query runs nothing; one without
an expected answer still runs, so a broken query shows, and keeps its count (PG-4's
on-demand questions). A `not_checked` model question the change set adds or changes needs
the acknowledgement at a merge, as a check that did not run does ([reviews.md
R-3](reviews.md#r-3--inconsistency-and-new-shapes-violations-block-a-merge-other-open-findings-need-an-acknowledgement-q-40),
D-2, 30 Oct): it asks, it checks nothing. One the change leaves alone needs none, and neither
does a process question, which PG-4 asks on demand by design, or a `process:run` left out.

**Test data** (X-05). A few-shot example with `expected_violations` (content D-10) is test
data: checked alone with the model, never with the other examples or other test data, in
graphs of its own built on first use. Every shapes check of the request runs on it, and
together they must report exactly its expected violations, each a focus IRI and a SHACL
constraint component, in any order; none expected: it must conform. Only violations on
the test data's own IRIs count (a violation of the model itself is the model's shapes
check's to report); a blank-node or missing focus always counts, so nothing is left out
to pass. A question may name test data (`test_data`) and is then asked over the model and
that data only; naming test data the request lacks is `cannot_run` (`invalid_input`). So
data that must fail shows whether a shape still fires, and a question's expected answer
rests on fixed data, not on whichever examples the version holds.

`CannotRunReason`: `input_too_large`, `inference_too_large`, `time_limit_exceeded`,
`result_too_large`, `invalid_input` (a data model or data graph does not parse),
`invalid_shapes`, `invalid_query`, `invalid_expected_result`, `engine_failed`.
`time_limit_exceeded` and `engine_failed` are transient (`CannotRunReason.is_transient`):
the same check may pass when run again. The others depend on the input or the data model
version and give the same result every time.

**Reuse of a report** (module B's `CheckResultCache`, #281 F2 and F5). A report is kept
in memory under the engine's identity and the whole request, and every caller with an
equal request reads it. A report with a check that could not run is not kept, except one
whose only reason is `time_limit_exceeded`. That one answers only a page's own look (the
review page opening a change set, the Data model page reading a version's checks), so
looking again does not run into the same limit again; the page shows that the checks did
not finish in time and offers "Check this version", which runs them again (the review
page's for a change set, the Data model page's for a version: `again=true` on
`GET /projects/{project_id}/content/ontology/checks`). Every other caller runs the checks
again: a write, a person's or an agent's "Check this version", a seed's load (once for each
change set of its own whose merge only checks stopped for a transient reason stop: any other
open finding is one the load accepts or acknowledges anyway), a retried submission or
delivery, a release or step gate, and a base comparison. A request for a run never takes
what a page's start answered, its stored run or its look (`HeadCheckFlights`). Whether a
fresh run may help is the server's to say (`VersionChecks.may_run_again`: a check stopped by
the engine, `CannotRunReason.is_transient`); the page offers the button only then.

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

1. **Load.** Parse every data model and data graph with rdflib into one asserted graph,
   counting triples. Over `maximum_input_triples`: every check is `cannot_run`
   (`input_too_large`). A graph that does not parse: every check is `cannot_run`
   (`invalid_input`, naming the graph).
2. **Reason, once, before the first check that needs it.** `reasonable` (Rust)
   materialises the closure in the configured profile (`reasoning_profile`, today only
   `owl_2_rl`). Two kinds of bookkeeping triples it adds are dropped, because they are true
   of everything and would trip shapes: `?x rdf:type owl:Thing`, and triples about the W3C
   vocabularies' own terms (`owl:Thing a owl:Class`). `reasonable` leaves out property
   chains (`prp-spo2`), a gap in that component: until it applies the rule, DMW runs each
   `owl:propertyChainAxiom` as a SPARQL path (`data/checks/dataset/embedded/property_chains.py`), to its own
   fixpoint in each round of the closure and before the derivation rules (DR-1), so what a
   chain adds is reasoned on again. A chain list that loops or names an IRI a query can't
   write is skipped, as a reasoner skips an axiom it can't read. The stopgap goes once the
   pinned `reasonable` applies `prp-spo2`. Over `maximum_inferred_triples`: checks that
   need inference are `cannot_run` (`inference_too_large`).

Then the checks run in the pipeline's order (F72): consistency and unsatisfiable classes on
the closure, then shapes, then competency questions. A shapes or question item says whether
it reads the closure (`inference: owl_2_rl`) or the graph as written (`none`).

3. **Consistency** (on the inferred graph). OWL 2 RL detects inconsistency only through
   its rules whose head is *false*. DMW runs those as SPARQL over the closure, because
   `reasonable` materialises but never reports them: `cax-dw` and `cax-adc` (an individual
   in two disjoint classes), `cls-nothing2` (a member of `owl:Nothing`), `cls-com` (in a
   class and its complement), `prp-irp` (irreflexive property used reflexively),
   `prp-asyp` (asymmetric property both ways), `prp-pdw` (disjoint properties on one
   pair), `eq-diff1` (same and different). The result's rule set is `OWL 2 RL subset` with
   these eight rules: OWL 2 RL has more rules with a false head (`prp-npa1`, `prp-npa2`,
   `prp-adp`, `cls-maxc1`, `cls-maxqc1`, `cls-maxqc2`, `eq-diff2`, `eq-diff3`, `eq-irp`,
   `dt-not-type`), so a pass is no proof of consistency (AUD-12).
4. **Unsatisfiable classes** (on the inferred graph): a named class that is a subclass of
   `owl:Nothing`, or of two disjoint classes (rule set `OWL 2 RL closure patterns`). Full DL classification is out of reach of
   RL; NRESE fills it behind the same contract (Q-4; no Konclude, V17).
5. **Shapes.** The configured SHACL engine (`shacl_engine`, see
   [SHACL engines](check-engines.md)) validates the asserted or the inferred graph
   against each shapes graph, with SHACL-SPARQL constraints on and no inference, SHACL-AF
   or JavaScript of its own (so no shape can add triples). Only `sh:Violation` fails a
   check; warnings and infos are listed as findings of a passing check.
6. **Competency questions.** The asserted or inferred graph is loaded into an in-memory
   Oxigraph store (read-only use) and the query runs there. `ASK` gives a boolean;
   `SELECT` gives solutions, read one by one up to `maximum_query_solutions` (more:
   `result_too_large`); `CONSTRUCT` and `DESCRIBE` count triples. Compared with the
   expected result if given (`pass` or `fail` with what differs); otherwise `not_checked`
   with "ran, N results" (H-01, the outcomes above). Syntax errors and federated queries (`SERVICE`): `invalid_query`.

The definition checks in code come before the pipeline: a commit that fails them is refused
(process-governance.md PG-3), so no check run sees it.

Inferred graphs, Oxigraph stores and parsed shapes are built at most once per run and
dropped when the run ends.

## Limits and scheduling (NFR-10)

Section `[data.checks]` in `configuration_defaults.toml`:

| Setting | Default | Meaning |
|---|---|---|
| `maximum_input_triples` | 200000 | asserted triples of data model plus data |
| `maximum_inferred_triples` | 1000000 | triples after OWL 2 RL closure |
| `maximum_run_seconds` | 60 | wall-clock budget of one run |
| `maximum_query_solutions` | 10000 | solutions (or triples) one query may return |
| `maximum_findings_per_check` | 100 | findings listed per check |
| `maximum_checks_per_run` | 1000 | checks one run may hold; a run asking for more runs none and answers with one `run` result, `cannot_run` (`too_many_checks`), naming the requested and omitted counts (D4; Sol review round 3: 64,000 passing shapes made a 16.9 MB report) |
| `maximum_concurrent_runs` | 1 | runs at the same time; others wait their turn |
| `worker_processes` | `true` | run checks in worker processes the server starts (one per concurrent run), so a run never stalls the API's answers (#281, F4); `false` runs them on threads of the server's own process |
| `worker_idle_stop_seconds` | 600 | a check worker no run used for this long stops and frees its memory (about 90 MB); the next run starts it again, a few seconds later |
| `shacl_engine` | `pyshacl_oxigraph` | which library runs shapes: `pyshacl_oxigraph`, `pyshacl_rdflib` or `rudof` ([SHACL engines](check-engines.md)) |
| `reasoning_profile` | `owl_2_rl` | the OWL 2 profile of the closure (F72); full OWL 2 DL joins with NRESE |

- A run executes in a check worker (`check_worker.py`), a child process the server starts
  with its first run and keeps alive through the kernel's one owner of that job,
  `dmw.kernel.child_processes` (start, ready handshake, restart with back-off, stop;
  Johannes, 18 Dec: "Child process"). One frame goes in (a `CheckRequest`) and one comes out
  (a `CheckReport`), so any engine can serve behind it. A run is pure Python that holds
  the GIL from start to end; on a thread of the server it stalled every API answer for
  its length (#281). There are `maximum_concurrent_runs` workers, each running one run
  at a time on its own main thread, so memory is bounded by that many runs and the others
  wait their turn. A worker that dies fails only the run it held, each of its checks
  `cannot_run` (`engine_failed`), never a pass; the next run starts a new worker. With
  `worker_processes = false` (tests, tools) the runs execute on as many engine threads of
  the server's own process instead.
- The time budget starts when the run starts. Before each step the engine checks it;
  checks not started in time are `cannot_run` (`time_limit_exceeded`). A step that has
  started (one shapes validation, one query, the closure) cannot be interrupted inside
  the process, so a run can overshoot by that step. The triple limits keep each step
  bounded in practice. The check worker gives the hard bound (Q-39): a run still going at
  twice its budget plus 30 s ends its worker, and its checks read `time_limit_exceeded`.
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
  (`data/sparql_guard.py`, the one guard module D's SPARQL passes), because rdflib and Oxigraph both follow `SERVICE`: such shapes are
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
([SHACL engines](check-engines.md)).

## SHACL engines (FR-DATA-7)

Which library runs shapes behind this contract (`data.checks.shacl_engine`: SE-1 one
setting and the same findings, SE-2 the SHACL features DMW's shapes use, SE-3 what rudof
runs, SE-4 NRESE later, and the measured choice of `pyshacl_oxigraph`) is in
[check-engines.md](check-engines.md).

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
reference vocabulary: they are the RG data model itself, as pinned upstream modules (TA-2). Library
items know only the role. A reference vocabulary is **bound, never imported**: it never
becomes an ontology module, and its triples never enter the data model or its closure.

### TA-2 · Context graphs in the check contract

`CheckRequest` gains `context_graphs`: named graphs that checks may read but never check.

| Field | Meaning |
|---|---|
| `context_graphs` | `ContextGraph(iri, sources)`: named graphs a SHACL-SPARQL constraint or a competency question reads with `GRAPH <iri> { … }`. They are not part of the checked graph, so no shape targets their nodes, the OWL 2 RL closure leaves them out, and a plain pattern does not see them. Their triples count towards `maximum_input_triples`; one that does not parse makes every check `cannot_run` (`invalid_input`). |

Module B fills two of them for the data model's request; their IRIs are fixed, so shapes can
name them:

| Graph | Holds |
|---|---|
| `urn:dmw:check-graph:reference-vocabularies` | every vocabulary the project binds by role (TA-1), merged, and `?p a dmwt:TriggerProperty` for each of their trigger properties |
| `urn:dmw:check-graph:change-context` | `?t a dmwt:NewTerm` for each class, object property and datatype property declared at the change set's head but not at its base, and `?p a dmwt:TriggerProperty` for each property the project's term properties (`term_properties` role) list under `trigger` |

A run with no change set (a base the conflict check compares with) gets no change context.
Neither does a change set's head that adds no `dmwt:NewTerm` (as built 2026-12-26, #363). Its
merged version then asks the same, unless another merge changed the check's inputs meanwhile,
and reads the head's report while it is kept.
A project that binds no reference vocabulary gets an empty reference graph. Both graphs are
derived per run, never stored.

**Pinned upstream modules** (built provisionally 2026-10-20 for the RG ontology move,
OM-P-2 and OMQ-8 in [ontology-move.md](../demo/rg/ontology-move.md), awaiting Johannes). A
project that builds on another team's ontology records each module item's upstream file
(repository, commit, path, the source file's SHA-256, licence), optionally the stored item's
SHA-256 (`item_sha256`), the licensor's `permission` with its scope, and the named
`transformation` from source to item, in an artifact of
schema `dmw-upstream-modules/1`, bound by the role `upstream_modules`
(`content/term_alignment/upstream_modules.py`). In the change set that adds or moves a
module's pin to another source file (an import or a repin; a new `item_sha256` alone moves
nothing), the terms that module declares are not `dmwt:NewTerm`:
they are the upstream owner's, and aligning them is a later Workflow run. A change set that
edits a pinned module without moving its pin gets every rule, so a local edit cannot slip a
term past them. An unreadable pins artifact exempts nothing. A change set may not write pins
that name one module twice or a repository that is not a plain address (no user, password,
query or fragment): credentials come from external connections, never from a pin. Both are
refused as `DEFINITION_INVALID` (rules `one_pin_per_module`, `plain_repository`), naming
the module, never the address. Pins already stored are read as they are, and every read
that shows them shows such an address without its credentials (`shown_artifact`, the pin
owner's projection): the item's REST body, an agent's item input, a skill's bundled file,
the ontology listing, the MCP module listing and every message. Only the exact-bytes reads
(the item file and seed export) serve the stored file as it is. Stored pins that name a module twice are ambiguous:
the bound-pin reader refuses them, so they exempt no term and no import plans on them.

**Shipped DMW ontologies** (built provisionally 2026-12-09, awaiting Johannes; the b266
rehearsal from live). A module whose graph is exactly a DMW ontology this server ships,
release or pre-release (`released-ontologies.toml`), as a seed's `released_modules` loads it
(J-15 a), brings the release's terms: they are not `dmwt:NewTerm`, and the lexical matcher
proposes no duplicates of them (curation-ui.md CU-6), as for a moved pin above. They change
with DMW's code (`ontology-moves-with-dmw`), are reviewed there and released by Johannes, so a
load that moves the DMW library to a newer shipped ontology is not stopped by candidates for
its own terms. The matcher's question about them is therefore asked nowhere else: a term a
pre-release adds that resembles an existing one is for the code review that adds it. The module is told
by its content, never by its name or version label (`shipped_release_modules`).

**Pinned files of other kinds** (built provisionally 2026-12-03, awaiting Johannes; M6). A pin
may bind an upstream file to an item other than a module, and the import follows it the same
way (`content/term_alignment/upstream_items.py`). A Markdown artifact (a guide, a profile)
takes the file as its text, and a few-shot example (a worked example) as its output Turtle.
Everything else the item holds stays as the project wrote it. A pin's `module` names that
item; the field, the schema and the role keep the word from when only modules were pinned.
Any other kind takes no file and is refused by its ID (rule `pinned_kind`); only an item in the
project's own tree is replaced. A file bound after an import names the commit its item holds it
from. The import's key also names the repository's binding (which item follows which file, as
canonical JSON, hashed whole), so a commit proposed or imported before opens a change set of its
own for a newly bound file. Pins moved to other commits keep their key. A change set is resumed
under a key only while the pins at its base bind what the pins bind now; one stored under the
key used before 3 Dec, which names no binding, is resumed on the same terms. A pinned path holds
no control character.

**Pinned skills** (built provisionally 2026-12-07, awaiting Johannes; M6, J-XD2). A pin may bind
an Agent Skills `SKILL.md` to a skill item: its frontmatter gives the skill's name and
description, its body the instructions (`skill_rendering.read_skill_file`, the inverse of the
rendering), and the skill's bundled files stay as bound. `import_upstream_modules@1` with a
`folder` adopts a skill folder of a named repository and version (`upstream_skills.py`): one
change set that creates the skill and one Markdown artifact per file under `references/`, which
the skill bundles by item ID, and adds a pin for every file to the bound pins, so the import
follows them from then on. A folder holding anything else (`scripts/`, `assets/`, a reference
that is not Markdown), a file the pins already follow, or a branch beside the one the
repository's pins follow is refused, naming the cause. A project that binds no
`upstream_modules` artifact is refused too; it binds one first. Keyed by repository, folder
and commit, so one commit opens one change set.

**Pinning new files and retiring replaced items** (built provisionally 2026-12-09, awaiting
Johannes; Daniel's self-service import, Johannes 9 Dec 16:40). An import names, besides the
version, files of that version to pin as new items (`add`, one per line: `<path> as <kind>`,
the kind `module`, `shapes`, `rule`, `guide` or `example`; an example names the corpus entry
that is its input, `<path> as example for <entry key>`, read from the Run's corpus) and items
to retire (`retire`, one item ID per line: a few-shot example, module, shapes graph or
derivation rule; a guide or a skill is retired through its lifecycle). The one change set moves
the pins, creates each new item from its file (`upstream_items.new_pinned_item`, named by its
file name; a new shapes graph checks without inference until its curators set it) with a pin of
its own, and removes each retired item with its pin, which the import then no longer reads.
An added path the kept pins follow already, a file the commit lacks, an entry the corpus lacks
and an item the project lacks are refused, naming the cause (`upstream_changes.py`). With
either input set the import is keyed by them too, so it never resumes a plain import's change
set; without them its key is the one it had.

**Following an upstream branch** (built provisionally 2026-11-30, awaiting Johannes; design
"Daniel's ontology loop", gap 4). A repository whose pins all follow one branch or tag (`ref`;
a person's import naming a branch sets it) is read every `[content.hosting]
upstream_follow_interval_seconds` (3600; 0 never) by `api/upstream_follows.py`. When the branch
names a commit the pins don't, the installation proposes the import as one change set keyed by
the repository and that commit (`UpstreamImports.proposed_update`), so a commit is proposed
once, even after a person scrapped it. A person's import (`builtin:import_upstream_modules@1`)
takes the same path and key, whoever asks first, so it never opens a second change set for a
commit, even when both ask at once: module B reserves the key for the whole project
(`key_shared`, one unique index), and a later asker resumes the change set as its first
proposer's. A branch the pins don't follow yet is keyed by it too. The key is the server's
own: a person's or agent's own key never reaches a change set reserved under it (built
provisionally 2026-12-02).
On the data model page, beside the newest version's modules, one line takes the version to
import: a repository link in any usual form (https or ssh, `git@github.com:`, with or without
`.git`, a `/tree/`, `/commit/`, `/releases/tag/` or download link), a branch, tag or commit, or
nothing for the branch the pins follow. Module B reads it once, in
`term_alignment/version_references.py`, both for the page's "Repository …, branch or tag …"
line (`POST …/content/ontology/upstream-version`, the line in the body) and for the import; a part it can't read is
refused as `repository_reference_unreadable`, naming that part (address-like text it can't
show without a user part is withheld). A Run's start reads the import's version input with
the same reader before the Thread stores it (`start_values.read_builtin_inputs`), and the
preview says whether the line names a commit by B's one rule (`is_commit`). "Check for a new version"
prepares a Run of the Workflow whose purpose is `import_upstream`, with the line as written
(ADR-0026 D6; built provisionally 2026-12-03, Daniel's and Johannes's session). It never merges. Above it, the page lists the imports that wait for review or revision, newest first, each a link to its review (`GET …/content/upstream-imports`: the open or sent-back change sets proposed under an import's key, `FOLLOW_KEY_PREFIX`; Johannes, 16 Dec 19:54: "Just from the datamodel page alone how to do that"). A private repository is read only through the project's
binding of it. Before proposing, a three-way check per changed item compares the item as last
imported (`item_sha256`), as stored, and as derived from the new file
(`lost_local_edits`): an edit made in DMW that the new file lacks stops the proposal, logged
with the rule `local_edits`; an edit the new file holds moves on. Pins without `item_sha256`
can't tell an edit apart, so only a new file that gives the stored item exactly is taken.
An import's change set is checked like every change set: the whole model at its head, with the
project's few-shot examples without expected violations as data, so a new file that makes a
worked example contradictory fails the consistency check and blocks the merge (Q-40).
**Dry run** (#289; built provisionally 2026-12-18, awaiting acceptance). "What would it do?"
beside "Check for a new version" asks the same read with `preview`
(`POST …/content/ontology/upstream-version?preview=true`, `propose_change`). Module B reads the
version through the caller's grants and makes the import's edits as the Run would
(`UpstreamImports.planned_edits`, refused as the import is), writes them as a commit no ref
names (`prospective_commit`), and reads it as the review reads a head
(`services/project/upstream_previews.py`): each module's release before and after, the term
changes, the items the import leaves as they are that name a term it removes (from the
conflict check's own `outcome`), how many others use a term whose meaning changes, and what
the merge would refuse in the document view (`DocumentViewAdmission.brought_between`, DV-3).
Nothing is proposed or stored. The reasoning and shape checks stay with the change set the
import opens: they cost minutes, and the review shows them.

**Licences of pinned files** (built provisionally 2026-12-09, awaiting acceptance; the
orchestrator's contract and its reading of the CC ND 4.0 legal code, §2(a)(1)(B), that day).
An import writes into each pin the licence its file's ontology header declares
(`dcterms:license` or `cc:license`), else the one licence the import's other files declare (an
ontology split over files declares it in one header), else the pin keeps its own; a Creative
Commons licence IRI is kept by its short name (`CC BY-NC-ND 4.0`). The review lists a changed
licence beside the module's releases. A module's name says no version: the version is the one
its file declares (`owl:versionInfo`), shown beside the name wherever the module is listed, and
an import drops a version number a name says, and those the pins' description says, as edits
of its change set (Johannes, 16 Dec: "the version is not in the filename but in the file
itself"; `term_alignment/upstream_licences.py`, `upstream_items.unversioned`). That holds for
every module of the imported repository, not only those whose file changes: a module the
import leaves as it is whose stored name still says a number is renamed in the same change
set, and its pin then names the renamed item, so the next import sees no edit made in DMW; a
module edited in DMW keeps its pin's hash and stays an edit (`ImportedFiles.renamed`; #284,
package follow-path). A curator's rename is a change beside the file, which the
next import keeps (`edited_beside_file`). The page of an item a pin names says where it came from: the file and its repository, that DMW stores it in canonical form (content.md D-9), and a link to the original file at the pinned commit (the commit is not shown as text: the screen-wording check shows no ID) where DMW knows the host's file pages (`GET …/content/upstream-file`, `remote_addresses.file_at_commit`, GitHub today; Johannes, 16 Dec 20:42: "Yes pls solve it so that the original file is viewable by the link but the dmw functionality under the hood works as expected"). A pinned item may
be edited in DMW; it then differs from its upstream file (its stored file is not the pin's
`item_sha256`; a pin without one counts as differing), which the module overview and the
review of the change that made it show. A licence that forbids derivatives (a Creative Commons
`ND` licence) forbids sharing changed copies, not making them: no ontology release
(`OntologyReleaseService.prepare`) and no dataset release, package download or export (they
carry every module of their content version, through `ReleaseSources.model_modules`) carries a
pinned item that differs under such a licence; they are refused with the rule
`no_derivatives`, naming the items and licences. An unchanged item is published as its owners
published it. A licence binds licensees, not its licensor: a project's own, unpinned modules
are never refused, and a pin may record the licensor's permission (`permission`: who granted
it, when, its scope, and whether it allows publishing changes, which it does not unless it says
so). Use within the project needs no permission; only one that allows publishing changes lifts
the refusal for its item. A non-commercial licence
needs no mechanism; the pin shows it.
Addresses are read, shown, admitted and compared
by one owner (`kernel/remote_addresses.py`), shared with module A's GitHub locator and
connection leases and with corpus seeds: host names without case, an IPv6 host with its
brackets, paths as written and a query as part of them, but on GitHub, where owner and name
compare by one key (`github_repository_key`, without case) and `.git` is optional; text, titles and logs show host and path only,
and the Git read refuses an address the URL parser can't read. One project's failure stops
only it. A stopping server starts no further `git` (`GitNotStarted`, checked in the step that
starts it) and cancels a running check: `git` is killed with what it started, within a
30-second grace.

**Proposing a reviewed change upstream** (M6, the ontology loop; Johannes, 3 Dec: "Draft PR
now"; built provisionally 2026-12-03, awaiting Johannes). The library Workflow "Data
modelling, proposed upstream" runs Modelling mode unchanged as its part `model`, which exports its reviewed
change set (`reviewed`), then `builtin:propose_upstream_change@1`. The step acts as the curator
who asked to merge in the review (`reviewed_merge`, shared with the merge step) and needs
`make_release` (reused, awaiting Johannes), so only people who start this Workflow need it,
never Modelling mode's. Module B (`UpstreamProposals`) reads the pins at the change set's base
and the pinned files at the imported commit and at the head of the followed branch. The files
are written by hand, so DMW places the change exactly or refuses it
(`term_alignment/upstream_patches.py`, `rdf/turtle_statements.py`). The change is operations on
values per slot (a named term and a predicate), compared as the import read the file; an
operation the file holds already is skipped. A removed value's statement is re-laid alone in
canonical layout, and the pull request names it. An added value of a term in the file is a new
statement after its last one; a new term is appended. Every other byte stays, line endings
included. Refused with `CONTENT_VERSION_CONFLICT`, naming the statement to edit upstream by
hand: a slot that lacks a removed value but needs an added one (rule
`earlier_change_not_upstream`, an earlier DMW change upstream lacks), a statement to re-lay that
holds a comment (`commented_statement`), a change no named term owns (`no_named_owner`), or a
result that is not exactly the expected graph (`not_exact`). The branch `dmw/change-set-<id>` is
cut from the imported commit (`base_commit` of module A's `GitHubRepositoryWriter`), which
module A finds in the history of the followed branch before the write (a tag or a rewritten
branch is refused, rule `base_branch`) and again after it: rewritten meanwhile, the draft's
title and body say so, and so does the Run ("base rewritten"). A file the branch changed since
the import is named as moved on the Run and in the pull request, and Git shows the conflict:
never an overwrite. A branch or pull request found again counts only on that commit and takes
the new body. The body names the Thread, the change set and its competency
questions (the CQ Manager ID where one was imported). One pull request carries one
repository's modules imported at one commit from one branch, one module per file. Module A
resolves the pinned address on the App's own GitHub host (`locate_repository`), reads the
installation's grants first and refuses with `PERMISSION_DENIED`, rule `app_permission`,
naming what is missing (`contents: write`), also when GitHub refuses the token saying its
permissions are not granted; another refusal gives GitHub's own message. The Run records the pull request in the step's text; a rerun finds the same one by
its content. After the upstream merges, the import of that commit takes the same graph, so
`lost_local_edits` lets it pass.

**Library data model shapes.** A pinned library's shapes and questions with `graph: model` join
the project's data model request, as its process checks already do (PG-5), so a generic shape is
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
definition, and both live in a project's data model. **Accepted by Johannes 2026-10-20**
([statement](../sources/johannes-intent-2026-10-20.md#term-alignment-as-built-workflows-the-terms-dmws-own-model-same-day-verbatim)):
the three annotation properties and their names.

### TA-4 · Alignment shapes on every change set

A shapes item "DMW term alignment shapes" in the DMW library (`graph: model`), authored in
the app by the process engineer. Every rule fires only for terms in the change context, so
existing terms and other projects' unchanged data models are unaffected.

| ID | Rule | Severity |
|---|---|---|
| AL-1 | A new term has a SKOS mapping into the reference graph or a `dmwt:noReferenceMatch` reason (only when the project binds a reference vocabulary). | violation |
| AL-2 | Every trigger value of a new term has at least one `dmwt:attestedIn` segment reference. | violation |
| AL-3 | A reference concept shares a trigger form with a new term (case and spacing ignored), and the term has no mapping to it. | violation |
| AL-4 | A new term mapped to a reference concept has a parent that is neither that concept's parent nor mapped to it, and no `dmwt:parentDifference`. | warning |
| AL-5 | A new term with an exact or close match lacks trigger forms the reference concept has. | warning |

A violation a change brings blocks its merge (reviews.md R-3, Q-40 revised 29 Oct); a
curator sends the change set back. A deliberate difference is a reason in the change set:
`dmwt:noReferenceMatch` for AL-1. AL-3 has no such reason yet, so a deliberate homonym is
mapped, or AL-3 gains a reason through the library's review (open). Whether two
definitions mean the same is not checked by a rule: it is a human judgement (TA-6).

### TA-5 · Term candidates are a required input: PS-13

The propose step's `candidates` input, fed by "Find term candidates", is required. The
process check **PS-13** keeps it so for every step that proposes new terms:

| ID | Rule | Severity |
|---|---|---|
| PS-13 | Every use of a step that proposes `dmwp:OntologyModule` and has a required input feeds one of its required inputs from the output of a step that reads the role `reference_vocabularies`. Left out: a use whose required inputs all come from tool steps that run no LLM (an import or repin of pinned upstream modules). | violation if the Workflow or step is touched; warning otherwise |

The reference vocabularies are reference for proposing new terms only
([Johannes, 2026-10-21](../sources/johannes-intent-2026-10-21.md), "On PS-13"). Importing or
repinning pinned upstream modules proposes no new terms: "Import pinned upstream files"
reads the files with a tool that runs no LLM and proposes them unchanged, and their terms
are left out of the alignment rules (TA-2). The rule is about what a Workflow feeds a step,
so a step with no required input, such as "Talk to the process assistant", is left out too:
it works from a conversation and searches the reference vocabularies itself
(`search_reference_vocabularies`). New terms it proposes still pass the alignment rules (TA-4)
and curator review. Built provisionally, awaiting acceptance.

It runs on the process graph like PS-1 to PS-12. To follow a data link back to the step that
produced it, the process graph states P-Plan's `p-plan:isOutputVarOf` from each output
parameter to its workflow step (`dmwp:WorkflowStep`). The process graph does not record which MCP tools a step offers, so PS-13
cannot check that a conversational step offers the reference-vocabulary search.

### TA-6 · Review shows each mapped pair side by side

The review page lists, for each new term at the head with a SKOS mapping into a bound
reference vocabulary: the mapping, both labels, **both definitions side by side**, both
parents, and the evidence for each trigger. The AL findings appear in the checks panel as
any other finding. Read: `GET /api/content/change-sets/{change_set_id}/term-alignments`
(`read_project`, beside the other change-set reads), computed from the head's data model and the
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
data model. **(b) Alignment findings computed in code** in module B: simpler to test, but the
rules would be code, not encodable in the Workflow, which is what Johannes asked for.
Merging the reference into the data graph was rejected: shapes would target the
reference's own classes.

### As built (2026-10-20)

Built after Johannes accepted the design (above). Departures and additions:

- **Role name.** The role is `reference_vocabularies`, the name lane B already used for the
  matcher's settings artifact (`dmw-reference-vocabularies/1`); the brief said
  `reference_vocabulary`. One artifact names one to four vocabularies, so the role stays
  one binding. DMW now validates that schema at commit (`content/process/reference_vocabularies.py`).
  Why the names differed, and how DMW's own data model gets DMW's own checks: [Q-111](../open-questions.md#q-111--dmws-own-data-model-as-a-project-dmw-manages).
- **The vocabulary's Turtle** is the first fenced `turtle` block of its Markdown artifact.
  Tools read the same block by reference (`reference_vocabularies@1`, TR-B1b-01, 29 Oct),
  in ordered parts of at most one source unit (1 MiB) each, so its size is bounded only by
  the content limit;
  the descriptor's `path` and `sha256`, which named a workspace copy for the matcher
  (RGC-14), are retired and read by nothing.
- **An unreadable binding** (no artifact, no Turtle block, a descriptor off its schema)
  is `ContextGraph.problem`: every check of the run is `cannot_run` (`invalid_input`)
  naming the vocabulary, never a pass that read an empty reference graph.
- **DMW's terms vocabulary** is `server/src/dmw/kernel/dmw-terms.ttl` with the constants in
  `dmw.kernel.dmw_terms`; every data model request includes it as the data model graph "DMW terms
  vocabulary", so the alignment terms are declared wherever they are used. ID-6 adds the
  provenance terms to the same file.
- **New terms** are classes, object properties and datatype properties declared at the head
  and not at the change set's diff base (the merge base with `main`), from module B's data model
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

## Process checks: what counts as used (PS-6)

The process shapes ([process-governance.md](process-governance.md) PG-3) run on the process
graph through this contract. Since 2026-10-21 PS-6 ("no orphans") follows two more real
usage paths, so an item a project uses but no step pins is no longer reported:

- **Derivation.** An item that an active or draft item is derived from (an artifact's
  `derived_from`, `prov:wasDerivedFrom` in the graph) is used. Example: the RG's historians'
  taxonomy, from which the bound reference vocabularies descriptor is made.
- **A run's reviewed annotations.** An artifact of schema `dmw-annotation-set/1` is what a
  run's annotation step proposed ([processes.md](processes.md) P-7): the record of that
  run, which nothing reads as an input. The process graph types it `dmwp:AnnotationSet`,
  and PS-6 leaves it out, as it leaves out a top-level Workflow and the bindings. Saved
  runs are Thread records, outside the process graph, and none names these artifacts, so
  the type is what PS-6 can see.

On the RG seed this removes the five remaining PS-6 warnings (the taxonomy and four
annotation sets) without changing RG data. Built provisionally, awaiting acceptance.

**Inference (since `dmw-process` 1.0.0, 28 Oct).** The process graph states each node's most
specific class only (process-governance.md PG-1, VR-7), so the library's process shapes
items, "DMW process shapes" and "DMW process ontology cardinalities", set
`# inference: owl_2_rl`: their checks see the OWL 2 RL closure of the process graph with the
DMW process ontology, and a class target such as `dmwp:StepDefinition` reaches every step
definition. The process request still runs no consistency checks; reasoning first with
consistency on for every process check, in a profile the user configures, is
[F72](../decisions-frontend.md#f72--reasoning-before-shapes-and-competency-questions)'s
package, not built here.

## Derivation rules and the derived graph (DR)

Built provisionally, awaiting acceptance ([ADR-0048](../adr/0048-derivation-rules.md),
Proposed). Some data models state a value that follows from other data by a rule that OWL 2 RL
cannot express. FCX 0.6.0's review status is one: it follows from the latest decision of each
reader. Such a value is derived, never recorded. Without the rule, a shape that asks for it can
never pass.

### DR-1 · A project binds derivation rules as items

- **The item.** A `derivation_rule` item is a SPARQL CONSTRUCT query, stored as
  `derivation-rules/<shard>/<id>.rq`, format `dmw-derivation-rule/1`. The header is `#`
  comment lines, so the file is plain SPARQL.
- **Order and scope.** A version's rules, and its pinned libraries' after them, run on every
  closure of its model checks, test data included. They run in the order of their names, each
  rule reading what the ones before it gave.
- **The loop.** OWL 2 RL reasoning, then the rules, then the reasoning again, until a round
  adds nothing. This is FCX's `closure.py` loop on DMW's one reasoner.
- **What a rule may do.** A rule only adds. It is refused as a check result in these cases:
  it is an update or another query form, it makes blank nodes (it could never settle), it
  calls another server (`SERVICE`), or it has not settled after eight rounds. Every check that
  reads the closure is then `cannot_run`, naming the rule. Checks on the recorded graph still
  run.
- **Cost.** It is bounded by the run's limits on inferred triples and time.
- **Pins.** An upstream pin may bind a rule file. The file fills the query, and the item's name
  stays the project's.

### DR-2 · The derived graph

- **Definition.** The derived graph of some data is what the closure holds beyond the recorded
  triples. It covers the IRIs the data describe or that only a rule names, and never a term
  the data model describes.
- **Lifetime.** It is rebuilt on every use and never stored. Equal inputs give equal, sorted
  N-Triples.
- **Who reads it:**
  - **Checks.** Shapes and questions on the closure (`owl_2_rl`, and extraction's shapes on
    the closure) see it. Shapes and questions on the recorded graph (`none`) do not.
  - **The regest view.** Each result carries `derived`, the derived graph's rows (classes and
    names left out, as in statements). If the rules could not run, it carries
    `derived_problem` instead. A version without rules derives nothing and skips the engine.
  - **Exports.** A dataset version's export carries the members' derived graph as its own
    named graph, `<dataset version>/derived`. It is rebuilt with the model version the release
    was checked against. The package download, and its digest, stay the recorded quads.

### DR-3 · Shapes that judge the recorded graph

- **Header key.** A shapes item may name node shapes, in its header line `# recorded_shapes:
  <iri> …`, that always validate the recorded graph, whatever its inference and extraction's
  closure say. Example: "data never record a status", which on the closure would refuse every
  derived status. FCX's own runner hard-codes the same split for `es:StatusIsDerived`.
- **Errors.** A name the shapes graph does not declare as a node shape makes the check
  `cannot_run`.
- **Pins.** The key is the item's own header, so a pinned upstream shapes file stays as
  upstream wrote it, and the pin's `sha256` hashes that file alone.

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

**Fuller reasoning for releases (D4, 2026-10-26).** A release runs the consistency checks
on its merged members (knowledge-data.md, "As built: release checks"). What runs there is
the fullest reasoning available today: the `reasonable` OWL 2 RL closure and the eight
false-head rules (`OWL 2 RL subset`), plus the four unsatisfiable-class patterns; each
result names its rule set. The [NRESE A/B](../research/2026-10-21-nrese-check-ab.md) shows
what is missing: `dt-not-type` (it makes the RG data model plus the historians' taxonomy
inconsistent, AB-3 a), `scm-int` (closed since in DMW's own pattern), and the DL cases
(union, existential, cardinality; one DL-only inconsistency). Options, none built:

| Option | Gains | Costs |
|---|---|---|
| (a) The remaining OWL 2 RL false-head rules as SPARQL in the embedded engine (`prp-npa1`, `prp-npa2`, `prp-adp`, `cls-maxc1`, `cls-maxqc1`, `cls-maxqc2`, `eq-diff2`, `eq-diff3`, `eq-irp`, `dt-not-type`) | complete RL inconsistency detection, the rule set becomes "OWL 2 RL"; no new infrastructure; module D alone | more SPARQL time on large closures (AB-4); `dt-not-type` needs literal value-space checks that `reasonable` does not do; new findings may appear on change sets that passed before |
| (b) A `CheckEngine` adapter for NRESE's reasoning (`dmw-store-check/1`) | RL as in (a) plus EL/DL unsatisfiable classes and, through the repository route, DL consistency | a running NRESE service beside the server (Q-39's worker); upstream needs N-1 to N-4 of the A/B (DL `consistent` in the draft reply, named violations, no vacuous unsatisfiable list, a build revision) as pull requests to OWL-RS (rule:reuse-components) |
| (c) GraphDB or another JVM reasoner | mature RL | rejected by rule:native-low-memory |

Recommendation: (a) now, as the owner's next change of the embedded engine, because it needs
no infrastructure and closes the gap the A/B found on real RG data; (b) when Q-39's worker
exists. Johannes decides; until then the UI states "OWL 2 RL subset: 8 rules".

## Carry-over

None. v1's capability-based store check (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/store_check.py`)
was read as evidence that a narrow request/report contract is enough; nothing is carried.
