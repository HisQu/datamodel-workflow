# Reusing the DMW process ontology without DMW: a worked example

Harbour Lab is a fictional team. It runs its own LLM pipeline and has never used DMW. This
folder maps its plain records to the DMW process ontology's core terms and PROV-O. It then
validates them with the published process shapes and asks them audit questions. It uses
only rdflib and pySHACL (owlrl comes with pySHACL) and no DMW code.
`server/tests/seed/test_process_ontology_reuse_example.py` runs the same steps and states
every answer in full.

## Run it

You need Python 3.10 or later and a copy of this repository. Run each line from this
folder, `docs/evaluation/reuse-example`. The times were measured on one Windows PC on
10 Dec 2026, with Python 3.13, in a fresh virtual environment.

In bash or zsh:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install rdflib pyshacl
.venv/bin/python map_records.py records --output harbour.ttl
.venv/bin/python audit.py harbour.ttl --ontology ../../../server/src/dmw/content/process/graph/dmw-process.ttl --shapes ../../../server/seed/library/items/shapes/dmw-process-shapes.ttl ../../../server/seed/library/items/shapes/dmw-process-cardinalities.ttl --queries queries --questions ../../../server/seed/library/items/competency-questions
```

In Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install rdflib pyshacl
.venv\Scripts\python.exe map_records.py records --output harbour.ttl
.venv\Scripts\python.exe audit.py harbour.ttl --ontology ../../../server/src/dmw/content/process/graph/dmw-process.ttl --shapes ../../../server/seed/library/items/shapes/dmw-process-shapes.ttl ../../../server/seed/library/items/shapes/dmw-process-cardinalities.ttl --queries queries --questions ../../../server/seed/library/items/competency-questions
```

On this PC the PowerShell block ran as written from a clean copy of the repository:
creating the environment and installing took 6 s (11 to 12 s with an empty download
cache), the mapping under 1 s, and the audit 22 to 28 s. The bash block is the same
commands with POSIX paths; it was not run here. Of the audit, pySHACL's validation takes
most; the OWL 2 RL closure takes about 3 s. In all, a stranger needs about a minute after
cloning. `audit.py` prints the shape results, then each question's answer, and says for
each path form whether it gave the same answer.

Once the ontology is released, the release bundle holds the same inputs. Use its
`process.ttl`, `process-shapes.ttl` and `queries/` folder in place of the three repository
paths. Nothing is released yet, so the paths above are today's.

Two variants of the mapping:

- `map_records.py records --platform-defaults --output complete.ttl` adds the four
  platform-module values the shapes require (finding R1).
- `map_records.py records --broken --platform-defaults --output broken.ttl` writes the
  deliberately broken copy (see below).

## The team's records

`records/` holds three files, as such a team would keep them:

- `registry.json`: two versions of the prompt `extract-arrivals`, the tool
  `normalise_dates` 0.3.1, and pipeline versions 3 and 4 of `harbour-arrivals`. Each has
  two steps: `extract` sends a prompt to an LLM, and `normalise` runs the tool. Version 3
  uses prompt v1; version 4 uses v2.
- `runs.jsonl`: run-0007 of pipeline version 3 and run-0008 of version 4, both on the
  same scan. Each line has the prompt, tool and LLM each step used, and each step's input
  and output file.
- `decisions.json`: pull request 14, which brought prompt v2 and pipeline version 4, with
  Omar's approval and Lena's merge; and Omar's acceptance of run-0008's result.

## The mapping

`map_records.py` is the whole mapping, under 300 lines with its broken copy.

| Record | Becomes |
|---|---|
| the team, its maintainers | `dmwp:Project`; each maintainer a `prov:Person` and `dmwp:hasCurator` of every item |
| a prompt, tool or pipeline name | a `dmwp:Item` with `dmwp:inModule`, and `dmwp:lifecycle dmwp:Active` (stage "production") |
| a prompt version | `dmwp:Prompt` with `dmwp:versionOf`, `schema:name`, `schema:description`, `schema:version`, and `dmwp:contentDigest` (SHA-256 of its text) |
| a tool version | `dmwp:Tool` with `schema:runtimePlatform` (its language) |
| a pipeline version | `dmwp:Workflow`, which is a `p-plan:Plan` |
| a pipeline step | `dmwp:WorkflowStep` with `p-plan:isStepOfPlan`, `dmwp:key`, `p-plan:isPrecededBy` |
| a step's configuration | a step definition version (`dmwp:AgentStepDefinition` for an LLM step, `dmwp:ToolStepDefinition` for a tool), named by the digest of its configuration, so both pipeline versions share one `normalise` definition; `dmwp:usesDefinition` from the step; `dmwp:usesPrompt` or `dmwp:usesTool`; `dmwp:involvesLlm`; an LLM step `dmwp:proposes dmwp:ExtractionResult` |
| a run | `prov:Activity` with its times and input, associated with its operator under `prov:hadPlan` the pipeline version |
| a run's step | `p-plan:Activity`, `dcterms:isPartOf` the run, `p-plan:correspondsToStep`, `dmwp:ranDefinition` (the definition of the configuration the log records), `prov:used` the prompt or tool version and the input file, `prov:wasAssociatedWith` the LLM (a `prov:SoftwareAgent`) |
| a step's output file | `prov:Entity` with `prov:wasGeneratedBy` and `prov:wasDerivedFrom` its input; a run's last output is a `dmwp:ExtractionResult` |
| a pull request | `dmwp:ChangeSet`; its head and merge commits are `dmwp:ContentVersion`s; each version it changes is `dmwp:touchedIn` the head |
| an approval, a merge, an acceptance | `prov:Activity` with `dcterms:type` `dmwt:Approval`, `dmwt:Merge` or `dmwt:Acceptance`, associated with a person in `dmwt:CuratorRole` (finding R2) |

