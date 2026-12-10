# Statement audit: method note

What it shows: for an accepted statement produced by a Run through the DMW server, SPARQL
over the graphs the server serves recovers where the statement came from, what produced it
and under which reviewed versions, and the audit finds three kinds of fault.

It is a test: `server/tests/e2e/test_statement_audit.py`. It runs with the other end-to-end
tests (a MongoDB-backed server, `just gate --tests tests/e2e/test_statement_audit.py`). The
queries are in `queries/` and their expected answers in `expected/`. Fictional data only.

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
   `review_approvals_missing`, because the project's default rule for executable work is
   `only_when_alone`. Bo approves; the merge succeeds.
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
   At the evidence run (tip 9aad972b9, fleet job `dmw-gate-focused-9aad972b-5a07524d`)
   that is 26 graphs (2 results, 5 Runs, 8 merges, 10 process graphs, 1 dataset version)
   and 67,240 distinct quads.
8. **The queries** run in Oxigraph over all graphs (default graph as their union). Each
   answer must equal its expected answer as a set of rows, every column compared.

The expected answers name values through placeholders such as `{ortwin}` or
`{extract_definition}`. The test fills them from sources other than the graphs: the
repository's library files (what the unit Workflow and its steps pin), the API's descriptions
(result keys, item versions, change set views) and the accounts it signed in. Times are not
compared as values; the queries compare them and return `true` or `false`.

## The queries

| Query | Question | Expected answer at the evidence run |
|---|---|---|
| A1 `a1-passage` | Each accepted statement's triples and the passage that says it | 4 rows: 2 triples per vita, segment `head`, quotes "Ortwin Fabelmann" and "Balduin Nirgendmann" |
| A2 `a2-step-run` | The agent turn, step run, Run, Workflow step and Workflow version behind each result | 2 rows: the unit Runs' `extract` steps of Workflow version `{unit_workflow}` |
| A3 `a3-definition` | The step definition version run, and the one the Workflow step pins | 2 rows, both equal to the library file's pin |
| A4 `a4-pins` | What that definition pins, and what the step run recorded using | 2 rows: its prompt, pinned and recorded alike; it pins no skill and no item tool |
| A5 `a5-role-inputs` | Item versions read through the project's bindings | 4 rows: the corpus description (old version for Ortwin, new for Balduin) and the annotation guideline |
| A6 `a6-llm` | The route, the LLM asked for, the agent and LLM that ran | 2 rows: route `agent/fake/default`, no LLM asked for (the agent's default), `fake-model-a` ran |
| A7 `a7-reviews` | For the definition, its pins, the Workflow version and the role inputs: the merge in the item's own module that introduced the version, who merged, whether the merger curates the item, any approval of the merged head, and whether the merge ended before the Run started | 10 rows; all merged by Ada, who curates each item, before the Run; Bo's approval only on the new corpus description |
| A8 `a8-unreviewed` | Item versions the step run used that no merge introduced | 6 rows: per Run the document version, the corpus version and the project content version |
| A9 `a9-acceptance` | Who accepted each result, and whether after its Run started | 2 rows: Ada, `true` |
| (a) `fa-pin-mismatch` | Step runs whose recorded definition, prompt, skill or tool differs from the pin | Real Runs: no row. Two altered records (below): exactly the altered step run |
| (b) `fb-approvals` | Merges that recorded an approval of their head | 2 rows: the tool change and the prompt change, merged by Ada, approved by Bo before the merge |
| (c) `fc-superseded` | Accepted results made with a version the audited content version has replaced | 1 row: Ortwin's result used the old corpus description; the new one came with the reviewed prompt change |

`fc-superseded` takes one parameter, the content version audited against
(`<urn:dmw-audit:content-version>`, replaced before the query runs); the test passes the
project's latest.

## How the audit can fail

- **(a) A record that differs from the pin.** In the real Runs the query finds nothing. To
  show it can find something, the test takes Ortwin's unit Run's recorded facts from the
  server, changes one fact, and writes the Run's graph with DMW's own run writer
  (`run_provenance_quads`): once the `extract` step's definition version, once the version
  of the tool the eligible-examples step used. The query then returns exactly that step run:
  a definition mismatch (1 row), or a tool mismatch and the pinned tool not recorded
  (2 rows). This does not show that a server Run can record such a mismatch; it shows the
  query is not blind to one.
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
that introduced each version with their curator and approvals and times, the acceptance.

Not recorded, so the audit cannot answer it:

1. **Which items an approval covered.** A merge graph names each approval of the merged
   head but not the items it covered; A7 shows that the merging curator curates the item,
   not that an approval covered it, nor whether the project's rules required one.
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
   with `dmwp:contentDigest`, a version present only because something pins it is not. (c)
   relies on that convention.
6. **Times of agent turns and step runs** come from the connector's clock (the fake
   connector reports a fixed time); "before use" is therefore judged against the Run's
   start, which the server records.
7. **Acceptance** is in RDF only in a released dataset version's metadata graph.

So "reviewed before use" is answered for the step definition, its prompt, the Workflow
version and the role-filling prompts and files: each was introduced by a recorded merge in
its own module that ended before the Run started. It is not answered for the agent's
built-in tools, for corpus documents, or for which approval covered which item.

## Rerunning

From a package worktree: `just gate --tests tests/e2e/test_statement_audit.py --deadline 40`
(a fleet job with its own MongoDB). Inside a fleet job the test saves every graph it read,
the merge service's answers and every query's answer under `$FLEET_OUT/statement-audit/`.
