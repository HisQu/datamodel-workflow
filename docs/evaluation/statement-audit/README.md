# Statement audit: method note

What it shows: for an accepted statement produced by a Run through the DMW server, SPARQL
over the graphs the server serves recovers where the statement came from, what produced it
and under which reviewed versions, and the audit finds three kinds of fault.

It is a test: `server/tests/e2e/test_statement_audit.py`. It runs with the other end-to-end
tests (a MongoDB-backed server, `just gate --tests tests/e2e/test_statement_audit.py`). The
queries are in `queries/` and their expected answers in `expected/`; the portable queries'
answers on the reuse example are in `expected/reuse-example/`, checked without a server by
`server/tests/seed/test_statement_audit_portable.py`, and a cut-down human-reviewed fixture
is checked with and without OWL-RL entailment by
`server/tests/seed/test_statement_audit_human_reviewed.py`. Fictional data only.

## The audit on the Repertorium Germanicum: the kit

The same queries were run once on real extractions: three runs of the RG project's extraction
workflow on three vitae of the Repertorium Germanicum, with an LLM, on a disposable test
installation (10 Dec 2026, DMW revision `86607d9de`). Its records are in
[rg-audit-kit/dmw-audit-kit-2.0.0.zip](rg-audit-kit/dmw-audit-kit-2.0.0.zip) (12 MB; 229 MB
unpacked):

- the 303 graph files the installation served after the runs (967,650 quads; 156 accepted
  statements in three extraction results);
- the answers of the thirteen queries and the verdicts of the seven answer sets fixed in
  advance;
- the queries and expected answers of that revision, and the three vitae the runs read;
- `MANIFEST.md` with the size and SHA-256 of every file, and `README.md`, which says how to
  load the graphs into a SPARQL store and ask the queries again. That needs Python and
  `pyoxigraph`, and no DMW server.

[rg-audit-kit/README.md](rg-audit-kit/README.md) says how to read one trace in the archived
answers, and corrects two references in the kit's own README.

The regest texts in the kit are included with the permission of the German Historical
Institute in Rome, which publishes the Repertorium Germanicum. The licences of this
repository do not cover them. The accounts and addresses in the graphs belong to the test
installation and are fictional.

## What runs

1. **A Run through the server.** The end-to-end harness of the shipped library
   (`tests/e2e/conftest.py`, `extracted_world`) seeds the DMW library, binds a fictional
   project to it and runs the library Workflow *Extraction (new)* on Ortwin's invented vita.
   Its unit Run's `extract` step is an agent step. **No LLM takes part**: the fake connector
   answers each agent turn with scripted statements, as every end-to-end test does. The
   connector reports agent `fake-agent` 0.0.1 and LLM `fake-model-a`. Ada, the project's
   curator, accepts the vita in the Run's review step.
2. **A second curator joins.** Bo becomes a contributor who curates prompts and tools.
3. **Refusals by the merge service.** Before Bo joins, Ada proposes a change that adds a
   SHACL shape and an example that violates it; her merge is refused with
   `merge_blocked_by_shape_violations` (one introduced violation). After Bo joins, Ada
   proposes a new tool and merges it alone; the merge is refused with
   `review_approvals_missing`, because the project set its rule for executable work to
   `only_when_alone` before Bo joined (since 14 Dec the default is `allowed`: members merge
   their own tools alone; ADR-0028 amendment of 14 Dec). Bo approves; the merge succeeds.
4. **A reviewed prompt change.** Ada changes the project's corpus description, a prompt the
   `extract` step reads through the project's bindings. Bo approves; Ada merges.
5. **A second Run.** Balduin's invented vita is imported and extracted by the same Workflow,
   now reading the new corpus description, and Ada accepts it.
6. **A dataset version** of both accepted results is released, so the curators' acceptance
   decisions appear in RDF.
7. **The graphs.** The test reads, through the public API and the IRI resolver as a project
   reader would, every graph the server serves about the project: each extraction result
   (assertion and provenance graphs), each Run's provenance, each merged change set's
   provenance in the project and the library, the process graph of every content version a
   merge started from or made, and the dataset version's package. No quad is written by hand.
   At the evidence run (tip d26102fb7, fleet job `dmw-gate-focused-d26102fb-0b679079`)
   that is 26 graphs (2 results, 5 Runs, 8 merges, 10 process graphs, 1 dataset version)
   and 68,283 distinct quads, 199 of them `dmwt:coversVersion`.
8. **The queries** run in Oxigraph over all graphs (default graph as their union). Each
   answer must equal its expected answer as a set of rows, every column compared. Values are
   compared as RDF terms: an IRI as it is, a literal quoted with any datatype other than a
   plain string (`"merge"`, `"true"^^xsd:boolean`), so an IRI never equals a literal spelt alike.

The expected answers name values through placeholders such as `{ortwin}` or
`{extract_definition}`. The test fills them from sources other than the graphs: the
repository's library files (what the unit Workflow and its steps pin), the API's descriptions
(result keys, item versions, change set views) and the accounts it signed in. Times are not
compared as values; the queries compare them and return `true` or `false`.

## The queries

No query reads meaning out of an IRI string: an item is reached from its version through
`dmwp:versionOf`, an input value is an entity a step run used that is no item version itself,
and `server/tests/seed/test_statement_audit_portable.py` fails both if a query uses any
SPARQL string function and if `dmw-process.ttl` declares a step/definition sub-property of
`dmwp:pins` that A4, A7 or FA does not follow. Each query says what it needs:

