# R9 workflow tools: English synthesis — 2026-10-27

R9 strengthens the R7/R8 distinction between workflow definitions, their step placements,
actual executions and the data they consume/produce. It does **not** establish one universal
meaning of task, job, activity, artifact or “many”. The smallest defensible vocabulary
rework is clearer names and definitions, one corrected parameter alignment, and reuse of
existing plan/provenance terms wherever their semantics truly match. It is not necessary
to adopt R9's proposed catalogue of additional local classes.

This is an evidence-based proposal for Johannes. No vocabulary, exporter, shape, accepted
specification or governance rule changes. Read the [citation audit](r9-workflow-tools-citation-audit-2026-10-27.md)
for corrected identities and bounded source support, and the [per-term mapping](dmw-process-vocabulary-mapping-2026-10-27.md)
for the unchanged local @2 inventory that R7/R8 inspected. R9 itself had no private-file access.

## What the tool families actually share

| Family | Official modeling terms and structure | Data and multiplicity | Human work and limits | Evidence |
|---|---|---|---|---|
| Galaxy | workflow input, tool, workflow; nested workflows | datasets/collections; conditional-step optional outputs | UI participation does not establish an assigned human-task node | LIT-1014–LIT-1015 |
| CWL / WDL | Workflow / WorkflowStep / Process; workflow / task / call | scalar and composite types, optional values, defaults, arrays; scatter is execution expansion | no human-assignment contract in inspected core language sections | LIT-962, LIT-1016–LIT-1017, LIT-1023 |
| Nextflow | workflow, process, channels, modules | dataflow channels; incremental opt-in static typing | accepted typing ADR and migration instructions have different evidential scope from universal deployed behavior | LIT-1018–LIT-1020 |
| Snakemake / Pegasus | rule and inferred DAG; Workflow, Job, SubWorkflow | file/dependency oriented; checkpoints can reevaluate a DAG | reviewed structural models do not supply a general human review policy | LIT-1021–LIT-1022, LIT-1027–LIT-1028 |
| KNIME / historical Taverna | nodes/components/typed ports; processors/ports/data and control links | mandatory/optional ports; SCUFL2 depth and granularDepth | KNIME Hub validates versions; Taverna evidence is archived source plus RDF vocabularies | LIT-1024–LIT-1026, LIT-998–LIT-999 |
| Airflow / Prefect / Dagster / Argo / GitHub Actions | DAG/tasks; flows/tasks; ops/jobs/assets; templates/DAG/steps; workflows/jobs/steps | code/dependency graphs, runtime types, parameters/artifacts, matrices/loops | provider HITL, typed input, suspend and environment reviewers are distinct mechanisms | LIT-1032–LIT-1041 |
| BPMN / Camunda / Temporal / n8n | Process/Activity/Task; process definition/instance; Workflow Execution/Activity; nodes and executions | BPMN data/control separation and multi-instance; n8n arrays of JSON items | UserTask/ManualTask, assignees/candidates, durable external interaction and action approval have different semantics | LIT-1042–LIT-1048 |
| LangGraph / CrewAI / AutoGen / Flyte 2 | state graph nodes; agent-assigned Tasks; agents/teams/messages; tasks calling tasks | state/messages and structured outputs; Flyte typed task arguments/results and Runs/Actions | durable interrupt, final-answer feedback and blocking user proxy are different; Flyte 2 removes Flyte 1's separate workflow decorator | LIT-1049–LIT-1052 |

The common pattern is a reusable definition coordinating units of work, with dependencies
and inputs/results, plus particular execution occurrences. This is a cross-source
inference, not a single normative ontology. Control, data, message and state dependencies
cannot all be flattened into one port connection. Likewise, a subworkflow can be a declared
nested graph, a reusable call, or ordinary code calling tasks; nesting does not require a
new local `Subworkflow` class when a Workflow placed as a step already expresses it.

## Typed ports and cardinality

