# Reusing the DMW process ontology without DMW: two worked examples

This folder tests reusing the DMW process ontology's core terms, its companion terms
vocabulary (`dmwt:`) and PROV-O without any DMW server or DMW code, using only `rdflib` and
`pySHACL` (`owlrl` comes with `pySHACL`):

1. **Harbour Lab** (fictional): a synthetic LLM pipeline we wrote to exercise every audit
   question and shape (`records/`, `map_records.py`).
2. **DeepHealth digital pathology pipeline** (real, third-party): a published Workflow Run
   RO-Crate (Provenance Run Crate) from CRS4 and the Workflow Run RO-Crate community, mapped
   unchanged in meaning (`deephealth/`, `map_rocrate.py`). This is our own mapping of
   someone else's published records; it is not adoption by a third party.

Both examples feed the same `audit.py` script and the same portable SPARQL queries in
`queries/`. `server/tests/seed/test_process_ontology_reuse_example.py` runs both and states
every expected shape result and query answer in full.

## Example 1: Harbour Lab (fictional LLM pipeline)

Harbour Lab is a fictional team. It runs its own LLM pipeline and has never used DMW.
`map_records.py` maps its plain records to the DMW process ontology's core terms and PROV-O.

### Run it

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

### The team's records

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

### The mapping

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

### The shapes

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

### The questions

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

### What a reuser gets, and what only the platform gives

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

## Example 2: DeepHealth digital pathology pipeline (published Provenance Run Crate)

To test the ontology on records we did not invent, we evaluated published third-party
provenance records and mapped the strongest match with the same `audit.py` script and
`queries/` folder. This is our own mapping of published third-party records; it is not
third-party adoption.

### Candidates evaluated

| Candidate | Location | Licence | What it records | Size | Personal data |
|---|---|---|---|---|---|
| **DeepHealth Provenance Run Crate** (`ml-predict-pipeline-streamflow`, Leo et al. 2024, CRS4 / StreamFlow) | `ResearchObject/workflow-run-crate` at commit `03a167d11a0f6fd4fd30387ea7f79ebe0bf1e32a` (`docs/examples/draft/ml-predict-pipeline-streamflow/ro-crate-metadata.json`) | MIT License (`https://spdx.org/licenses/MIT`, in crate root; hosting repo Apache-2.0, `https://www.apache.org/licenses/LICENSE-2.0`) | Prospective CWL `ComputationalWorkflow` (`predictions.cwl`, SHA-1), 3 `HowToStep` placements reusing 2 SHA-1-hashed CWL tools (`extract_tissue.cwl` placed twice, `classify_tumor.cwl` once), 36 `FormalParameter`s, 24 `ParameterConnection`s; retrospective workflow `CreateAction`, 3 step `CreateAction`s, 3 `ControlAction`s linking placements to step runs, `OrganizeAction` (`StreamFlow 0.2.0.dev5`), timestamps, SHA-1 files and `PropertyValue`s. No prompts/LLMs, no people, no approvals or acceptances. | 60,028 B (`ro-crate-metadata.json`, 124 entities; full crate with slide/mask binaries ~5.7 MB) | None (0 `Person` nodes) |
| **F(AI)²R provenance graph** (`noheton/f-ai-r`, Krebs 2026, arXiv:2607.25637; ancestor of `noheton/aiprov`, Zenodo `10.5281/zenodo.23651333`) | `https://github.com/noheton/f-ai-r/blob/main/doc/provenance.ttl` (and sibling `noheton/aiprov/blob/main/provenance.ttl`) | MIT License (`https://github.com/noheton/f-ai-r/blob/main/LICENSE`, SPDX `MIT`; `paper/` is CC-BY-4.0) | Real LLM-assisted writing provenance: 14 `AIAgent`s, 11 `Prompt` entities, 76 activities (7 with `prov:hadPlan` pointing straight to a single prompt), 51 `prov:wasDerivedFrom` links, 73 `HumanContribution`s, and flat `verificationState` flags (25 `human-confirmed`, 2 `human-read`). No workflow/pipeline plan, no steps or step definitions, unversioned mutable prompt IRIs (`prompt prov:wasRevisionOf prompt`, no hashes), no approval/acceptance activities or timestamps, no change sets. (`aiprov/provenance.ttl` has 0 `Prompt` instances, 0 `hadPlan`, 0 `wasDerivedFrom` and 0 `human-confirmed` claims.) | 260,483 B (2,673 triples; `aiprov` 103,758 B, 1,385 triples) | Author credit (`Florian Krebs`, institutional email in raw file) and cited paper authors |
| **CWLProv sequence-alignment RO** (`RunTimeResearchObject.zip`, Khan et al. 2018/2019) | Zenodo `https://doi.org/10.5281/zenodo.1208478` | CC BY 4.0 (`https://creativecommons.org/licenses/by/4.0/`) | CWL workflow + scattered subworkflow (`workflow_simple.cwl` -> `per_cluster_workflow.cwl` -> `clustalo.cwl`, `pal2nal.cwl`) as raw CWL snapshots; PROV-JSON (`ProvenanceProfile.json`) with 13 `wfprov:WorkflowRun`/`ProcessRun` activities, 20 SHA-1 entities, `cwltool 1.0.20180321015651`. Plan lives only in CWL YAML outside PROV; no prompts/LLMs, no people, no tool hashes in PROV, no approvals or acceptances. | 556,527 B zip (`ProvenanceProfile.json` 19,515 B) | None |