- **Portable** queries need only the process ontology's core terms, PROV-O and P-Plan. A2 to
  A5 are about given results (the parameter `<urn:dmw-audit:result>`); they follow both
  `prov:wasDerivedFrom` and `prov:wasRevisionOf` explicitly so the answers stay identical with
  and without an RDFS/OWL-RL reasoner. They answer with the generating step runs (the entities
  that are not themselves revisions of an earlier one), directly or through an activity that is
  part of the step run.
- **DMW records** queries need DMW's own terms (`dmwt:`): the curator's acceptance, the human
  review step (A10), the Run, the agent turn and its LLM (A6, also following derivation and
  revision chains), the merges, their approvals and coverage, and DMW's content version graphs
  (matching both `dmwp:contentDigest`/`dmwp:inModule` for process items and
  `dmwp:fileDigest`/`dmwp:isPartOf` for ontology modules and other file-digest items).

| Query | Needs | Question | Expected answer at the evidence run |
|---|---|---|---|
| A1 `a1-passage` | DMW records | Each accepted statement's triples and the passage that says it | 4 rows: 2 triples per vita, segment `head`, quotes "Ortwin Fabelmann" and "Balduin Nirgendmann" |
| A2 `a2-step-run` | portable | The generating step runs behind each result, their Run, Workflow step and Workflow version | 2 rows: the unit Runs' `extract` steps of Workflow version `{unit_workflow}` |
| A3 `a3-definition` | portable | The generating step definition version run, and the one the Workflow step pins | 2 rows, both equal to the library file's pin |
| A4 `a4-pins` | portable | Every pin a Workflow step or its pinned definition declares (every step/definition sub-property of `dmwp:pins`, including prompt, agent instructions, skills, tools, talk, successor target, default value, bound versions and bound definitions, plus built-in tools) and the version of each such item the generating step run recorded using; plus any unpinned prompt, skill or tool version recorded | 2 rows on the fake-connector fixture (its prompt, pinned and recorded alike); 12 rows on the final RG run (prompt, agent instructions and 2 skills per regest) |
| A5 `a5-role-inputs` | portable | Item versions the generating step run read through an input value | 4 rows: the corpus description (old version for Ortwin, new for Balduin) and the annotation guideline |
| A6 `a6-llm` | DMW records | The route, the LLM asked for, the agent and LLM that ran the generating turn | 2 rows: route `agent/fake/default`, no LLM asked for (the agent's default), `fake-model-a` ran |
| A7 `a7-reviews` | DMW records | For the generating definition, every version it or its Workflow step pins (every step/definition sub-property of `dmwp:pins`, including `dmwp:usesAgentInstructions`), the Workflow version and the role/selector inputs (process items and ontology modules): the merge in the item's own module that introduced the version, who merged, and each recorded decision of that merge that covered exactly this version (a separate approval, or the merge itself), by whom, and whether before the Run started; "none recorded" where none did | 11 rows on the fake-connector fixture (every version covered by Ada's merge before the Run; the new corpus description also by Bo's separate approval); 24 rows on the final RG run (8 versions per regest) |
| A8 `a8-unreviewed` | DMW records | What the generating step run read that no merge introduced as an item version | 14 rows, 7 per Run: the document version, its segments `head` and `subentry.1`, the corpus version, the project content version, and the start values `earlier` and `intent`, which name no source |
| A9 `a9-acceptance` | DMW records | Who accepted each result, and whether after its Run started | 2 rows: Ada, `true` |
| A10 `a10-human-review` | DMW records | Each human review step (`dmwt:HumanReview`) that revised or confirmed an accepted result (or an ancestor): the reviewed result, review step run, Workflow step and version, definition ran and pinned, reviewer and whether after Run start | 0 rows on the fake-connector fixture (no human review step); 1 row on the real-LLM run |
| (a) `fa-pin-mismatch` | portable | Step runs whose recorded definition differs from their Workflow step's, that recorded another version of an item the step or definition pins (any step/definition sub-property of `dmwp:pins`), or that recorded no version of a required runtime pin (prompt, agent instructions, skill, tool) | Real Runs: no row. Altered records: one row each |
| (b) `fb-approvals` | DMW records | For merges that recorded a separate approval: each decision that covered a version they changed | 4 rows: the new tool and the new corpus description, each covered by Bo's approval and by Ada's merge, all before the merge |
| (c) `fc-superseded` | DMW records | Accepted results made or reviewed with a version the audited content version has replaced | 1 row: Ortwin's result used the old corpus description; the new one came with the reviewed prompt change |

`fc-superseded` takes the content version audited against (`<urn:dmw-audit:content-version>`,
replaced before the query runs); the test passes the project's latest.

## Portability: the same queries on a graph DMW never wrote

The reuse example (`docs/evaluation/reuse-example`, package reuse-example) maps a fictional
team's own pipeline records to the ontology's core terms and PROV-O, with no DMW code. The
portable queries run unchanged on its mapped graph, for its two results, and give their
complete expected answers (`expected/reuse-example/`): A2 the `extract` and `normalise` step
runs of runs 0007 and 0008 with their pipeline versions (4 rows), A3 each definition run equal
to the one pinned (4 rows), A4 prompt v1 or v2 and tool 0.3.1, pinned and recorded alike
(4 rows), A5 nothing (the team reads no item through an input value), and (a) nothing. On the
example's broken copy, where run 0008 recorded the definition and prompt of pipeline version
3, (a) returns exactly those 2 rows. These run without a server in
`test_statement_audit_portable.py`.

The DMW-records queries do not run there: the example has no assertion graphs, agent turns or
content version graphs, and DMW's acceptance, merge and approval are `dmwt:` terms outside the
ontology's core (the example's finding R2).