CWL/WDL expose structural types and composite values. KNIME exposes typed ports and
mandatory/optional connectivity. Snakemake primarily matches files. Dagster's runtime
types include `Nothing`, which can express a dependency without a passed value. n8n's
item arrays describe batches, not a universal type algebra. EDAM classifies operations,
topics, data and formats and can annotate suitable scientific steps; its bioscientific
scope does not justify making it the type system for historical research. LIT-962,
LIT-1017, LIT-1021, LIT-1023–LIT-1024, LIT-1031, LIT-1037, LIT-1047.

Keep five questions distinct: Is an input required? Can its value be null? Is one value a
collection? How many values/connections are permitted? How many executions are created?
A default is another explicit contract. CWL scatter, WDL scatter, GitHub matrices and
BPMN multi-instance concern executions, not just a Boolean many-valued parameter.
Schema.org `multipleValues` is Boolean; arbitrary min/max restrictions need their own
validation contract. Structural data schemas and semantic domain classes complement
each other. LIT-962, LIT-1007–LIT-1008, LIT-1023, LIT-1040, LIT-1042.

## Human tasks, waits, reviews and authority

BPMN's `UserTask` means human work assisted by software; `ManualTask` represents work
outside the execution application's assistance. Neither is a Person. Camunda separates
assignee, candidate users/groups and authorization; current Tasklist V2 requires explicit
authorization rather than treating candidate fields as an access-control policy.
These distinctions strengthen the earlier HumanStep plan/performer separation.
LIT-1042–LIT-1043, LIT-708.

Prefect typed input and LangGraph durable interrupts can obtain a decision, but waiting
alone does not define approval authority. AutoGen's in-run UserProxyAgent blocks in a
state its documentation warns cannot be saved/resumed; treating it as the same durable
mechanism would be misleading. CrewAI's task `human_input` reviews the agent's final
answer. n8n can approve or deny a proposed tool call **before** execution. KNIME validates
workflow versions; GitHub reviewers govern deployments with repository/plan restrictions.
These provide different review subjects and decision points. None decides DMW's merge
permissions. LIT-1025, LIT-1033, LIT-1035, LIT-1041, LIT-1048–LIT-1051.

## Versioning and pinning

| Mechanism | What the checked source establishes | Qualification |
|---|---|---|
| WorkflowHub DOI/frozen version | registered workflow/metadata snapshot | dependency and environment reproduction remains separate; LIT-1030 |
| Camunda definition version/version tag | deployed definition identity; existing instances normally retain starting version | deployment version and user tag are different; LIT-1044 |
| Prefect deployment-version history | versioned properties and live/rollback behavior in Prefect Cloud | properties and product scope differ; LIT-1036 |
| Airflow versioned Dag bundle | consistent DAG code for the run when supported/configured | local/unversioned bundles and rerun configuration qualify it; LIT-1034 |
| Temporal Worker Versioning | Pinned or Auto-Upgrade execution behavior | only Pinned guarantees one Worker Deployment Version; LIT-1046 |
| Git/source/environment references | reuse and source identity mechanisms | a branch, tag or version label does not by itself freeze every dependency; LIT-1019, LIT-1040 |

A portable run should identify the definition and implementation actually selected, plus
relevant dependencies, engine/environment and inputs. This is an inference from the
different mechanisms, not a requirement to add a new local class for each version kind.
Existing DMW version/pin relations can carry exact references where their semantics fit;
retrospective provenance records actual usage separately. A language version, deployment
version, ontology release and content digest answer different questions.

## Run provenance and machine-readable publication

PROV-O is the retrospective foundation: `Entity`, `Activity`, `Agent`, usage, generation
and responsibility. P-Plan and wfdesc describe plans/steps/parameters; wfprov describes
runs/artifacts; ProvONE adds Program/Port/Channel and Execution. A reusable definition is
not an Activity just because BPMN uses Activity in its prospective metamodel. P-Plan's
`correspondsToStep` connects an execution to its planned step. LIT-708, LIT-963,
LIT-998–LIT-999, LIT-1005.