Core terms this team needed no record for: skills, label lists, curated files, project
bindings, roles and role bindings, declared inputs and outputs with their types, abstract
steps and definition bindings, outcome conditions, person steps, check reports, libraries
and `dmwp:dependsOn`, and every lifecycle state but active. The core has no term for the
LLM a step ran with, so the mapping states it with PROV-O alone.

When the ontology's rename sweep lands, `dmwp:ExtractionResult` becomes
`dmwp:ExtractedStatements`.

## The shapes

| Graph | Result |
|---|---|
| core terms only (`harbour.ttl`) | 11 violations, all for four platform properties: `dmwp:stepRole` and `dmwp:startMode` on each of the 4 workflow steps, `dmwp:sessionMode` on each of the 2 LLM step definitions, and `dmwp:hasModelUse` on the tool (R1); and PS-15's warning "no main step" on each pipeline version, which reads `dmwp:stepRole` too |
| with `--platform-defaults` | no violation |
| broken copy, with `--platform-defaults` | 1 violation: prompt version v3 has no `dmwp:versionOf` |

Every graph also gets 2 warnings, PS-5: DMW wants a pipeline's name in sentence case, and
the team writes `harbour-arrivals`.

The broken copy makes two changes:

1. run-0008's log says its `extract` step sent prompt v1, although pipeline version 4
   pins v2;
2. a prompt version v3 is stated without its item.

The shapes catch the second change. They do not catch the first, since no shape compares a
run with its plan (R3). The questions catch it.

## The questions

Each question is a SPARQL file in `queries/`. A `NAME.rq` file runs on the OWL 2 RL closure
of the data with the ontology. A `NAME.paths.rq` file beside it runs on the data as
written, with no reasoner and no ontology loaded. For Q1, Q2 and Q4 both give the same
answer on this example and its broken copy; the test checks this. Without a reasoner, a
query must spell out what the reasoner follows: every core sub-property of
`dmwp:usesDirectly`, `dmwp:pins` and `dmwp:hasPart`, and of `dmwp:isPartOf` read
backwards. The test fails if a later ontology release adds a core sub-property that a path
form does not name, and it checks a part stated from the part's side. The path forms hold
for data stated with the core's own properties. They do not follow a reuser's own
sub-properties, and they assume each pipeline version is typed `dmwp:Workflow` in the data
(directly or through an item class), not only inferred from a property's domain. Where
that does not hold, use the reasoned form. Q3 and Q5 need only PROV-O, so one form serves
both cases.

| Question | Answer on `harbour.ttl` |
|---|---|
| Q1. What does each pipeline version use directly? | Its two step definitions: version 3 the `extract` definition with prompt v1, version 4 the one with prompt v2, and both the same `normalise` definition (4 rows). |
| Q2. What does it rely on in the end? | Q1's answer, plus prompt v1 and the tool for version 3, and prompt v2 and the tool for version 4 (8 rows). |
| Q3. Which results came from which prompt version? | run-0007's result came from prompt v1; run-0008's came from v2. |
| Q4. Did each step run use what its plan pinned? | Yes: for all 4 step runs, the definition the plan pins is the one that ran, and the prompt or tool it pins is the one used (8 rows, each with two equal values). |
| Q5. Who accepted each result, and who approved what made it? | Omar accepted run-0008's result. Pipeline version 4 and prompt v2 were approved by Omar before the run. Tool 0.3.1 has no recorded approval. |

On the broken copy, Q4 shows two rows with differing values for run-0008's `extract`: the
definition (the one with prompt v2 pinned, the one with v1 ran) and the prompt (v2 pinned, v1 used). Q3 now
attributes run-0008's result to prompt v1. Q5 shows that no approval covers prompt v1.

The nine process questions the release publishes run unchanged on the closure. PCQ-1
answers that both pipeline versions rely on the tool `normalise_dates`. The other eight
find nothing to report, which is correct here: no curator is missing, no pin is
deprecated, and so on.

## What a reuser gets, and what only the platform gives

A reuser gets:

- a vocabulary that holds this pipeline with core terms and PROV-O alone;
- the shapes as a check of the graph's form (once R1 is fixed);
- answers to the five questions above in one SPARQL pattern each, with or without a
  reasoner;
- detection, after the fact, of a recorded run that strays from its plan, and of a result
  made with an unapproved version.

A reuser does not get, without the platform:

- **No enforcement of review.** An approval is only a record. Q5 reports a missing one;
  nothing stopped run-0008 from using an unapproved prompt.