## How the audit can fail

- **(a) A record that differs from the pin.** In the real Runs the query finds nothing. To
  show it can find something, the test takes Ortwin's unit Run's recorded facts from the
  server, changes one fact, and writes the Run's graph with DMW's own run writer
  (`run_provenance_quads`): once the `extract` step's definition version, once the version
  of the tool the eligible-examples step used. The query then returns exactly that step run:
  a definition mismatch, or the pinned tool not recorded (1 row each). The altered tool
  version is not reported as another version of the same tool: no graph names the item of a
  version no content version holds, and the query does not read the item from the IRI. This
  does not show that a server Run can record such a mismatch; it shows the query is not
  blind to one. On the reuse example's broken copy, a record the team's own log made, the
  same query finds the mismatch (see Portability).
- **(b) Refusals by the real merge service.** The SHACL refusal and the missing-approval
  refusal are the merge route's answers (HTTP 409, with their codes and details); the test
  asserts both and keeps them in its evidence. A refused change set has no merge graph (the
  resolver answers 404), so **a refusal is not recorded in any graph**: the evidence is the
  service's answer, not a query.
- **(c) A replaced prompt.** After the reviewed change of the corpus description, the query
  names Ortwin's result, not Balduin's, and the change set that replaced the version.

## What is recorded, and what is not

Recorded and queried above: the passage, the step run, the definition run and pinned, the
prompt pinned and used, the role inputs, the route, the reported agent and LLM, the merges
that introduced each version with their curator, approvals and times, which decision covered
which version, and the acceptance.

Which decision covered which version is recorded since merge graphs `@3`
(`dmw-run-provenance@3`, 10 Dec 2026, originally as provisional `dmwt:coversVersion`, and
since `@6` as `dmwp:coversVersion` beside first-class `dmwp:Merge` and `dmwp:Approval`,
council C1): each approval and the merge itself state `dmwp:coversVersion` for the version
at the merged head of each changed item their review decision recorded covering. Merge graphs
`@2` named the approvals of the merged head but not what each covered, so an approval of the
same head covering another item looked like coverage; over the `@2` evidence of 9aad972b9,
A7 answers "none recorded" for every version.

Not recorded, so the audit cannot answer it:

1. **Under which rule a merge covered a version, and what counted.** Merging is the merging
   person's own approval of what they cover (R-2). The merge decision records what they
   covered, but not whether as the item's curator, as their own routine work where the
   project's rules allow it, or by the installation's standing for a system change; A7 then
   says "covered by the merge itself, without a separate approval", nothing more. It records
   coverage, not what counted: in (b), Ada's merge records covering the new tool, although
   the project's rule did not count an author's own coverage of executable work and Bo's
   approval was needed. A removed item has no version at the head, so a removal's coverage
   is not stated.
2. **The DMW tools an agent step may call** (`read_source_text`, `submit_instance_data`,
   …) are neither pins in the process graph nor named in the step run's record. A tool step
   that runs a built-in tool records no tool version either; built-in tools are versioned
   with the server, whose version a result's provenance states (`dmwt:serverVersion`).
3. **Refusals** leave no RDF record (see (b)).
4. **Corpus documents and the content version** a Run read have no recorded review (A8).
   Besides, the Run graph names the corpus version and the content version as
   `items/<collection>/versions/<commit>`, while merge and result graphs name the same
   versions `collections/<collection>/versions/<commit>`, so the two do not join.
5. **Which version a content version selects** is implicit: a held version is described
   with `dmwp:contentDigest` (process items) or `dmwp:fileDigest` (ontology modules and other
   file-digest items), while a version present only because something pins it has neither. A7
   and (c) rely on that convention.
6. **Times of agent turns and step runs** come from the connector's clock (the fake
   connector reports a fixed time); "before use" is therefore judged against the Run's
   start, which the server records.
7. **Acceptance** is in RDF only in a released dataset version's metadata graph.
8. **A result's upstream lineage.** A result is a plain `prov:Entity` (not typed with a core
   class such as `dmwp:ExtractedStatements`), derived from its passage and corpus version but
   from no earlier step's output. So a portable audit is given the results, and its step runs
   behind a result are the one that generated it (`extract`); the context and example steps
   whose outputs that step run used are reached only by also following `prov:used`, which
   the queries do not (it would give 4 step runs per result here).
9. **The item of a version a Run used.** Run graphs do not state `dmwp:versionOf`; a version
   is tied to its item only where a content version's graph describes it. A version no
   content version holds, like case (a)'s altered tool, cannot be matched to its item.
10. **What a read source is.** Documents, their segments, corpus and content versions, and
    start values carry no type that tells them apart, so A8 lists them together.