Workflow RO-Crate 1.1 describes an executable workflow package. Its current profile
requires RO-Crate 1.3-compatible JSON-LD and types its main workflow as File,
SoftwareSourceCode and ComputationalWorkflow. Input/output metadata is optional, with
FormalParameter requirements when present. Process Run Crate covers software executions;
Workflow Run Crate adds the orchestrating workflow; Provenance Run Crate adds tool/step
detail. For 0.6, tool-run `CreateAction` records are required while step `ControlAction`
details are recommended; those are not interchangeable normative obligations. The profiles
provide export conventions rather than engine behavior, execution permission or a guarantee
of complete run reproducibility. LIT-1029, LIT-1012, LIT-710.

The earlier Bioschemas correction survives R9: RO-Crate 1.3 resolves `FormalParameter`
and `ComputationalWorkflow` under `https://bioschemas.org/terms/`; the 2021 profile uses
historical identifiers. Pin the context and restrict alignment to genuinely matching
parameter nodes. A broad local Port used for arbitrary exports/parts may require its
own identity. LIT-960, LIT-1006–LIT-1008, LIT-1029.

There are real implemented export routes: nf-prov names Workflow Run RO-Crate output;
the Leo et al. paper describes multiple implementations and PROV comparison; Dagster's
OpenLineage package is explicitly community-maintained. These establish examples, not
all-installation coverage or an identical semantics across engines. Pegasus logs and
Temporal Event History are operational evidence, requiring a deliberate mapping before
claiming standard interchange. LIT-1020, LIT-710, LIT-1038, LIT-1028, LIT-1045.

MCP 2026-07-28 exposes JSON Schema tool input/output contracts; ACP exposes session,
plan, message, permission and tool-call structures. They are protocols, not workflow
ontologies. ACP v1 and draft v2 differ on whether a prompt response completes a turn or
acknowledges acceptance; it is unsafe to infer runtime completion from a generic response
label across versions. Agent model calls, tool calls and memory/state may be recorded
with existing provenance entities/activities first; no checked consensus requires a
large mandatory agent ontology. LIT-1053, LIT-395, LIT-397, LIT-1049–LIT-1051.

## Agreement, disagreement and remaining unknowns across R7/R8/R9

All three reports support external term reuse after checking actual meaning, separating
definitions from runs, keeping identifiers/version metadata explicit, and documenting
local semantics with examples. R9 supplies the missing engine perspective for IMP-201.
It strengthens the case for ordinary “workflow”, “step”, “input”, “output”, “parameter”,
“run”, “version”, “human task” and “review”, with qualified definitions.

R9's proposed six-layer class inventory is the report author's design inference; it is
not an established shared vocabulary. The sources disagree in substance on task/job/activity
granularity, ports versus files/state/messages, human responsibility and version guarantees.
R7's ontology correspondences cannot settle these differences through label matching.
R8's publication guidance does not prove adoption benefits from a particular DMW label.

The comprehension evidence remains indirect. Figl's review and the Stark et al. proceedings
abstract are abstract-level checks here. Mendling et al. study syntax comprehension and
expertise; Lübke et al. study layout with 21 professional software developers. These are
not controlled rankings of workflow engines or of DMW terms for historians/archivists.
Garijo et al.'s 177-workflow analysis identifies recurrent scientific motifs, not a
vocabulary-preference experiment. Galaxy's platform paper is identity-verified but its
primary body remains unread. A small domain-user terminology exercise remains a local
validation proposal. LIT-1054–LIT-1059.

Remaining work is explicit: formal consistency of optional ontology bridges, executable
export/round-trip conformance, arbitrary cardinality representation, exact DMW data/literal
serialization, review/lifecycle interoperability, current licences outside the bounded
checks, empirical expert adoption and any feature absence not established by inspected
sources. OWL-S/PSL/PWO/DUL and interpretation/claim alignment are not resolved by R9.

## New implications for DMW

The [new IMP-202–IMP-209 entries](../implications-for-dmw.md#r9-workflow-tools-2026-10-27)
are proposals for Johannes. They cover the minimum vocabulary change, value/execution
multiplicity, human-task/review boundaries, selected run versions, reuse of provenance
profiles, schema/ontology distinctions, bounded expert evidence and closure of IMP-201's
engine-comparison dependency. No dependent implementation was performed.