- **No recording.** The graph knows only what the team's log says. A step the log leaves
  out, or a wrong prompt it names, goes into the graph as it is.
- **No check at write time.** The shapes check form, not runs against plans. Only a
  question finds a run that strays.
- **No platform guarantees.** Nothing makes a version immutable or content-addressed: the
  digests are the team's own. There is no merge admission, curator coverage rule or
  consistency check before a change is used.

## Findings for the ontology and its release

Each finding has the smallest input that shows it. The owners named are the packages that
hold the files.

- **R1. The published process shapes require four platform terms.** The shapes are
  `dmw-process-cardinalities.ttl` (`dmwp:stepRole`, `dmwp:startMode`, `dmwp:sessionMode`,
  `dmwp:hasModelUse`, the first, third and fourth with `sh:minCount 1`; `dmwp:startMode` by a SPARQL
  constraint for a step that places a step definition) and PS-15, which reads
  `dmwp:stepRole`. All four terms are in the platform module. So a graph in core terms alone can't conform.
  Smallest input: one `dmwp:WorkflowStep` with `p-plan:isStepOfPlan`, `dmwp:key` and
  `dmwp:usesDefinition` gets a `dmwp:stepRole` violation. One `dmwp:Tool` gets a
  `dmwp:hasModelUse` violation. Proposal: move these four constraints into a
  platform-shapes graph, or make them warnings for graphs not written by DMW.
- **R2. The core has no term for an approval, a merge, an acceptance or the curator
  role.** DMW's own provenance types these with `dmwt:` (the DMW terms vocabulary), and
  the audit queries match them there. The release bundle holds neither the terms file nor
  a pointer to it. The example uses the four `dmwt:` IRIs as plain IRIs. Proposal: name
  them in the bundle README, or add these activity types to the core.
- **R3. No shape checks a run against its plan.** Witness: the broken copy with
  `--platform-defaults`. Its run-0008 `extract` step has `dmwp:ranDefinition` the
  definition with prompt v1 and `prov:used` prompt v1, while its plan's step pins the
  definition with prompt v2. The shapes report one violation, and it is about prompt v3's
  missing item; nothing about the run. Only Q4 shows the deviation. This may be by design,
  since shapes check form; if so, the release should ship Q4.
- **R4. The bundle ships none of the questions a reuser most needs.** The bundle's
  `queries/` holds the nine library process questions. "Uses directly", "relies on", "what
  each step pins" and "step runs of a run" are the ontology project's design questions
  CQ-19, CQ-20, CQ-07 and CQ-11. They are not shipped; CQ-19, CQ-20 and CQ-07 also name
  the fictional Workflow "Tag place names" literally. Nothing asks which results came from a prompt version or
  whether a run used what its plan pinned. Proposal: publish Q1 to Q5 as process questions,
  with their path forms.
- **R5. The example cannot ship in the bundle without changing other packages' files.**
  The bundle's `examples/` folder takes the ontology project's few-shot examples. These
  are also the joined test data of its design questions. Adding this example's graph adds
  4 rows to CQ-11 and 5 rows to CQ-17, and breaks the test that counts 2 examples
  (`test_dmw_process_ontology_examples.py`). An example with expected violations is left
  out of the bundle. Proposal, for the owner of the release writer and the ontology
  project:
  - (a) add the example as a third few-shot example, kept equal to `map_records.py`'s
    output by a test, and update CQ-11, CQ-17 and the count; or
  - (b) let the release writer publish this folder beside the bundle.
- **R6. The statement audit's queries assume DMW's own IRIs and record shapes.** These
  are the queries in `docs/evaluation/statement-audit/queries/` on branch
  `wt/statement-audit`, checked at `ef618a89b`; that package is still changing them. On
  this example none of them answers correctly. A1 to A9 and FC return no rows: they need
  `dmwt:AgentTurn` inside a step run, `dmwt:Run`, and a named graph per content version or
  result. FB returns no rows: it needs `dmwt:coversVersion`, a further DMW terms property,
  on the merge or the approval. FA (pin mismatch) matches "the same item" by
  `STRBEFORE(STR(?x), "/versions/")`, which is empty for any IRI without `/versions/`. On
  the correct graph it reports 4 false deviations: each step run "used" its input file in
  place of its pinned prompt or tool. On the broken copy it finds the definition deviation
  but no prompt deviation. Smallest input:
  `<r> dmwp:ranDefinition <d1> ; prov:used <tool/1>, <input.txt> . <d1> dmwp:usesTool <tool/1> .`
  gives the row `(r, "tool", tool/1, input.txt)`. Q4 matches by `dmwp:versionOf` and does
  not depend on IRIs.
- **R7. Completeness is asked only of nodes with DMW's markers.** PS-1, PS-6, PS-12, PS-14
  and the completeness cardinalities target only nodes with `dmwp:contentDigest` or
  `dmwp:inModule`. The shapes file says so. A reuser who leaves those out gets no error
  from those checks, and also no completeness check; the class cardinalities, such as
  `dmwp:versionOf` on every `dmwp:ItemVersion`, still apply. The bundle README should say this.