So "reviewed before use" is answered for the step definition, its prompt, the Workflow
version and the role-filling prompts and files: for each, A7 names the recorded decisions
that covered exactly that version and whether each ended before the Run started. Here every
one was covered by its curator's merge, and the changed corpus description also by a second
curator's separate approval. It is not answered for the agent's built-in tools or for corpus
documents, and it does not say under which project rule a merge's own coverage counted.

## A Run with a real LLM: ran on 6.1 Sol, passed live (Run 5)

Everything above was produced by a scripted agent: the fake connector played the PC and the
LLM, and Ada and Bo were scripted API callers. To test the same record with a real LLM, the walk
[`statement-audit-real-llm.json`](../../../scripts/sandbox_runner/walks/statement-audit-real-llm.json)
does the following in `acceptance_world`:
- Opens **Change** on the start form, picks `6.1 Sol` under **All**, and checks that the form
  reads `Codex · 6.1 Sol` before clicking **Start**.
- Codex (`gpt-6.1-sol`), on Ada's paired PC under the fleet account's own sign-in, headless,
  runs the `extract` step of "Extraction mode: extract knowledge" on the fictional entry
  V12/0002.
- Ada confirms and accepts the result in the browser until the Run shows "Outcome met".

Then its `after` module,
[`statement_audit_walk.py`](../../../server/tests/e2e/statement_audit_walk.py), reads every
graph and runs the audit queries. It checks as sets what is known before the Run: A2, A3, A4,
A7, A9, no pin mismatch (FA) and no superseded version (FC), against `expected/real-llm/` and
the `extract` step's own selectors. It reports, without judging, what the LLM stated (A1), which
LLM ran (A6) and the human review step (A10). The world's other Runs, the PC's tool turns and
the curator's clicks stay fixtures or scripted.

Five sandbox runs ran on 10 Dec on `khaleesi-wsl`:
- Run 1 (`dmw-sandbox-statement-audit-real-llm-588a38da-af63`) stopped at action 6: the
  Workflow page's button is now "Start a Run…", not "Run this Workflow…". Fixed in the walk.
- Run 2 (`dmw-sandbox-statement-audit-real-llm-22204a06-76f3`) stopped at action 10, before
  Start: the start form read "Runs with Codex · Default (6.2 Sol)", and the walk requires
  `6.1 Sol` (no run may start on `gpt-6.2-sol`). The walk was updated to pick `6.1 Sol` under
  Change and check `Codex · 6.1 Sol` before Start.