We also checked PROV-AGENT (`ORNL/flowcept`, MIT: publishes the ontology and mock/test scripts
rather than a standalone published real agent workflow trace) and AgentO
(`agentic-patterns/agentic-ai-onto`, no repository licence; `Tao-AI-group/agent-o-health`,
MIT/CC-BY-4.0, synthetic demo graphs rather than real run records).

**Choice (DeepHealth Provenance Run Crate):**
It is the only candidate whose provenance graph itself captures both a multi-step prospective
plan (a workflow, three step placements reusing two SHA-1-hashed tools, parameters and dataflow
connections) and a retrospective step-by-step run linked to that plan, answering Q1, Q2, Q4 and
PCQ-1/PCQ-3 with zero invented facts. Unlike F(AI)²R/`aiprov` (ad-hoc LLM logs with no workflow
plan, unversioned prompts and flat verification states, leaving Q1, Q2 and Q4 unanswerable) and
CWLProv (where the plan sits outside PROV in CWL YAML), it exercises DMW's full
plan-placement-definition-run split, including one tool placed twice. Its MIT licence allows
redistributing a compact excerpt and derived mapping, it carries no personal data, and its
omissions cleanly show what Provenance Run Crate does not record.

### Source, licence, excerpt and fetch instructions

- **Upstream records:** `ml-predict-pipeline-streamflow` from
  `ResearchObject/workflow-run-crate` at commit `03a167d11a0f6fd4fd30387ea7f79ebe0bf1e32a`
  (workflow from `crs4/deephealth-pipelines`, executed with StreamFlow 0.2.0.dev5; published
  with Leo et al., 2024, *Recording provenance of workflow runs with RO-Crate*, PLOS ONE
  19(9): e0309210, `https://doi.org/10.1371/journal.pone.0309210`).
- **Licence and attribution:** MIT License (`https://spdx.org/licenses/MIT`, Copyright (c)
  2021-2024 CRS4; hosting repository Apache License 2.0,
  `https://www.apache.org/licenses/LICENSE-2.0`). The full MIT notice is in
  `deephealth/LICENSE-MIT.txt`.
- **Committed excerpt:** `deephealth/ro-crate-metadata.json` (31,965 B, 98 JSON-LD entities)
  omits only the 26 individual MIRAX slide tile entries under
  `c7398fbf741b851e80ae731d60cbee9258ff81f3/` (and none of the 5.7 MB binary slide/mask files
  are stored here) and reformats whitespace into this repository's readable JSON layout. It
  maps to the exact same 318 core triples (326 with `--platform-defaults`) as the unmodified
  60,028-byte upstream `ro-crate-metadata.json`.

Run on the committed excerpt from `docs/evaluation/reuse-example` (reusing the `.venv` from
Example 1; PowerShell measured 0.2 s for mapping and 22.1 s for the audit on 10 Dec 2026):

In bash or zsh:

```sh
.venv/bin/python map_rocrate.py deephealth/ro-crate-metadata.json --output deephealth.ttl
.venv/bin/python audit.py deephealth.ttl --ontology ../../../server/src/dmw/content/process/graph/dmw-process.ttl --shapes ../../../server/seed/library/items/shapes/dmw-process-shapes.ttl ../../../server/seed/library/items/shapes/dmw-process-cardinalities.ttl --queries queries --questions ../../../server/seed/library/items/competency-questions
```

In Windows PowerShell:

```powershell
.venv\Scripts\python.exe map_rocrate.py deephealth\ro-crate-metadata.json --output deephealth.ttl
.venv\Scripts\python.exe audit.py deephealth.ttl --ontology ../../../server/src/dmw/content/process/graph/dmw-process.ttl --shapes ../../../server/seed/library/items/shapes/dmw-process-shapes.ttl ../../../server/seed/library/items/shapes/dmw-process-cardinalities.ttl --queries queries --questions ../../../server/seed/library/items/competency-questions
```

To fetch the unmodified 60,028-byte `ro-crate-metadata.json` instead (expected SHA-256
`ebaa60c621228edc416e8df450fd25cd34dbe7353d934f849df117992e192da4`) and run the same mapper
and audit on it:

```sh
curl -fsSL https://raw.githubusercontent.com/ResearchObject/workflow-run-crate/03a167d11a0f6fd4fd30387ea7f79ebe0bf1e32a/docs/examples/draft/ml-predict-pipeline-streamflow/ro-crate-metadata.json -o /tmp/deephealth-ro-crate-metadata.json
sha256sum /tmp/deephealth-ro-crate-metadata.json
.venv/bin/python map_rocrate.py /tmp/deephealth-ro-crate-metadata.json --output /tmp/deephealth.ttl
```

In Windows PowerShell:

```powershell
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/ResearchObject/workflow-run-crate/03a167d11a0f6fd4fd30387ea7f79ebe0bf1e32a/docs/examples/draft/ml-predict-pipeline-streamflow/ro-crate-metadata.json" -OutFile "$env:TEMP\deephealth-ro-crate-metadata.json"
(Get-FileHash "$env:TEMP\deephealth-ro-crate-metadata.json" -Algorithm SHA256).Hash.ToLower()
.venv\Scripts\python.exe map_rocrate.py "$env:TEMP\deephealth-ro-crate-metadata.json" --output "$env:TEMP\deephealth.ttl"
```

### What was mapped to what

`map_rocrate.py` is 400 lines of standalone Python (standard library and `rdflib` only) and
reuses `audit.py` (122 lines) and all 8 query files in `queries/` unchanged.

