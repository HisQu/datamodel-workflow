# C-D1 · SHACL engines (FR-DATA-7)

Owner: module D (`dmw.data`). Part of
[checks.md](checks.md), the check contract and its embedded engine: which library runs a
shapes check behind `CheckEngine`, chosen by `data.checks.shacl_engine`. Moved out of
checks.md on 2026-10-21 to keep that file short; the IDs SE-1 to SE-4 are unchanged, and
TA-2 (context graphs) is in [checks.md](checks.md#ta-2--context-graphs-in-the-check-contract).

Approved by Johannes 2026-10-21 ("Python performance",
[verbatim](../sources/johannes-intent-2026-10-21.md)): move SHACL from pure Python to a Rust
engine behind the check contract, rudof now and NRESE later, without changing results. Measured
first by [PERF-3](../research/2026-10-21-python-performance.md#perf-3-why-the-check-run-is-slow):
SPARQL parsing and rdflib's evaluation of about 950 SHACL-SPARQL queries per RG run.

## SE-1 · One setting, one interface, the same findings

`data.checks.shacl_engine` picks the engine inside the embedded RDF engine
(`data/checks/dataset/embedded/`); `shacl/validators.py` there hides it behind
`ShaclValidator.validate(shapes, data)`. Every engine returns pySHACL-shaped results graphs,
which `embedded/shapes_data.py` reads into the engine port's plain `ShaclResult` rows
(`dataset/ports.py`); the shapes rules (DR-3, refusals, held focus, involved triple) are
`dataset/shapes_rules.py`'s, once for every engine, so `shapes.py` builds findings one way.
The report's `engine` names the choice and the library versions (`dmw-embedded-checks/2 (SHACL engine pyshacl_oxigraph;
pyshacl 0.40.2, reasonable …)`); `EmbeddedCheckEngine.cache_identity` adds the limits, for
callers that store reports.

The second engine below the port, `dataset/nrese/` (ADR-0049), runs a check on an NRESE
server through `dmw/data/nrese/client.py`. Each run gets two throwaway repositories: one stores
every graph, the other reasons in OWL 2 RL. Both engines print terms and lines one way,
Oxigraph's (`dataset/oxigraph_printing.py`). No setting selects it yet. SHACL on NRESE is
slice 5, and an inconsistent input waits for NRESE to hold one (G-24).
`tests/data/nrese_engine_plugin.py` runs the check tests on it.
OWL 2 DL is NRESE's alone: the port's `classify` sends the ontology as read, the model and
held sources and never the data, shapes, test data or context graphs, to a third repository and
reads its classification. `classification.py` turns the answer into the `dl_consistency` and
`dl_unsatisfiable_classes` results, each naming the sources it holds for (`classified`); what
NRESE leaves undecided is `cannot_run` (`undecided`) with its reason, never a pass. The embedded
engine answers `profile_unavailable`. The DL run that calls it is slice 4c (ADR-0049 decision 7).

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
String literals in native results take the form the run's graphs hold
(`shacl/literal_forms.py`): rudof writes `"a"^^xsd:string` and pySHACL on Oxigraph (from
0.40.2) writes `"a"`, where rdflib keeps the form it parsed; either would otherwise name
another term and mark an asserted triple as inferred. Writing a result counts none of the
checked graph: pySHACL 0.40.1 asked the data graph's truth value for every result, which its
Oxigraph graph answered by counting the whole store; DMW requires 0.40.2, which does not
(as built, 2026-11-04).

## SE-2 · What DMW's shapes use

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

## SE-3 · rudof gets only what it runs faithfully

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

## SE-4 · NRESE later

NRESE's SHACL (OWL-RS `docs/design/shacl.md`, slices C1a to C3 done) covers SHACL Core and
SHACL-SPARQL and passes the W3C suites. As a `ShaclValidator` behind this contract it
would need: (1) the checked graph as the data graph and the context graphs readable by
`GRAPH <iri>` in SPARQL constraints, never targeted; (2) the closure DMW computed, read as
asserted (its own reasoner's closure could differ); (3) pySHACL's messages or a documented
message mapping, since DMW shows them and NRESE leaves defaults free; (4) blank-node
labels kept or mapped in the report; (5) a run's time budget and cancellation; (6) a
validate-only call with a posted shapes graph (it has one: C1b). It runs as a server, so it
fits the bounded worker of Q-39. The differential test decides, as for rudof.

## As built (2026-10-21)

- **Default `pyshacl_oxigraph`**, chosen by the differential test: identical findings on
  every case, fastest and lowest in memory. rudof is kept behind the setting for later
  versions; its gain on DMW's shapes is nil today. pySHACL is pinned to 0.40 because the
  Oxigraph data graph is pySHACL's own adapter.
- **Differential test** (`tests/data/checks/test_shacl_engine_parity.py`, in `just check`): the
  process shapes on the process graphs of the processes, annual-reports and RG seeds and
  on a thinned RG graph; the AL shapes on the RG data model with the historians' taxonomy and a
  change context; the petitions and intangibles shapes on their ontologies and examples;
  RG core shapes from the history on the old RG core and its examples, with and without
  OWL 2 RL. Thinned copies drop every n-th triple so the shapes find something (7 to 115
  findings per case). It compares the `ShaclResult` rows (severity, focus node, path by
  structure, value, component and messages), then the findings with their involved triples. It found two
  differences, both fixed in the adapter, not excepted: `xsd:string` literal forms and
  prefix resolution (SE-1). No difference remains; no exception is needed. `python -m pytest -p tests.data.shacl_parity_plugin` does the same for every
  shapes check the whole suite runs.
- **Security fix on the way:** a SHACL-SPARQL query naming `SERVICE` used to run (rdflib
  follows it too); it is now `cannot_run` (`invalid_shapes`), as competency questions are.
- **Not built:** PERF-3's prepared-query cache. It speeds up only rdflib's evaluator, and
  `pyshacl_oxigraph` parses SPARQL natively.

**Measured** on PERF-3's reconstructed RG data model request (3,832 asserted, 5,710 inferred
triples; two shapes checks, six competency questions, consistency; real reference and
change-context graphs), each engine in its own process, three to five runs, Windows 11, Ryzen 7
7800X3D, other agents active. Peak working set includes Python and the libraries
(66 MiB before the run). The reports are identical apart from rudof's routing note.

| Engine | Wall s | CPU s | Peak working set MiB |
|---|---:|---:|---:|
| `pyshacl_rdflib` (before) | 29.1–30.5 | 28.2–29.5 | 136–138 |
| `pyshacl_oxigraph` (default) | 1.76–2.41 | 1.72–2.23 | 109 |
| `rudof` | 1.83–1.96 | 1.83–1.95 | 119–120 |

The data model run is 12 to 17 times faster and its peak 27 MiB lower. PERF-2's 43–45 s
API run spent 33.5–34.3 s in the data model engine and 9.2–10.3 s in the process engine, both
mostly SHACL-SPARQL; the end-to-end API figure after the change was not measured.

## As built (2026-11-04): no whole-store count per result

Merge gates failed three times on the DMW library's install (batches 74, 77b and 80: "not
installed in time" past its 600 s window under four workers). A profile of one cold install
put 232 of its 410 s in pySHACL's `datagraph or sg`, written three times per result in
`constraint_component.py`: Python answers that truth test with `len()`, which pySHACL's
Oxigraph data graph computes as `COUNT(DISTINCT TRIPLE(…))` over the whole store. The cost
grew with findings times graph size, so with every history layer. pySHACL fixed it
upstream (#335, released in 0.40.2 on 28 October): it checks for a missing data graph
instead. DMW now requires `pyshacl>=0.40.2`, with no override of its own: the same shapes on
the same graphs, every layer still validated. Accepted by DMW's orchestrator on 4 Nov (a
skipped per-layer validation, a result cache and an engine switch were rejected).
`tests/data/checks/test_oxigraph_data_graph.py` guards it: a check with 50 findings counts
the checked graph as often as one with a single finding (100 against 2 on 0.40.1).

**Measured** on one fleet host (Phuoc-Yu, 4 cores), serial, one pytest worker, in one job
(`dmw-library-measure-fae790cb-c59b33f4`): the shipped library's two starts with one test
took 352.4 s on 0.40.1 (`fae790cb2`) and 133.7 s on 0.40.2 (`c59b33f49`); both tests, 356.2 s
and 136.7 s. A profile of the same test on 0.40.1 put 250 of its 437 s in the count
(`dmw-library-profile-fae790cb-30d80ca4`).

0.40.2 differs from 0.40.1 in one other way that reaches validation results: when every
graph of the store is empty, a result's focus node is now taken from the data graph, not
the shapes graph. That changes pySHACL's text report, which DMW discards, and from which
graph a blank focus node's description is copied into the results graph, which DMW does not
read: a finding's focus (`n3()`), path, value, rule and messages stay the same. 0.40.2 also
reads every Oxigraph `xsd:string` literal back as a plain one, also a value the data holds
typed; `literal_forms.py` now turns such a value back into the form the data holds, so its
finding names that term and stays asserted where the graphs spell the string one way (Sol
round 1, S1; the cross-engine string test in `test_check_engine.py` runs on both forms).
Where they hold both spellings, a plain result stays plain and a typed triple's finding
reads as inferred, as before. Its lock on shared shapes graphs and its mixin fix leave
DMW's path as it was.