- Run 3 (`dmw-sandbox-statement-audit-real-llm-7323a800-7594`, commit `7323a800b`) picked
  `6.1 Sol`, extracted 27 statements (33 asserted triples) for V12/0002, confirmed and accepted
  them, and collected 16 graphs (6,447 distinct quads). Action 20 timed out waiting for
  "Process schema completed." (step 5 is optional/on-request, so the app shows "Outcome met"),
  and `statement_audit_walk.py` failed with `KeyError: 'request_entry'` before running the
  queries because the accepted extraction came from the `review_extraction` human review step
  (`reviewed_output` pointing to the agent's extraction). Both were fixed in `4051807b5`.
- Run 4 (`dmw-sandbox-statement-audit-real-llm-4051807b-8898`, commit `4051807b5`) completed
  all 20 walk actions in 226 s (324 s total), released a dataset version, and collected 16
  graphs (6,453 distinct quads). Live, its kept `checks.json` failed on four of the seven
  checked queries (A2, A3, A4, A7) before the query correction below; A9, FA and FC matched.
- Run 5 (`dmw-sandbox-statement-audit-real-llm-89b376bb-5e7a`, commit `89b376bb8`) ran with
  the corrected queries and unchanged expected sets on `6.1 Sol`, completed all 20 walk actions
  in 275 s (347 s total), collected 16 graphs (6,647 distinct quads), and **passed live** in
  its `after` step with all 7 fixed expected sets matching in `checks.json`.

### Run 4: live failure before the query fix and offline proof after it

What Run 4 revealed before the query fix: because "Extraction mode: extract knowledge" places a
`review_extraction` person step between `extract` and `accept`, Ada's confirmation creates a
revised extraction (`#21`, `dmwt:HumanReview`) linked to the agent's extraction (`#17`) by
`prov:wasRevisionOf`. In PROV-O, `prov:wasRevisionOf` is a sub-property of
`prov:wasDerivedFrom`, so the graph is valid as written; the earlier queries failed live without
a reasoner because they walked `prov:wasDerivedFrom*` only (stopping at `review_extraction` in
A2, A3, A4 and A7, and returning 0 rows in A5, A6 and A8). In addition, Run 4's Run graph
(`016.nq`, lines 72–73) recorded that `extract/runs/6` read the domain ontology module
*Fictional petitions core* (`01a153ae-35c1-736a-b530-cd9f52b4c984/versions/d2efa945…`) through
`inputs/terms` (an `ontology_terms` selector); A7 and FC previously matched only
`dmwp:contentDigest`/`dmwp:inModule` (missing ontology modules, which carry `dmwp:fileDigest`
and `dmwp:isPartOf`), and `statement_audit_walk.py` previously read only `item` selectors.

After updating the queries to traverse `(prov:wasDerivedFrom|prov:wasRevisionOf)*` explicitly,
adding A10 (`a10-human-review.rq`) for the human review step, matching `dmwp:fileDigest` and
`dmwp:isPartOf` in A7 and FC, and completing `statement_audit_walk.py` for `ontology_terms`
selectors, all 13 queries were first evaluated offline over Run 4's 16 kept graphs without
changing any graph or weakening any expected set — once with plain Oxigraph, once under RDFS
entailment (`owlrl`), and once under OWL-RL entailment (`reasonable` over PROV-O, P-Plan,
`dmw-process` and `dmw-terms`). On Run 4's kept graphs, every query returned the exact same set
of rows across all three regimes:
- **Run 4 offline, matched fixed expected sets (7 of 7):** A2 (1 row: `extract/runs/6`), A3
  (1 row: `extract` definition ran equal to pinned), A4 (1 row: `extract` prompt pinned and
  recorded alike), A7 (5 rows: `extract` definition, prompt, Workflow, annotation guideline and
  ontology module *Fictional petitions core*, all introduced by Ada's seed merge and covered by
  that merge before the Run started), A9 (1 row: Ada accepted after Run start,
  `"true"^^xsd:boolean`), FA (0 rows) and FC (0 rows).
- **Run 4 offline, reported answers (6 of 6):** A1 returned 36 rows (27 statements, 33 asserted
  triples across segments `head` and `petition.1`, quoting V12/0002 passages such as
  `"Gerlach Nirgendwer"`, `"presb."`, `"Sonst. dioc."`, `"1. prov."`, `"perp. vic."` and
  `"Reg. Pet. 14 102."`); A5 returned 2 rows (`inputs/guideline` and `inputs/terms` ->
  *Fictional petitions core*); A6 returned 1 row (route `agent/codex/gpt-6.1-sol`, requested
  `"gpt-6.1-sol"`, used `"gpt-6.1-sol"`, agent `@agentclientprotocol/codex-acp` `2.12.0`); A8
  returned 3 unreviewed sources (document V12/0002, corpus version and content version); A10
  returned 1 row (`review_extraction/runs/20`, revised `#17`, definition ran equal to pinned,
  reviewer Ada, `reviewedAfterRunStart` `"true"^^xsd:boolean`); FB returned 0 rows.

### Run 5: live pass with the corrected queries

Run 5 (`dmw-sandbox-statement-audit-real-llm-89b376bb-5e7a`, commit `89b376bb8`) executed the
full walk and `after` step live against the running app with the corrected 13 queries and
unchanged expected sets, collecting 16 graphs (6,647 distinct quads):
- **Run 5 live, matched fixed expected sets in `checks.json` (7 of 7):** A2 (1 row:
  `extract/runs/6`), A3 (1 row: `extract` definition ran equal to pinned), A4 (1 row: `extract`
  prompt pinned and recorded alike), A7 (5 rows: `extract` definition, prompt, Workflow,
  annotation guideline and ontology module *Fictional petitions core*, all introduced by Ada's
  seed merge and covered by that merge before the Run started), A9 (1 row: Ada accepted after
  Run start, `"true"^^xsd:boolean`), FA (0 rows: no pin mismatch) and FC (0 rows: no superseded
  version).
- **Run 5 live, reported answers (6 of 6):** A1 returned 36 rows (33 distinct statements /
  triples across segments `head` and `petition.1`, quoting V12/0002 passages such as
  `"Gerlach Nirgendwer"`, `"1. prov."`, `"12 m. arg."`, `"19 aug 1413"` and `"Irgendwo"`); A5
  returned 2 rows (`inputs/guideline` and `inputs/terms` -> *Fictional petitions core*); A6
  returned 1 row (route `agent/codex/gpt-6.1-sol`, requested `"gpt-6.1-sol"`, ran
  `"gpt-6.1-sol"`, agent `@agentclientprotocol/codex-acp` `2.12.0`); A8 returned 3 unreviewed
  sources (document V12/0002, corpus version and content version); A10 returned 1 row
  (`review_extraction/runs/18`, revised `#15`, definition ran equal to pinned, reviewer Ada,
  `reviewedAfterRunStart` `"true"^^xsd:boolean`); FB returned 0 rows (Ada merged alone, with no
  separate approval).
- **Run 5 offline entailment check:** re-running all 13 queries offline over Run 5's 16 kept
  graphs under plain Oxigraph, RDFS (`owlrl`) and OWL-RL (`reasonable`) returned row sets
  identical to Run 5's live `answers.json` on every query.

`logs/server.log` is not part of the published audit data: it is an operational server log rather than audit evidence, and uvicorn's `uvicorn.error` logger writes `/api/threads/live?dmw_session=…` WebSocket upgrade lines carrying the browser tab's session tag.

What is shown now: in Run 5, live against the running DMW server after a real LLM
(`gpt-6.1-sol` via `@agentclientprotocol/codex-acp` `2.12.0`) extracted V12/0002 through the
browser and scripted curator clicks confirmed and accepted the result, all 13 SPARQL queries
ran without a reasoner, matched all 7 fixed expected sets live in `checks.json`, and gave the
exact same row sets under RDFS and OWL-RL entailment — recovering the accepted triples and
source passages (A1), the generating `extract` step, its pinned definition, prompt, Workflow,
guideline and ontology module all covered before Run start (A2–A5, A7), the unreviewed inputs
(A8), the LLM that ran (A6), the human review step and reviewer (A10), and the curator's
acceptance (A9), with no pin mismatch or superseded version (FA, FC).

What the real-LLM run does **not** show: the curator's confirmation and acceptance clicks stay
scripted in the browser walk rather than performed by a human scholar; the audit does not judge
the scholarly accuracy of the LLM's extracted triples; the live run had a single curator and no
deliberate faults (FB, FA and FC were 0 rows, whereas separate approvals and fault detection are
tested in `test_statement_audit.py`); and review coverage is still not recorded for built-in
tools or corpus documents.

## Repertorium Germanicum (RG): real-LLM audit

To show the same audit on real scholarly source material and a real project's process content
instead of invented petitions, the walk
[`statement-audit-rg.json`](../../../scripts/sandbox_runner/walks/statement-audit-rg.json) runs
against the repository's RG seed (`seed-rg` + `seed-rg-demo`, sandbox recipe `rg-demo`) with RG's
own provenance mapping ([`provenance-mapping.toml`](../../../server/seed/rg/provenance-mapping.toml),
`dmw-provenance@3`: `fco:ExtractedContent`, `fco:hasSource`, `fco:Fragment`) bound on the server.
Provisional upgrades (`rg-stack-upgrade`, `rg-daniel-import`) are not layered because they await
acceptance. The walk runs RG's own Workflow *Extract a regest's instance data with the extraction
profile* (which pins RG's extraction step, RG's `rg-extraction-profile` and `rg-worked-vitae`
skills, RG's `Extract an RG entry in a checked draft` agent instructions, the DMW library's
`Extract instance data from an entry` prompt, and RG's `corpus_description` and
`ontology_conventions` role bindings) on `6.1 Sol` (`Codex · 6.1 Sol` checked before **Start**),
with scripted curator acceptance (`Accept the knowledge data`, fictional sandbox accounts Ada and
Konrad) and the thirteen audit queries unchanged.

**Regest selection rule (fixed before the run, commit `c378cbfd9`).** From the 404 real RG
regests in [`server/seed/rg/corpus/source.json`](../../../server/seed/rg/corpus/source.json)
(`HisQu/RG_data@7683ba6d`, RG volumes 1–10), exclude the four worked-example sources present in
the corpus (`10301482`, `10406680`, `10602029`, `10900109`), leaving 400 candidate regests.
Partition them into three distinct structural shapes by subentry count — single-subentry
(`subentries == 1`, 268 entries), two-subentry (`subentries == 2`, 52 entries), and multi-subentry
(`3 <= subentries <= 4`, 42 entries) — sort each bucket by `(plain_text_length, key)` where
`plain_text_length` is the character count of the header text plus all subentry texts, and take
the median (`bucket[len(bucket) // 2]`), advancing only if a volume repeats an earlier pick. That
rule selects three regests from three distinct volumes with no tie-break needed:

- **`10300575`** (RG 3, 1 subentry, 175 chars, median index 134/268): *Eberhardus de Lapide*
  (single-entry dispensation, 1410, Lateran Register).
- **`10701838`** (RG 7, 2 subentries, 408 chars, median index 26/52): *Johannes (de) Spey*
  (two-subentry *nova provisio*, 1456–1457, Supplication Registers).
- **`10403762`** (RG 4, 3 subentries, 631 chars, median index 21/42): *Godefridus Dicbier*
  (three-subentry sequence across four dioceses, 1419–1429, Supplication Registers).

Four sandbox jobs ran on 10 Dec on `khaleesi-wsl` (three real-LLM runs across the two passes):
- **RG job 1** (`dmw-sandbox-statement-audit-rg-bd5a1358-b5f8`, commit `bd5a13589`): built and
  cached the `rg-demo` seed with `provenance-mapping.toml` bound, then stopped at browser action 3
  before reaching `/workflows` (0 LLM calls) because RG is the only user project and was already
  active. Fixed in `7b6321b42`.
- **RG job 2 (real-LLM run 1)** (`dmw-sandbox-statement-audit-rg-7b6321b4-6931`, commit
  `7b6321b42`): restored `rg-demo` in 5 s, completed all 47 walk actions in 1,528 s (all three
  regests extracted on `gpt-6.1-sol` and accepted; 161 distinct statements / 1,336 A1 rows across
  303 graphs and 967,708 quads), and released the dataset with `dmw-provenance@3`. Its `after`
  step raised `StopIteration` before writing `checks.json` because `_introduced` matched
  `"merged"` instead of `ChangeSetEvent.MERGE` (`"merge"`). Fixed in `7c2846856`.
- **RG job 3 (real-LLM run 2, before the pin-query fix)**
  (`dmw-sandbox-statement-audit-rg-7c284685-ac78`, commit `7c2846856`): restored `rg-demo` in
  6 s, completed all 47 walk actions in 1,392 s, collected **303 graphs** (**967,503 distinct
  quads**: 1 dataset package, 3 extractions, 3 Runs, 147 merges across RG and the DMW library,
  149 process graphs), and ran all 13 queries live. Live, its kept `checks.json` (kept untouched)
  matched **6 of 7** expected sets and surfaced one genuine query gap: A4 flagged RG's pinned
  `agent_instructions` prompt (`dmwp:usesAgentInstructions`) as unpinned (`unexpected = 3`).
- **RG job 4 (real-LLM run 3, final live pass after the pin-query fix)**
  (`dmw-sandbox-statement-audit-rg-86607d9d-67e1`, commit `86607d9de`): restored `rg-demo` in
  5 s, completed all 47 walk actions in 1,703 s (1,799 s total), collected **303 graphs**
  (**967,650 distinct quads**: 1 dataset package, 3 extractions, 3 Runs, 147 merges across RG and
  the DMW library, 149 process graphs), and **passed live** in its `after` step with all **7 of
  7** fixed expected sets matching in `checks.json`.

### RG real-LLM run 2: live 6 of 7 before the query fix and offline entailment proof after it

In `dmw-sandbox-statement-audit-rg-7c284685-ac78`, every accepted statement graph carried
`fco:ExtractedContent`, `fco:hasSource` and `fco:Fragment` from RG's `provenance-mapping.toml`
(`dcterms:conformsTo <https://hisqu.de/fco/0.8.0>`, `dmwt:provenanceMapping "dmw-provenance@3"`),
and none of the 13 queries failed because of the mapping. Live, its kept `checks.json` (left
untouched) matched **6 of 7** fixed sets — A2 (3 rows), A3 (3), A7 (21: 7 per regest), A9 (3),
FA (0), FC (0) — and failed on **A4** (`missing = 0`, `unexpected = 3`): all 9 pre-fixed rows
matched (1 `prompt` + 2 `skills` per regest), while the 3 unexpected rows were RG's
`agent_instructions` prompt *Extract an RG entry in a checked draft*
(`01a2307b-f560-7721-93aa-d7595dba5cd8@4cf91587…`), reported as unpinned because `a4-pins.rq`
(and `a7-reviews.rq`, `fa-pin-mismatch.rq`) did not yet follow `dmwp:usesAgentInstructions` (and
`statement_audit_walk_rg.py` / `expected/real-llm-rg/a4-pins.json` had omitted `agent_instructions`
for the same reason). Reported live answers in run 2: A1 returned 1,245 rows across 159 distinct
statements (`10300575`: 20 / 165; `10701838`: 49 / 399; `10403762`: 90 / 681), A5 returned 6
rows, A6 returned 3 rows (`gpt-6.1-sol` via `@agentclientprotocol/codex-acp` `2.12.0`), A8
returned 18 rows, A10 and FB returned 0 rows.

After extending A4, A7 and FA to cover every step/definition sub-property of `dmwp:pins`
(including `dmwp:usesAgentInstructions`), adding the anti-drift test in
`test_statement_audit_portable.py`, and completing the expected-set builder for
`agent_instructions`, all 13 corrected queries were evaluated offline over run 2's 303 kept
graphs (116,131 unique triples) without altering any graph — once in plain Oxigraph, once under
RDFS entailment (+69,900 entailed triples), and once under OWL 2 RL entailment (`reasonable`,
+173,540 entailed triples). All **13 queries returned identical row sets across plain, RDFS and
OWL 2 RL**, and matched **7 of 7** completed fixed expected sets: A1 (1,245), A2 (3), A3 (3),
A4 (12: 4 per regest), A5 (6), A6 (3), A7 (24: 8 per regest), A8 (18), A9 (3), A10 (0), FA (0),
FB (0), FC (0).

### RG real-LLM run 3 (final live pass): `dmw-sandbox-statement-audit-rg-86607d9d-67e1`

With the corrected queries and completed `agent_instructions` expected set,
`dmw-sandbox-statement-audit-rg-86607d9d-67e1` (commit `86607d9de`) ran live against the running
sandbox app over the same three regests (`10300575`, `10701838`, `10403762`) with
`provenance-mapping.toml` bound (`dcterms:conformsTo <https://hisqu.de/fco/0.8.0>`,
`dmwt:provenanceMapping "dmw-provenance@3"`, 156 `fco:ExtractedContent`, 624 `fco:hasSource`,
165 `fco:Fragment` triples across the 3 extraction graphs):

- **Matched fixed pre-run expected sets live (7 of 7 in `checks.json`, `missing = 0`, `unexpected = 0`):**
  - **A2 `a2-step-run`** — **matched** (3 rows: `extract/runs/7` per regest, RG Workflow `@a8a67827`).
  - **A3 `a3-definition`** — **matched** (3 rows: `Extract instance data with the extraction profile` `@740e240e`, ran equal to pinned).
  - **A4 `a4-pins`** — **matched** (12 rows, 4 per regest: `prompt`, `agent instructions`, and both `skills`, every pinned version equal to recorded).
  - **A7 `a7-reviews`** — **matched** (24 rows, 8 per regest: Workflow, `extract` definition, `agent_instructions`, `rg-extraction-profile` and `rg-worked-vitae` from Ada's `seed-rg-demo` merge; `corpus-description.md` and `modelling-conventions.md` from Ada's `seed-rg` merge; DMW library prompt `Extract instance data from an entry` from the installation user's library merge; all `coverage = "merge"`, `coveredBeforeRun = "true"^^xsd:boolean`).
  - **A9 `a9-acceptance`** — **matched** (3 rows: Ada accepted all 3 after Run start, `"true"^^xsd:boolean`).
  - **FA `fa-pin-mismatch`** — **matched** (0 rows).
  - **FC `fc-superseded`** — **matched** (0 rows).
- **Reported live answers (6 of 6):**
  - **A1 `a1-passage`** — **1,305 rows** across **156 distinct statements** (`10300575`: 18 statements / 174 rows; `10701838`: 50 statements / 338 rows; `10403762`: 88 statements / 793 rows), asserting real FCO/FCX/RGO/OWL-Time triples with exact Latin quotes from RG 3, RG 7 and RG 4.
  - **A5 `a5-role-inputs`** — **6 rows** (2 per regest: `inputs/corpus` -> `corpus-description.md@c2f13b61`, `inputs/guideline` -> `modelling-conventions.md@a771e9aa`).
  - **A6 `a6-llm`** — **3 rows** (all 3 Runs: route `agent/codex/gpt-6.1-sol`, requested `"gpt-6.1-sol"`, ran `"gpt-6.1-sol"`, agent `@agentclientprotocol/codex-acp` `2.12.0`).
  - **A8 `a8-unreviewed`** — **18 rows** (6 per regest: empty start inputs `intent`, `examples`, `earlier`, plus the RG content version, RG corpus version and regest document version).
  - **A10 `a10-human-review`** — **0 rows** (RG's Workflow goes `extract` -> `check` -> `accept` without an intermediate human-review revision step).
  - **FB `fb-approvals`** — **0 rows** (seed and replayed history merges had no separate approvals).
- **Offline entailment check (`dmw-sandbox-statement-audit-rg-86607d9d-67e1`):** re-running all 13
  corrected queries offline over the final RG run's 303 kept graphs (116,278 unique triples) under
  plain Oxigraph, RDFS (+69,900 entailed triples) and OWL 2 RL (`reasonable`, +173,301 entailed
  triples) returned row sets identical to each other and to live `answers.json` on all 13 queries
  (`a1=1305`, `a2=3`, `a3=3`, `a4=12`, `a5=6`, `a6=3`, `a7=24`, `a8=18`, `a9=3`, `a10=0`, `fa=0`,
  `fb=0`, `fc=0`), matching 7 of 7 fixed expected sets under all three regimes.

**How the real RG project differs from the petitions run.** First, scale and review history: 303
graphs and 967,650 quads across 147 merges and 149 process graphs spanning both `RG` and the
pinned `DMW` library (vs 16 graphs / 6,647 quads in petitions). Second, RG's extraction step uses
skills (`rg-extraction-profile`, `rg-worked-vitae`), step-level `agent_instructions`, and role
bindings. That exposed `dmwp:usesAgentInstructions` in run 2 (now covered by A4, A7 and FA and
guarded against ontology drift by `test_statement_audit_portable.py`), and two limits of the
original audit. (i) `rg-extraction-profile`'s skill-bundled reference
(`extraction-profile.md`, a transitive `dmwp:bindsVersion` inside a skill rather than a step or
definition pin) is outside the paths followed by A4/A7. (ii) Each generating step run also
records direct `prov:used` links to eight ontology modules (`core@7aeaad70`, RGO 0.11.0).
A7 follows intermediate inputs and misses those direct links. The follow-up below checks them.
Third, RG binds `provenance-mapping.toml`
(`dmw-provenance@3`), which coexisted cleanly with all 13 queries. Fourth, the curator's clicks
stay scripted and the sandbox accounts (`Ada Curator`, `Konrad Quellenfeld`) stay fictional; what
is real is the RG source text and RG's own process content (ontology modules, shapes, conventions,
extraction profile, skills and worked vitae). Credential scan across kept results (excluding
`logs/server.log`): 0 hits in all RG real-LLM runs.

**Follow-up on recorded module use.** Run [module-use.rq](follow-up/module-use.rq) on one
project's accepted results with the union as the default graph. Retain the named snapshots,
including the base and result of each merge. Supply the run, module types, file digests and
decision records. An unbound change set means the query found no matching merge in those
records. The query accepts both coverage predicates (`dmwt:coversVersion` in the archived
export at `86607d9de`, `dmwp:coversVersion` in the release).

On the three archived RG results the follow-up recovered the eight versions for each result.
Five distinct change sets account for their merges, all before the runs. Adding the direct
path to the original A7 retained its 24 result/version pairs and added these 24. This check
came after the experiment. Keep it separate from the seven expected answer sets. A recorded
read alone cannot establish which axioms influenced an assertion.

**Abstract sentences (final RG run):**
- *Supported (44 words):* In a live sandbox audit of three Repertorium Germanicum entries extracted
  by a real LLM under the project's own ontology, instructions and conventions with scripted
  curator acceptance, thirteen SPARQL queries without a reasoner recovered 156 accepted statements
  and matched all seven fixed provenance checks.
- *Not shown:* The run does not involve a human scholar performing acceptance or adjudication,
  does not measure the scholarly accuracy of the extracted triples against a gold standard, does
  not trigger multi-curator approvals or deliberate faults (FB, FA and FC were 0 rows), and leaves
  built-in tools, upstream `context`-step ontology modules, skill-bundled references and corpus
  documents outside A7's recorded review coverage.

## Rerunning

From a package worktree: `just gate --tests tests/e2e/test_statement_audit.py --deadline 40`
(a fleet job with its own MongoDB). The portable run on the reuse example needs no server:
`uv run pytest tests/seed/test_statement_audit_portable.py` from `server/`, under a second. Inside a fleet job the test saves every graph it read,
the merge service's answers and every query's answer under `$FLEET_OUT/statement-audit/`.