| Provenance Run Crate construct | Mapped DMW / PROV-O construct |
|---|---|
| Root `Dataset` (`./`: `name`, `description`, `license`) | `dmwp:Project` with `schema:name`, `schema:description`, `dcterms:license` |
| `ComputationalWorkflow` (`predictions.cwl`, `sha1`) | `dmwp:Item` (`dmwp:inModule`) + `dmwp:Workflow` (`dmwp:versionOf`, `schema:name`, `dmwp:contentDigest` carrying `sha1:…`); no lifecycle or curator invented |
| Workflow `input` / `output` `FormalParameter`s | `wfdesc:hasInput` (16 inputs, `schema:valueRequired` where stated) and `dmwp:exports` (2 outputs: `tissue`, `tumor`), each a `dmwp:Parameter` with `dmwp:key` and `schema:name` |
| Placed `SoftwareApplication` tools (`extract_tissue.cwl`, `classify_tumor.cwl`, `sha1`) | One `dmwp:Item` + `dmwp:Tool` (`dmwp:contentDigest` `sha1:…`, `wfdesc:hasInput`, `wfdesc:hasOutput`; no `schema:runtimePlatform` invented), plus one reusable `dmwp:ToolStepDefinition` (`dmwp:usesTool`, `dmwp:involvesLlm false`, SHA-256 config digest) because `dmwp:Tool` and `dmwp:StepDefinition` are disjoint |
| `HowToStep` (`extract-tissue-low`, `extract-tissue-high`, `classify-tumor`) | `dmwp:WorkflowStep` with `p-plan:isStepOfPlan`, `dmwp:key`, `dmwp:usesDefinition` (`extract-tissue-low` and `extract-tissue-high` both place the one `extract_tissue.cwl` step definition) |
| Unambiguous workflow-output `ParameterConnection` (`classify_tumor.cwl#tumor` -> `predictions.cwl#tumor`) | `dmwp:Parameter` (`p-plan:isOutputVarOf` on `classify-tumor`) linked by `wfdesc:DataLink` to the workflow export; `extract_tissue.cwl#tissue` connections are left unwired because `extract_tissue.cwl` is placed twice and WRROC 0.1 attaches parameters to tools rather than steps |
| Workflow `CreateAction` + `OrganizeAction` (`StreamFlow 0.2.0.dev5`) | `prov:Activity` (`dcterms:type dmwt:Run`, `prov:startedAtTime`, `prov:endedAtTime`, `prov:used` inputs) associated with the engine (`prov:SoftwareAgent`, `schema:softwareVersion`) under `prov:hadPlan` the workflow version |
| `ControlAction` + step `CreateAction` | `p-plan:Activity` (`dcterms:type dmwt:StepRun`, `dcterms:isPartOf` the run, `p-plan:correspondsToStep` the `HowToStep` placement, `dmwp:ranDefinition` and `prov:used` from the step `CreateAction`'s own `instrument`, `prov:startedAtTime`/`prov:endedAtTime`) |
| Input, intermediate and output `File`, `Collection`, `PropertyValue` entities | `prov:Entity` (`schema:name`, `dcterms:identifier` `sha1:…`, `schema:value` for `PropertyValue`); step outputs carry `prov:wasGeneratedBy` the step run and `prov:wasDerivedFrom` its data inputs (`File`/`Collection`/`Dataset`) |

### Shape results

| Graph | Violations | Warnings | What they show |
|---|---|---|---|
| Core terms only (`deephealth.ttl`) | 20 | 14 | **Platform-module requirements (R1):** 8 violations (`dmwp:stepRole` on all 3 steps, `dmwp:startMode` on all 3 steps, `dmwp:hasModelUse` on both tools) and 1 warning (`PS-15` "no main step", reading `dmwp:stepRole`). **Genuine source-format gaps:** 5 `DescribedItemCardinality` violations (no `dmwp:lifecycle`), 5 `PS-1` violations (no `schema:description` on workflow or tool entities), 2 `ToolCardinality` violations (no `schema:runtimePlatform` on tools), 5 `PS-12` warnings (no curators), 4 `PS-6` orphan warnings (cascading from the missing `dmwp:lifecycle`, because `PS-6` counts reachability only from `Active`/`Draft` workflows), 3 `PS-5` warnings (lower-case filenames `predictions.cwl`, `extract_tissue.cwl`, `classify_tumor.cwl`), and 1 `PS-2` unused-output warning for `tissue` (WRROC 0.1's tool-level `ParameterConnection` cannot disambiguate which of the two `extract_tissue.cwl` placements produces the exported `tissue`). |
| With `--platform-defaults` | 12 | 13 | Adding only R1's three platform values (`dmwp:stepRole dmwp:MainStep`, `dmwp:startMode dmwp:AutomaticStart`, `dmwp:hasModelUse dmwp:NoneModelUse`) clears the 8 R1 violations and `PS-15`, leaving exactly the 12 violations and 13 warnings from the source crate's own omissions. Note that `dmwp:NoneModelUse` is a placeholder forced by `ToolCardinality`'s closed list `(dmwp:NoneModelUse dmwp:EmbeddingModelUse)`: the two CWL tools actually run CNN vision classifiers (visible only inside the `.cwl` files' Docker image tags, not in `ro-crate-metadata.json`), for which DMW's `dmwp:ModelUse` list has no value. |

### Audit question results

Every reasoned query on the OWL 2 RL closure (7,890 triples, 2.6 s) gave the exact same answer
as its reasoner-free `.paths.rq` form on `deephealth.ttl` alone.

| Question | Status | Result and why |
|---|---|---|
| Q1. What does each pipeline version use directly? | **Answered** | 2 rows (`predictions.cwl` -> the `extract_tissue.cwl` and `classify_tumor.cwl` step definitions; reasoned == `.paths`). Although the workflow has 3 steps, `extract-tissue-low` and `extract-tissue-high` share one step definition. |
| Q2. What does it rely on in the end? | **Answered** | 4 rows: Q1's 2 step definitions plus both tools `extract_tissue.cwl` and `classify_tumor.cwl` (reasoned == `.paths`). |
| Q3. Which results came from which prompt version? | **Not answerable** | 0 rows. This is a CWL image-classification workflow with no LLMs, no prompts and no `dmwp:ExtractionResult` outputs. |
| Q4. Did each step run use what its plan pinned? | **Answered** (with caveat) | 6 rows: for all 3 step runs (`extract-tissue-low`, `extract-tissue-high`, `classify-tumor`), both the step definition and the tool match what the plan pinned (reasoned == `.paths`). Caveat: WRROC 0.1 reuses one crate-internal `@id` and one `sha1` per tool file for both plan and run rather than recording independent run-time vs plan-time digests, so Q4 verifies consistency between `ControlAction`'s `HowToStep.workExample` and the step `CreateAction`'s `instrument`. |
| Q5. Who accepted each result, and who approved what made it? | **Not answerable** | 0 rows. The crate records no people, no curators, no change sets, no approvals and no acceptance of results. |
| PCQ-1. Workflows affected by a tool | **Answered** | 2 rows: `predictions.cwl` relies on `tools/extract_tissue.cwl` and `tools/classify_tumor.cwl`. |
| PCQ-3. Process items without a curator | **Answered** | 5 rows: flags all 5 items (workflow, 2 tools, 2 step definitions), surfacing the crate's lack of curators. |
| PCQ-2, PCQ-5, PCQ-10 (ontology edits, unbound roles, item kinds) | **Answered (empty)** | 0 rows each: no ontology-editing steps, no abstract project roles and no item specialization hierarchy exist in this workflow. |
| PCQ-4, PCQ-9 (deprecated pins, withdrawn-item results) | **Not answerable** | 0 rows each: Provenance Run Crate records no lifecycle state, deprecation or withdrawal. |
| PCQ-6 (workflows reading a curated artifact) | **Not answerable** | 0 rows: the crate records runtime input files (`Mirax2-Fluorescence-2`), not versioned curated `dmwp:Artifact` items bound to the workflow. |
| PCQ-7 (tools that call an AI model) | **Not answerable** | 0 rows: even though both CWL tools run CNN vision classifiers inside Docker containers, `ro-crate-metadata.json` records no `dmwp:hasModelUse` (and DMW's `dmwp:ModelUse` only lists `NoneModelUse` and `EmbeddingModelUse`). |

### Expressiveness: DMW process ontology vs Provenance Run Crate 0.1

- **What DMW's vocabulary expresses that Provenance Run Crate 0.1 did not record here:**
  - Separation of an item's identity across versions (`dmwp:Item`) from each immutable version
    (`dmwp:ItemVersion`, `dmwp:versionOf`), lifecycle governance (`Draft`/`Active`/`Deprecated`/
    `Retired`/`Withdrawn`), curatorship (`dmwp:hasCurator`), change sets (`dmwp:ChangeSet`,
    `dmwp:touchedIn`), and human review decisions (`dmwt:Approval`, `dmwt:Merge`,
    `dmwt:Acceptance`).
  - Placement-scoped input and output variables (`p-plan:isOutputVarOf` on `dmwp:WorkflowStep`):
    when `extract_tissue.cwl` is placed twice (`extract-tissue-low` and `extract-tissue-high`),
    DMW distinguishes each placement's `tissue` output, whereas WRROC 0.1's `ParameterConnection`
    attaches `FormalParameter`s to the tool (`extract_tissue.cwl#tissue`) and leaves the
    prospective source step ambiguous.
  - Reusable step definitions (`dmwp:StepDefinition`) separate from both tool scripts and step
    placements, LLM/prompt pinning (`dmwp:Prompt`, `dmwp:AgentStepDefinition`,
    `dmwp:involvesLlm`), and machine-checkable SHACL governance shapes.
- **What Provenance Run Crate 0.1 expresses that DMW's core does not:**
  - Workflow engine execution metadata (`OrganizeAction`, `SoftwareApplication` engine
    `StreamFlow 0.2.0.dev5` with `softwareVersion`, and engine config file `streamflow.yml`),
    plus explicit `ControlAction` orchestration nodes separating orchestration from tool
    execution.
  - Concrete runtime parameter bindings (`PropertyValue` with `exampleOfWork` pointing back to
    the prospective `FormalParameter`, e.g. `level=9`, `filter="tissue_low>0.99"`).
  - Multi-file `Dataset`/`Collection` input bundles (the MIRAX slide directory with per-file
    `sha1` digests and `alternateName`), file-level `sha1` digests (DMW's `dmwp:contentDigest`
    is defined for canonical SHA-256), and `ComputerLanguage` version URIs
    (`https://w3id.org/cwl/v1.1/`).
  - Non-embedding ML classifiers: DMW's platform `dmwp:ModelUse` closed list covers only
    `NoneModelUse` and `EmbeddingModelUse`, with no value for a CNN vision classifier.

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
- **R8. Formats without lifecycle states trigger cascading `PS-6` orphan warnings, and
  `dmwp:ModelUse` omits non-embedding AI classifiers.** Witness: `deephealth.ttl`. Because
  Provenance Run Crate has no lifecycle state, `predictions.cwl` has no `dmwp:Active` or
  `dmwp:Draft` state; besides the expected `DescribedItemCardinality` violation on each item,
  `PS-6` also flags all four dependencies of `predictions.cwl` as unreachable orphans.
  Separately, `ToolCardinality` closes `dmwp:hasModelUse` to `(dmwp:NoneModelUse
  dmwp:EmbeddingModelUse)`, which cannot classify tools that invoke CNN vision classifiers
  (such as DeepHealth's `extract_tissue.cwl` and `classify_tumor.cwl`).
