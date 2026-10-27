# Workflow and Pipeline Models: A Comparative Study of Workflow Semantics, Human Tasks, Provenance, Versioning, and Machine-Readable Vocabularies

## Scope, method, and executive findings

This review covers the requested scientific-workflow systems (Galaxy, CWL, Nextflow, Snakemake, WDL, KNIME, Taverna, Pegasus), workflow-description and packaging standards (RO-Crate, Workflow RO-Crate, Workflow Run Crate, Bioschemas ComputationalWorkflow, WorkflowHub, EDAM), orchestration systems (Apache Airflow, Prefect, Dagster, Argo Workflows, GitHub Actions), business-process and automation systems (BPMN 2.0.2, Camunda 8, Temporal, n8n), and agent systems/protocols (LangGraph, CrewAI, AutoGen, MCP, Agent Client Protocol). I added **Flyte** as a comparably important typed workflow orchestrator and **P-Plan** as a provenance/plan ontology that is particularly relevant when designing a reusable process vocabulary. [S45, official documentation; S24, ontology specification]. citeturn22search3turn22search6

The analysis distinguishes four things that are often conflated:

1. a **prospective workflow model**—what is intended to execute;
2. a **runtime model**—what the engine actually schedules;
3. a **provenance model**—what happened during a particular execution; and
4. an **interchange or semantic model**—what another system can interpret without executing the original implementation.

That distinction is important because many popular systems have excellent internal runtime models but no public semantic vocabulary, while RO-Crate/PROV/ProvONE/Bioschemas do almost the reverse: they provide interoperable descriptions but are not execution engines. This distinction is directly reflected in PROV-O's separation of `Entity`, `Activity`, and `Agent`, P-Plan's distinction between plans and executions, and Workflow Run Crate's distinction between workflow descriptions and execution actions. [S22, W3C Recommendation; S24, ontology specification; S18, profile specification]. citeturn22search0turn22search6turn5search4

The strongest cross-system common denominator is surprisingly small: **a workflow/process contains or coordinates executable units; units consume something and produce something; dependencies define ordering or dataflow; an execution instantiates the definition; executions have states and timestamps; and reusable nested units are common.** The semantics beyond that point diverge quickly. Scientific systems tend to foreground typed data and reproducibility; orchestration systems foreground scheduling and executable code; BPMN foregrounds control-flow and organizational responsibility; agent systems foreground mutable state, messages, tools, memory and interruptions. [S3, official CWL guide; S25, Airflow documentation; S34, BPMN specification; S39, LangGraph documentation]. citeturn0search1turn16search12turn20view0turn14search28

The most reusable existing semantic stack for a project designing a new vocabulary is therefore **not one tool's object model**. The evidence supports a layered alignment: use **PROV-O** for retrospective provenance; **P-Plan/ProvONE** where explicit correspondence between plans and executions is required; **Workflow RO-Crate and Workflow Run Crate** for portable JSON-LD packaging and workflow/run interchange; **schema.org/Bioschemas** for discoverable workflow metadata; **EDAM** for life-science operations, data and formats; and borrow the human-responsibility distinctions of **BPMN User Tasks and Resource Roles** rather than inventing a generic `human=true` flag. [S17–S24, specifications/ontologies; S34, BPMN specification]. citeturn5search0turn5search4turn4search1turn4search2turn22search0turn3search14turn22search6turn20view0

For AI agents, no equivalently mature workflow ontology has emerged. LangGraph, CrewAI and AutoGen expose useful implementation models, while MCP and ACP publish machine-readable **protocol** schemas rather than workflow ontologies. MCP is especially relevant for typed tool interfaces because its July 2026 specification uses full JSON Schema 2020-12 for tool `inputSchema` and `outputSchema`; it should nevertheless be aligned as a *tool-call/interface layer*, not treated as a process vocabulary. [S42, protocol specification; S43, protocol announcement]. citeturn15search13turn15search0

Finally, the evidence for “which model domain experts find easiest” is much weaker than the tooling literature sometimes implies. BPMN has a substantial experimental literature on process-model comprehension; that literature finds that comprehension depends on model complexity, layout, expertise, familiarity and modularization rather than on notation name alone. I found no credible controlled head-to-head study demonstrating that Galaxy, KNIME, CWL, Nextflow, BPMN, n8n and agent graphs can be ranked on a single domain-expert-understandability scale. [P2, peer-reviewed review; P3, peer-reviewed experiment series]. citeturn21search0turn21search1

**Method.** Primary evidence was prioritized: normative specifications, current official documentation, official repositories/schemas and project profiles. Peer-reviewed work is marked `[P…]`; primary specifications/documentation are `[S…]`. Searches were conducted against material available on **27 October 2026**. Where the reviewed primary documentation did not establish a feature, the tables say **“not located”** or **“not specified”**, rather than inferring absence from implementation behavior.

## Comparison matrix

In this table, **schema** means a machine-processable structural contract such as JSON Schema, XSD, CRD/OpenAPI or protocol IDL; **vocabulary/ontology** means persistent semantic terms intended for reuse across implementations.

| Tool / standard | Workflow, step kinds, sub-workflow | Inputs, outputs, cardinality and dataflow | Human work / review | Versioning, run pinning and provenance | Published schema / vocabulary / identifier / licence |
|---|---|---|---|---|---|
| **Galaxy** | Workflow graph containing workflow-input, tool and nested-workflow steps; workflow editor exposes these as explicit step categories. [S1, official training documentation] citeturn0search0 | Data are primarily datasets, dataset collections and tool parameters; optional/conditionally skipped steps can yield optional outputs. [S1–S2, official docs/release documentation] citeturn0search0turn0search16 | No general `HumanTask`/assignment primitive was located in the workflow language reviewed; people interact through the Galaxy UI before/during invocations rather than as typed workflow nodes. [S1, reviewed official model] citeturn0search0 | Workflows expose version metadata and executions are **workflow invocations** associated with histories/jobs; the reviewed sources did not establish a portable immutable version identifier equivalent to a Git SHA in every invocation record. [S1, official docs; null result] citeturn0search0 | Galaxy workflow JSON/gx formats are machine-readable implementation formats, but no official RDF/OWL process vocabulary was located in the reviewed material. **Ontology: none located.** |
| **CWL** | `Workflow` has `WorkflowStep`s; a step can run a `CommandLineTool`, `ExpressionTool`, another `Workflow`, or related `Process`. Nested workflows are first-class. [S3, official guide/specification] citeturn0search1turn0search29 | Explicit `InputParameter`/output types: primitive types plus `File`, `Directory`, arrays, records and unions; `null` in a union represents optionality; arrays represent many-valued ports; defaults are supported. [S4, official language guide] citeturn0search5turn0search33 | No human-task, approver or assignment construct in the CWL process model. [S3–S4, specification review; null result] citeturn0search1turn0search5 | Definition has `cwlVersion`; executable references can pin files/images externally. Run provenance is implementation-side rather than part of core CWL. `cwltool`'s **CWLProv** ecosystem maps run provenance to PROV/Research-Object concepts; newer Workflow Run Crate work provides another interoperable route. [P1, peer-reviewed provenance study] citeturn19search18 | CWL/Schema Salad provides machine-readable schemas and YAML/JSON representations; it is a schema language rather than a workflow ontology. |
| **Nextflow** | DSL has `workflow`, `process` and composable/nested workflows/modules; processes communicate through channels. [S5, official docs] citeturn0search6 | Process inputs/outputs are qualified ports over channels; modern Nextflow has an evolving static type system, including typed processes/workflows and record types. [S5, official migration/language documentation] citeturn0search6 | No native organizational `HumanTask`/assignee model located. External interaction can be coded, but is not a semantic workflow primitive. [S5, model review; null result] citeturn0search6 | Git-based sharing/revisions and container/environment pinning are central reproducibility mechanisms. The official **nf-prov** plugin emits provenance including **Workflow Run RO-Crate** and BioCompute Object formats. [S6–S7, official docs/repository] citeturn0search22turn19search10 | No Nextflow process ontology located; DSL/schema are implementation-level. nf-prov provides a mapping **out** to an interoperable provenance model. |
| **Snakemake** | Workflow is rules and their inferred dependency graph; a `rule` normally declares `input`, `output` and execution directives; modules/subworkflows support composition. [S8, official docs] citeturn0search7turn0search23 | Inputs/outputs are primarily file-oriented named or positional collections; dependency edges are inferred by matching required inputs to produced outputs. This is not a general nominal port-type system like CWL/WDL. [S8, official docs] citeturn0search27 | No native human-task/assignment semantics located. [S8, reviewed official docs; null result] citeturn0search7 | Git, Conda/container environments and workflow deployment support reproducibility; `--summary` records rule/output creation information and can expose software-version information. [S9, official docs] citeturn0search31 | No core RDF/OWL vocabulary located. RO-Crate tooling exists around Snakemake, but reviewed evidence did not establish it as the core language's normative provenance format. |
| **WDL** | `workflow`, `task`, `call`, conditional and `scatter`; workflows can call reusable executable components. [S10, official WDL documentation] citeturn1search7turn1search3 | Strong types include scalar, file/directory and composite/container types; `?` marks optional types, and arrays provide many-valued inputs. [S10, official docs] citeturn1search0turn1search9 | No human-task, assignment or review construct in the WDL language. [S10, specification review; null result] citeturn1search7 | Language versions are explicit; engines such as Cromwell may expose execution metadata, but WDL itself does not standardize a PROV-compatible run record. [S10, language-level evidence] citeturn1search7 | Formal language specification/grammar; no official WDL RDF/OWL workflow ontology located. |
| **KNIME** | A workflow is interconnected **nodes**. Nodes have input/output **ports**; reusable **components** and metanodes encapsulate subgraphs. [S11, official guide] citeturn2search0turn2search3 | Ports have types; KNIME distinguishes mandatory and optional ports and prominently uses typed tabular data. Components expose configurable input/output ports. [S11, official guide] citeturn2search0turn2search3 | KNIME Business Hub supports validation/approval statuses, reviewers and permission-controlled actions, giving it substantially stronger review semantics than most scientific DSLs. [S12, official product docs] citeturn2search1 | Hub deployments can target a specific workflow version. [S12, official docs] citeturn2search12 | Structured workflow summaries can be emitted as JSON/XML, but no KNIME-owned semantic process ontology was located. [S11, official docs] citeturn2search5 |
| **Apache Taverna / SCUFL2** | SCUFL2 represents workflow bundles, workflows, processors, ports and data links; reusable/nested workflow structures are part of the model. [S13, official Apache API] citeturn3search11 | Explicit workflow/processor input and output ports and data links; historical Taverna semantics also supported list depth. [S13, official API/model] citeturn3search11 | No general first-class approval task in the core model located. [S13, model review] citeturn3search11 | SCUFL2 exposes revision concepts; Taverna provenance was mapped to W3C PROV through **wfprov**, while **wfdesc** described workflow structure. [S13–S14, official APIs/vocabularies] citeturn3search13turn3search2 | **Yes: RDF/OWL vocabularies**, notably `wfdesc` and `wfprov`, historically under `purl.org/wf4ever/...`; wfprov is PROV-oriented. [S14, vocabulary documentation] citeturn3search7 |
| **Pegasus** | **Abstract Workflow** is a DAG; executable nodes are jobs, including ordinary jobs and subworkflow/DAX/DAG jobs; logical files connect jobs. [S15, official schema/docs] citeturn1search6turn1search2 | Job `uses` relations identify inputs and outputs. The workflow schema emphasizes files and executable transformations rather than a CWL-style scalar algebra. [S15, official schema] citeturn1search2 | No native approval/user-task model located. [S15, schema review] citeturn1search2 | Submission directories record workflow UUIDs, planner/version metadata, DAG files, Stampede runtime provenance, job-state logs and Kickstart provenance. [S16, official docs] citeturn1search4 | **Yes, structural schema:** current workflow syntax is machine-readable YAML backed by published schemas. No normative Pegasus RDF ontology located. [S15, official schema] citeturn1search2 |
| **Workflow RO-Crate** | Metadata profile for a `ComputationalWorkflow`, not an execution engine; packages workflow source, related software/data and metadata. [S17, profile specification] citeturn5search0 | Uses schema.org/Bioschemas-style workflow inputs/outputs and JSON-LD entities. [S17, profile] citeturn5search0 | People appear naturally as metadata agents/authors, but there is no dedicated review-task execution primitive. [S17, profile review] citeturn5search0 | Supports workflow-version metadata and portable packaging; does not itself constitute retrospective execution provenance. [S17, profile] citeturn5search0 | **Yes: JSON-LD profile.** Current profile identifier `https://w3id.org/workflowhub/workflow-ro-crate/1.1`. [S17, specification] citeturn5search0 |
| **Workflow Run / Provenance Run Crate** | Extends RO-Crate from workflow description to executions; workflows and steps are linked to runtime actions. [S18, profile] citeturn5search4 | Inputs become action `object`s and outputs `result`s; step executions can be represented as `ControlAction`/`CreateAction` linked to prospective `HowToStep` descriptions. [S18, profile] citeturn5search4 | Schema.org `agent` can identify people/software involved, but “approval” remains application/domain semantics rather than a distinguished core action type. [S18, profile review] citeturn5search4 | Explicit prospective/retrospective provenance. Version 0.6 identifiers include `https://w3id.org/ro/wfrun/provenance/0.6`; profile source is Apache-2.0. [S18, specification] citeturn5search4 | **Yes: JSON-LD vocabulary/profile**, persistent `w3id.org` identifiers; aligned conceptually with W3C PROV. [S18; P1, specification + peer-reviewed evidence] citeturn5search4turn19search18 |
| **WorkflowHub** | Registry/repository rather than engine; packages computational workflows, commonly using Workflow RO-Crate. [S19, official docs] citeturn5search2turn5search11 | Defers workflow ports/types to the packaged workflow/profile. [S19, official docs] citeturn5search2 | Supports contributors/credits/access but does not define runtime user tasks. | Individual workflow versions can be frozen/cited; public frozen versions can receive DataCite DOIs. [S19, official docs] citeturn5search3 | **Yes indirectly:** Workflow RO-Crate plus GA4GH TRS v2 interfaces. [S19, official docs] citeturn5search11 |
| **Bioschemas ComputationalWorkflow** | Schema.org profile specializing `CreativeWork` / `SoftwareSourceCode` as `ComputationalWorkflow`. [S20, profile] citeturn4search1turn4search7 | `input` and `output` use `FormalParameter`; profile declares expected cardinality/requirements and permits semantic annotations. [S20, profile] citeturn4search1 | People are metadata contributors/authors; no runtime approval semantics. | Explicit `version` property; no execution history model. [S20, profile] citeturn4search1 | **Yes:** canonical type `https://bioschemas.org/ComputationalWorkflow`; profile conventions are machine-readable schema.org/RDF/JSON-LD compatible. Bioschemas site/profile material is published under the site's stated CC terms. [S20, profile/site] citeturn4search7turn4search9 |
| **EDAM** | Not a workflow model; ontology partitions terms primarily into **topic, operation, data and format**. [S21, ontology] citeturn4search2 | Excellent semantic annotation vocabulary for what a scientific step does and what data/format it consumes/produces; does not express workflow control flow/cardinality by itself. [S21, ontology] citeturn4search2 | No human-task/assignment semantics. | No run/provenance layer. | **Yes: OWL ontology.** Persistent identifiers have the form `http://edamontology.org/{subontology}_{id}`. [S21, ontology] citeturn4search2turn4search4 |
| **PROV-O** | Generic provenance, not a workflow definition language: `prov:Activity`, `prov:Entity`, `prov:Agent`. [S22, W3C Recommendation] citeturn22search0 | `used`, `wasGeneratedBy`, `wasDerivedFrom`, etc. describe runtime relationships but not typed workflow ports/cardinality. [S22, W3C namespace/spec] citeturn22search8 | `Agent`, `Association`, `hadRole` can state responsibility, but PROV-O does not define `ApprovalTask`. [S22, W3C Recommendation] citeturn22search0 | Excellent retrospective provenance; `wasRevisionOf` represents revision relations. [S22, W3C namespace] citeturn22search8 | **Yes: OWL2 W3C Recommendation.** Namespace `http://www.w3.org/ns/prov#`; governed by W3C specification/document terms. [S22] citeturn22search0turn22search8 |
| **ProvONE** | Extends PROV for scientific workflows and connects prospective workflow structure to retrospective execution. [S23, ontology repository/specification] citeturn3search14turn3search3 | Adds workflow-oriented program/port/channel concepts beyond generic PROV. [S23, ontology] citeturn3search14 | Relies principally on PROV agents/associations rather than a rich business-human-task model. | Designed specifically to represent both prospective and retrospective workflow provenance. [S23, ontology] citeturn3search14 | **Yes: RDF/OWL extension of PROV**, with DataONE-hosted/versioned identifiers. [S23] citeturn3search14 |
| **Apache Airflow** | `Dag` encapsulates a workflow; **Tasks** are discrete units of work, generally instantiated from **Operators**; dependencies form the DAG. [S25, official docs] citeturn16search12 | TaskFlow/XCom moves serializable values between tasks; Params use JSON-Schema validation/defaults; dynamic task mapping handles fan-out/many executions. [S25, official docs] citeturn6search0turn6search16 | Current Airflow includes human-in-the-loop tasks that can defer execution and expose review/input forms, with access constrained by Airflow roles. [S26, official release/docs] citeturn6search24 | A `DagRun` is an instantiated DAG. Airflow 3 **Dag Bundles** are versioned so a run can continue using one bundle version even if source changes; task details expose Dag version/bundle metadata. [S27, official docs] citeturn16search0turn16search8 | Machine-readable serialization/API schemas exist, but no public semantic workflow ontology was located. |
| **Prefect** | `flow`, `task`, subflow; ordinary Python control flow can determine execution structure dynamically. [S28, official docs] citeturn6search5 | Python/Pydantic-style values; flow parameters and human-resume input can be type-checked. Results/futures carry task outputs. [S28, official docs] citeturn6search1 | `pause`/`suspend` can wait for validated human input and resume later; Cloud RBAC constrains orchestration operations. [S28, official docs] citeturn6search1turn6search17 | Deployments have version histories and rollback/promotion; flow-run records expose both `flow_version` and `deployment_version`. [S29, official API/docs] citeturn16search1turn16search17 | Pydantic/OpenAPI/JSON-schema-oriented API contracts, but no reusable process ontology located. |
| **Dagster** | Modern Dagster emphasizes **assets**, while `op`, `graph`, and `job` remain executable orchestration concepts. [S30, official docs] citeturn17search9turn17search0 | `DagsterType` checks op input/output values; generics include list/optional; `DynamicOutput` supplies map/collect many-valued semantics. [S30, official API] citeturn17search0turn17search3 | No first-class organizational approval/user-task construct was located in reviewed core documentation. [S30, null result] citeturn17search0 | Runs/events/asset materializations provide execution and lineage records. A **community-supported** OpenLineage integration emits OpenLineage events; this should not be described as the core Dagster provenance ontology. [S31, official integration catalogue] citeturn17search7 | Rich APIs/metadata schemas, no Dagster semantic ontology located. |
| **Argo Workflows** | Kubernetes `Workflow` is built from **templates**; template kinds include container, script, DAG, steps, resource and suspend; templates can recursively invoke reusable templates. [S32, official docs] citeturn6search3turn6search21 | Distinguishes **parameters** and **artifacts**; output artifacts feed input artifacts; loop outputs can form JSON arrays. [S32, official docs] citeturn6search12turn6search27 | `suspend` pauses progress and can require manual resume, but core Argo does not provide BPMN-like candidate users/assignees/reviewer roles. [S32, official docs] citeturn6search18 | Workflow status/logs/artifacts are retained/archiveable; `WorkflowTemplate` is reusable cluster state. Reviewed sources did not establish intrinsic semantic-version pinning equivalent to Airflow's Dag bundle version. [S32, official field/reference docs; null result] citeturn16search3turn16search19 | **Yes structurally:** Kubernetes CRD/OpenAPI-oriented fields; no RDF/OWL workflow vocabulary located. [S32] citeturn16search7 |
| **GitHub Actions** | YAML **workflow** contains **jobs**; jobs contain **steps**, each of which may run shell commands or an **action**; reusable workflows provide composition. [S33, official docs] citeturn10search0turn10search14 | Workflow/action inputs/outputs and job outputs; `matrix` creates multiple job runs over combinations. [S33, official docs] citeturn10search22turn10search15turn10search4 | **Environments** can require reviewers and wait timers; deployments can wait for approval and may prohibit self-review. [S34, official docs] citeturn10search1turn10search5 | Workflow runs are tied to repository refs/commits; actions/reusable workflows can be pinned to a ref/version, with immutable commit SHAs offering strongest identity. Run logs/artifacts/deployment records provide operational provenance. [S34, official docs] citeturn10search6turn10search11 | YAML/action metadata are machine-readable configuration, but GitHub publishes no workflow RDF/OWL ontology in the reviewed docs. |
| **BPMN 2.0.2** | Normative `Process`; `Activity` specializes into `Task`, `SubProcess`, `CallActivity`, etc. Task specializations include **ServiceTask, UserTask, ManualTask, ScriptTask, BusinessRuleTask, SendTask, ReceiveTask**. [S35, OMG specification] citeturn20view0turn20view1 | `InputOutputSpecification`, `DataInput`, `DataOutput`, `ItemDefinition` and data associations model data. Multi-instance and loop markers provide repetition/cardinality semantics at activity level. [S35, OMG specification] citeturn20view0 | Richest human model in this survey: **UserTask**, **ManualTask**, human performers, potential owners and resource roles; lanes/participants express organizational responsibility. [S35, normative specification] citeturn13search1 | BPMN standardizes the definition/interchange model but not one universal runtime provenance format or process-version policy; engines add those. [S35, specification boundary] citeturn13search0 | **Yes, normative machine-readable metamodel/XSD**, including `BPMN20.xsd` and CMOF/DI artifacts under the OMG BPMN specification identifier. It is **not an official RDF/OWL ontology**. [S35] citeturn13search0 |
| **Camunda 8** | Executes a supported executable subset of BPMN; User Tasks and service-oriented tasks retain BPMN terminology. [S36, official docs] citeturn11search1 | Process variables and task/form mappings carry data; typing depends on BPMN/Camunda expression/form/API layers rather than CWL-style formal ports. [S36, official docs] citeturn11search1 | User Tasks have **assignee**, **candidate users/groups**, assignment/completion listeners and authorization checks. [S36, official docs] citeturn11search1turn11search10turn11search20 | Deploying a changed process definition creates a new numeric **process definition version**; existing process instances normally continue on the version with which they started, while new ones use the latest. Version tags are distinct from numeric versions. [S37, official docs] citeturn18search0turn18search4 | BPMN XML plus Camunda extensions; no separate Camunda process ontology located. |
| **Temporal** | User code defines **Workflows**; side-effecting/external operations are **Activities**; composition uses Child Workflows. Signals, Updates, Queries and timers mediate interaction. [S38, official docs] citeturn11search5turn11search8 | Inputs/results use host-language SDK types/serializers, not a cross-language port ontology. Activity results are recorded in Event History and reused during deterministic replay. [S38, official docs] citeturn11search5 | No BPMN-style HumanTask object. Human approval is a durable programming pattern: workflow waits; a **Signal** or **Update** supplies approval/input and resumes execution. [S38, official guide] citeturn11search2 | **Event History** is the durable run record. **Worker Versioning** maps/pins executions to Worker Deployment Versions/builds; patching is the alternative for deterministic evolution. [S39, official docs] citeturn18search1turn18search17turn18search28 | Protocol/API schemas exist, but no Temporal workflow RDF/OWL vocabulary located. |
| **n8n** | Workflow is a graph of **nodes**; nodes receive/process/pass data; **Execute Sub-workflow** invokes another workflow. [S40, official docs] citeturn18search14turn18search22 | Data flow between nodes as collections of structured items/JSON-like values. [S40, official docs] citeturn18search14 | Supports waiting for responses and explicit **Approve/Deny** gates before an AI Agent executes selected tools; Slack's “Send and Wait for Response” records who replied. [S41, official docs] citeturn18search33turn18search30 | Workflow history stores previous versions separately from **executions**; newer publish/draft behavior creates versions, and RBAC distinguishes view/execute/edit/publish permissions. [S41, official docs/API] citeturn18search10turn18search29turn18search11 | JSON workflow/API representations, but no public semantic process vocabulary located. |
| **LangGraph** | Directed/state graph of **nodes** and edges; nodes update shared **state**; **subgraphs** provide composition. [S42, official docs] citeturn14search28turn14search20 | State can use Python typing/schema mechanisms; reducers define how node updates combine. Tool calls are commonly represented by agent/tool nodes rather than ontology-level steps. [S42, official docs] citeturn14search28 | `interrupt()` pauses a graph, persists state and waits indefinitely for external input; approval/review patterns are durable because they rely on checkpoint persistence. [S42, official docs] citeturn14search0turn14search4 | Checkpointers persist per-thread execution state; stores provide longer-term memory. Checkpoints are **runtime-state versions**, not by themselves immutable versions of the graph definition. [S42, official docs] citeturn14search8 | No LangGraph RDF/OWL workflow vocabulary located. |
| **CrewAI** | Two main abstractions: **Crews** containing agents/tasks and event-driven **Flows** combining code, LLM calls and crews. [S43, official docs] citeturn14search5turn14search17 | `TaskOutput` supports raw text, JSON and Pydantic-structured outputs; Flow state is shared/transformed; memory can persist/retrieve facts. [S43, official docs] citeturn14search29turn14search13 | Supports task human input and Flow human-feedback/HITL mechanisms. [S43, official docs] citeturn14search9turn14search37 | Built-in tracing records Crew/Flow behavior, but no model-level immutable workflow-definition version/pin mechanism comparable to Airflow or Camunda was located. [S43, official docs; null result] citeturn14search21 | No published CrewAI semantic workflow vocabulary located. |
| **AutoGen** | **Agents** exchange typed messages; **Teams** such as `RoundRobinGroupChat` and `SelectorGroupChat` orchestrate multi-agent work. [S44, official docs] citeturn14search6turn14search14 | Tool calls and tool results are explicit message/event types; structured output is supported; multiple tool calls may execute concurrently. [S44, official API] citeturn14search10 | `UserProxyAgent` transfers control to the application/user and waits for feedback; placement/selection depends on team strategy. [S44, official docs] citeturn14search2 | Agent/team state and traces exist, but no general workflow-definition version/pinning vocabulary was located. | Serializable YAML/JSON component configuration exists, but no RDF/OWL process vocabulary located. |
| **MCP 2026-07-28** | **Not a workflow language.** Protocol exposes **tools, resources, prompts** and extensions such as long-running tasks. [S46, normative protocol] citeturn15search4turn15search7 | Tool `inputSchema` and `outputSchema` use full **JSON Schema 2020-12** in the 2026-07-28 revision; structured content can be any JSON value. [S46, official release/specification] citeturn15search0turn15search13 | **Elicitation** permits a server to request user input during another operation, but the specification explicitly does **not** mandate a particular user-interface model. [S46, normative spec] citeturn15search11 | Protocol revision uses date identifiers such as `2026-07-28`; the new tasks extension has its own lifecycle. [S46, normative spec] citeturn15search17turn15search7 | **Yes: TypeScript source-of-truth schema + generated JSON Schema.** This is a protocol vocabulary/schema, not a workflow ontology. [S46] citeturn15search16 |
| **Agent Client Protocol (ACP)** | **Not a general workflow language.** Models editor/client ↔ coding-agent interaction through sessions, prompt lifecycle, tool calls, plans, notifications and requests. [S47, official protocol] citeturn15search2turn15search15 | Strong machine-readable protocol structures; official schema underlies SDK models. [S47, official schema] citeturn15search3turn15search31 | Explicit client interaction/elicitation and permission UX are central because the human remains in the client/editor. [S47, official protocol/update] citeturn15search14 | As of 27 October 2026, v1 is the stable documented family while **ACP v2 is published in Draft** (announced 20 July 2026). [S47, dated official announcement] citeturn15search21turn15search14 | **Yes: protocol schema / JSON-RPC data model**, not a workflow ontology. |
| **Flyte 2** *(added)* | Flyte 2 deliberately collapses former task/workflow distinctions: **“everything is a task”**; a workflow is a task that calls other tasks. Each nested execution is recorded as an **action**. [S45, official docs] citeturn22search3turn22search35 | Python function signatures provide typed arguments/results; remote calls move inputs/outputs between task executions. [S45, official docs] citeturn22search19 | No first-class organizational approval task was located in the reviewed Flyte 2 core docs. [S45, null result] citeturn22search3 | Calling a task creates a **run**; individual task executions are **actions**. Run context records invocation-time execution/storage/cache settings. [S45, official docs] citeturn22search35turn22search15 | Strong API/IDL model, no published RDF/OWL process vocabulary located. |

Two high-level distinctions emerge from this matrix. First, **strong typing and strong human-work semantics rarely coexist in one core language**: CWL/WDL/Dagster are stronger on computational data contracts; BPMN/Camunda are stronger on responsibility and task lifecycle. [S3–S4, S30, S35–S37; comparative synthesis]. citeturn0search1turn0search5turn17search0turn13search1turn11search1 Second, **the systems with the strongest internal run records are not necessarily those with the strongest interoperable provenance**: Temporal's Event History and Airflow's DagRun metadata are operationally rich but engine-specific, whereas PROV-O, ProvONE and Workflow Run Crate were explicitly designed for cross-system interpretation. [S22–S23, S27, S38–S39; comparative synthesis]. citeturn22search0turn3search14turn16search8turn11search11

## Workflow structure, typing, and dataflow

**Question one — workflow, step/task, sub-workflow, inputs/outputs and data passed between steps.**

There are at least four recurrent structural families.

**Port-and-dataflow languages.** CWL is the clearest representative: a `WorkflowStep` has declared inputs and outputs and invokes a `Process`; files, directories, primitive values, records and arrays are part of the language's type system. Arrays make “many” explicit at the type level, while optionality is represented through unions containing `null`. [S3–S4, official specification/user guide]. citeturn0search1turn0search5 WDL takes a similar typed-language approach with `task`, `workflow`, `call`, `scatter`, optional types and composite data types. [S10, official documentation]. citeturn1search7turn1search9turn1search3 KNIME's equivalent is graphical rather than textual: nodes connect through typed ports, and components encapsulate reusable graphs. [S11, official documentation]. citeturn2search0turn2search3

**File/dependency languages.** Snakemake's fundamental abstraction is different: rules describe files that must exist and files they produce, and the engine derives the DAG by matching these file requirements. That makes its `input`/`output` terminology superficially similar to CWL while giving it more strongly file-oriented semantics. [S8, official documentation]. citeturn0search23turn0search27 Pegasus is likewise strongly oriented to logical files and executable jobs in an abstract DAG. [S15, official schema]. citeturn1search2

**Code-first orchestrators.** Airflow, Prefect, Temporal, Dagster and Flyte expose workflow semantics through programming-language APIs. In Airflow a Task is a scheduled unit inside a DAG; in Prefect `flow` and `task` wrap Python functions; Temporal distinguishes deterministic Workflow code from Activities; Dagster distinguishes ops/jobs from data assets; and Flyte 2 deliberately goes further by saying that a workflow is simply a task calling tasks. [S25, S28, S30, S38, S45; official documentation]. citeturn16search12turn6search5turn17search9turn11search5turn22search3 This family is expressive but makes static machine interpretation harder because the graph may depend on ordinary program execution. That latter statement is a synthesis, not a claim that all five are equally dynamic. [S28, S38, S45; inference from documented execution models]. citeturn6search5turn11search5turn22search35

**Process/control-flow models.** BPMN starts with an `Activity` hierarchy rather than with file/data ports. Its explicit task taxonomy—Service, User, Manual, Script, Business Rule, Send, Receive—describes *how work is performed*, and subprocess/call-activity constructs model decomposition. [S35, normative specification]. citeturn20view0turn20view1 Data exists in BPMN through data inputs, outputs, objects, item definitions and associations, but it is not the notation's only or dominant organizing axis. [S35, normative specification]. citeturn20view1

Agent frameworks introduce a fifth family: **state/message/tool-call orchestration**. LangGraph nodes read/update graph state; CrewAI Tasks are agent-assigned objectives with expected/structured outputs; AutoGen chiefly orchestrates agents exchanging messages and invoking tools. [S42–S44, official framework documentation]. citeturn14search28turn14search29turn14search10 These are therefore closer to control-state machines or conversational coordination systems than to a classic fixed-port scientific DAG. [S42–S44; comparative inference]. citeturn14search28turn14search14

A useful neutral vocabulary should consequently avoid requiring that every workflow edge be a “data port connection.” A more interoperable minimum is:

`Workflow/Plan → Step/Activity → Dependency`, with optional `Input/Output/Parameter`, where a dependency can be specialized as **data**, **control**, **message**, **resource**, or **state-update** dependency. This design is an inference from the incompatible but recurring structures above, not a term set already standardized by one source. [S3, S25, S35, S42; synthesis]. citeturn0search1turn16search12turn20view0turn14search28

The same caution applies to cardinality. There are at least four meanings of “many” in scope: an array/list value on one port (CWL/WDL); a collection of datasets (Galaxy); dynamic fan-out into many task instances (Airflow mapping, WDL scatter); and repeated execution of an activity (BPMN multi-instance). These should not be collapsed into one `multiple=true` flag because they make different claims about data shape and execution multiplicity. [S4, S10, S35; specifications; Galaxy evidence from workflow/data model]. citeturn0search5turn1search3turn20view0

## People in the loop

**Question two — human tasks, approvals/reviews, assignment, waiting and authorization.**

BPMN provides the richest **conceptual** human-work model. A `UserTask` denotes work performed by a human with software assistance, while a `ManualTask` represents human work not managed through such an application; resource roles and performer concepts describe who is eligible or responsible. [S35, normative specification]. citeturn13search1 Camunda turns those concepts into operational task management through `assignee`, `candidateUsers`, `candidateGroups`, task lifecycle events and authorization controls. [S36, official engine documentation]. citeturn11search1turn11search10turn11search20

This is substantially more semantically precise than a generic “pause and ask somebody” primitive. It distinguishes at least: **work type**, **eligibility**, **assignment**, **claim**, **completion**, and **authorization**. [S35–S36; comparative synthesis]. citeturn13search1turn11search20 For a reusable process vocabulary, these should be modeled independently; e.g. `HumanTask` should not imply that the task is assigned to exactly one person, and `Reviewer` should not be synonymous with `Assignee`.

Several modern orchestrators now expose a second, lighter pattern: **durable wait-for-input**. Prefect can pause or suspend a flow and validate the input supplied at resume time. [S28, official docs]. citeturn6search1 Temporal workflows can wait durably on a condition until a Signal or Update delivers an approval or other external input. [S38, official guide]. citeturn11search2 LangGraph `interrupt()` checkpoints graph state and waits until external input resumes it. [S42, official docs]. citeturn14search0 Argo's `suspend` template also pauses workflow progression until manual or timed resumption. [S32, official docs]. citeturn6search18

Those four mechanisms look similar operationally but have different semantics. Argo `suspend` says almost nothing about *who* is allowed to resume; LangGraph `interrupt()` gives the application an interaction hook; Prefect can require structured/type-checked input; Temporal exposes a durable message/update protocol. They therefore should map to a generic notion such as `AwaitExternalInput` or `Suspension`, not automatically to `Approval`. [S28, S32, S38, S42; synthesis]. citeturn6search1turn6search18turn11search2turn14search0

A third pattern is **explicit review policy**. GitHub environments can require designated reviewers, delays and restrictions such as preventing self-review before a deployment job proceeds. [S34, official documentation]. citeturn10search1turn10search5 KNIME Business Hub exposes workflow validation/approval statuses and reviewer-oriented governance. [S12, official documentation]. citeturn2search1 n8n can require a human to approve or deny a proposed AI tool invocation and can record the responder in “send and wait” interactions. [S41, official documentation]. citeturn18search33turn18search30

Airflow's newer HITL facilities move a traditional orchestrator in the same direction by allowing deferred tasks to expose review/input interactions. [S26, official release documentation]. citeturn6search24 This is a meaningful convergence: orchestrators are beginning to need concepts that business-process engines have modeled for much longer. [S26, S35–S36; synthesis]. citeturn6search24turn13search1turn11search1

Agent frameworks add a distinctive variant: the person reviews **a proposed agent action**, often a tool call. n8n makes that distinction explicit by allowing approval immediately before a selected AI tool executes. [S41, official documentation]. citeturn18search33 LangGraph's HITL documentation similarly presents a pending action to a user and resumes after a decision. [S42, official documentation]. citeturn14search4 AutoGen's `UserProxyAgent` is modeled as another participant in a team: control passes to the application/user and returns after feedback. [S44, official documentation]. citeturn14search2 CrewAI exposes human feedback both at task execution and Flow level. [S43, official docs]. citeturn14search25turn14search37

That suggests a useful decomposition for a new vocabulary:

**`HumanInteraction`** should have separate properties for the requested `Input`, the `Decision` made, the `Agent/Person` who acted, their `Role`, an `EligibilityRule`, and the `Action` whose execution is being authorized. `Approval` should be a specialization of `Decision`, while `Review` should be allowed to produce more than approve/deny—for example revisions, comments or a request for clarification. This is a design inference from BPMN/Camunda, GitHub, n8n and agent-framework semantics. [S34–S36, S41–S44; synthesis]. citeturn10search1turn11search1turn18search33turn14search4turn14search2

Scientific DSLs are conspicuous by comparison: no native assignee/reviewer/human-task semantics were located in CWL, WDL, Nextflow, Snakemake or Pegasus. This is a **negative result of the reviewed specifications**, not proof that applications built around those engines cannot implement human interaction externally. [S3–S10, S15; specification review]. citeturn0search1turn1search7turn0search6turn0search7turn1search2

## Versioning, provenance, and machine-readable models

**Question three — workflow/step versions, run pinning and provenance.**

The systems use several fundamentally different notions of “version.”

**Definition versioning.** Camunda assigns a new numeric process-definition version when a changed process with the same process ID is deployed; running instances normally remain on their starting version while new instances select the newest one. It explicitly distinguishes this numeric definition version from a user-defined version tag. [S37, official documentation]. citeturn18search0turn18search4 KNIME deployments can similarly target a specific workflow version. [S12, official documentation]. citeturn2search12 Prefect has deployment-version history and records flow/deployment versions on flow runs. [S29, official docs/API]. citeturn16search1turn16search17

**Source/code pinning.** GitHub Actions naturally inherits Git revision identity, and action references can name versions/refs; scientific systems commonly combine Git commits/tags with pinned software containers/environments. [S6, S34; official docs]. citeturn0search22turn10search6 This is often stronger for reproducibility than a mutable integer called `version`, because the identity can refer to immutable content. That is a synthesis rather than a guarantee that every Git-based workflow actually uses immutable references. [S6, S34; inference]. citeturn0search22turn10search6

**Execution-code version pinning.** Airflow 3's Dag Bundle model is unusually explicit: versioned bundles let task execution use the particular DAG-code version belonging to its DagRun even if the DAG changes during execution. [S27, official documentation]. citeturn16search0 Temporal's Worker Versioning solves a related but more difficult problem for long-lived deterministic workflows: a Workflow Execution can be pinned/mapped to a Worker Deployment Version so that code upgrades do not invalidate deterministic replay. [S39, official documentation]. citeturn18search1turn18search17

These distinctions argue strongly for separating `WorkflowVersion`, `ImplementationVersion`, `DependencyVersion`, `EngineVersion`, `ContainerDigest` and `RunUsedVersion` in a portable model. A single `version` string cannot state which one is meant. [S27, S37, S39; synthesis]. citeturn16search0turn18search4turn18search17

For **run provenance**, three levels recur:

* Operational systems record engine-specific runs: Airflow `DagRun`/task instances, Prefect FlowRun/TaskRun, Temporal Event History, n8n executions, Dagster runs/events, Galaxy invocations and Pegasus submission/runtime databases. [S16, S25, S29–S31, S38–S41; official documentation]. citeturn1search4turn16search8turn16search21turn11search11turn18search2
* Provenance standards abstract these to domain-independent occurrences and data. PROV-O uses `Activity`, `Entity` and `Agent`, while ProvONE adds workflow-plan structure. [S22–S23, ontology specifications]. citeturn22search0turn3search14
* Workflow Run Crate provides a pragmatic JSON-LD package that ties a `ComputationalWorkflow` and prospective steps to runtime actions, inputs and results. [S18; P1, profile + peer-reviewed evidence]. citeturn5search4turn19search18

The clearest mappings or exports located in this review are:

| Source model / engine | Provenance interoperability evidence |
|---|---|
| **Taverna** | `wfprov` is explicitly W3C-PROV-based and `wfdesc` describes workflow structure. [S14, official vocabulary] citeturn3search2turn3search7 |
| **CWL/cwltool** | CWLProv provides the established CWL provenance path into Research Object/PROV-style provenance; Workflow Run Crate literature discusses the relationship to later interoperable run packaging. [P1, peer-reviewed provenance evidence] citeturn19search18 |
| **Nextflow** | Official `nf-prov` plugin can emit **Workflow Run RO-Crate**. [S7, official repository/plugin] citeturn19search10 |
| **Workflow Run Crate** | Designed as an interoperable workflow-run profile and explicitly discusses alignment with PROV and implementations across workflow systems. [S18; P1] citeturn5search4turn19search18 |
| **Dagster** | Community-supported OpenLineage integration exists; evidence reviewed does not make OpenLineage Dagster's native semantic run model. [S31, official integration catalogue] citeturn17search7 |
| **Pegasus** | Rich native Stampede/Kickstart provenance is documented, but I did **not** locate a current official PROV-O/WRROC mapping in the primary sources reviewed. [S16, official docs; null result] citeturn1search4 |
| **Airflow, Prefect, Argo, GitHub Actions, Camunda, Temporal, n8n** | Rich engine-specific run/log/history models are documented; no normative PROV-O/ProvONE/Workflow Run Crate mapping was located in the reviewed primary documentation. **Unknown/not located**, not “does not exist.” |
| **LangGraph, CrewAI, AutoGen** | Framework-native checkpointing/tracing exists, but no published mapping to PROV-O/ProvONE/WfRun was located in the reviewed framework documentation. [S42–S44; null result] citeturn14search8turn14search21turn14search10 |

**Question four — machine-readable schema/vocabulary/ontology and persistent identifiers.**

There is a useful hierarchy of semantic strength:

**Normative ontologies/vocabularies.** PROV-O is a W3C OWL2 Recommendation at `http://www.w3.org/ns/prov#`. [S22, normative standard]. citeturn22search0turn22search8 ProvONE extends PROV with workflow-specific concepts. [S23, ontology]. citeturn3search14 EDAM publishes stable ontology identifiers such as `http://edamontology.org/operation_...`. [S21, ontology]. citeturn4search2 Historical Taverna/Wf4Ever work published wfdesc/wfprov as RDF vocabularies. [S14, ontology documentation]. citeturn3search2 P-Plan extends PROV-O to represent plans and their relation to executions and is therefore especially pertinent to a new generic process vocabulary. [S24, ontology specification]. citeturn22search6

**JSON-LD/profile vocabularies.** Workflow RO-Crate uses the persistent identifier `https://w3id.org/workflowhub/workflow-ro-crate/1.1`; Workflow Run Crate 0.6 uses profile IDs such as `https://w3id.org/ro/wfrun/provenance/0.6` and terms under the workflow-run context/vocabulary. [S17–S18, profile specifications]. citeturn5search0turn5search4 Bioschemas uses schema.org-compatible terms and the canonical `ComputationalWorkflow` type. [S20, profile]. citeturn4search7 These profiles are particularly attractive when JSON-LD compatibility and Web discoverability matter more than OWL-level axiomatization. [S17–S20; synthesis]. citeturn5search0turn5search4turn4search1

**Machine-readable executable schemas without ontology semantics.** BPMN's XSD/CMOF, Pegasus workflow schema, Kubernetes/Argo CRDs, MCP's TypeScript/JSON Schema, ACP's protocol schema and ordinary OpenAPI/Pydantic APIs all provide strong structural validation. [S15, S32, S35, S46–S47; primary schemas/specifications]. citeturn1search2turn16search7turn13search0turn15search16turn15search3 They should not automatically be called “ontologies”: structural validation and globally reusable semantic identity are different capabilities.

A notable 2026 development is MCP's move to full JSON Schema 2020-12 for tool inputs and outputs, including composition, conditionals and references. [S46, dated specification/release]. citeturn15search0 This makes MCP an excellent candidate for reusing **data-contract mechanics** in an agent-aware process model, but its schema describes tool invocation rather than general workflow provenance, review, subprocess decomposition or authorship. [S46, normative scope; inference]. citeturn15search13turn15search4

For licences, an important negative finding is that **semantic-resource licensing is less uniformly advertised than identifiers**. Workflow Run Crate 0.6 explicitly states Apache-2.0. [S18, profile specification]. citeturn5search4 Bioschemas publishes reuse terms through its site/profile documentation. [S20, official site]. citeturn4search9 W3C PROV is governed by W3C publication terms, while OMG BPMN normative artifacts are distributed under OMG's specification terms rather than under a conventional open-source code licence. [S22, S35, official standards bodies]. citeturn22search0turn13search0 For EDAM, ProvONE, wfdesc/wfprov and several operational schemas, I did not extract a sufficiently explicit current licence statement from the primary artifact inspected to state one here without qualification; reuse projects should verify each repository's current `LICENSE` rather than infer a licence from public availability.

## Terminology, agent frameworks, and usability evidence

**Question five — recurring terms that agree and terms that collide.**

The following table is the most important warning against creating a vocabulary by simply copying familiar field names.

| Term | Meanings that recur | Important collisions |
|---|---|---|
| **workflow** | A reusable specification coordinating multiple pieces of work. | CWL workflow is a typed `Process`; Airflow DAG is scheduling graph; GitHub workflow is repository YAML automation; Temporal Workflow is durable deterministic program; Flyte 2 says a “workflow” is simply a task calling other tasks; RO-Crate `ComputationalWorkflow` is a metadata-described computational method. [S3, S25, S33, S38, S45, S17] citeturn0search1turn16search12turn10search0turn11search5turn22search3turn5search0 |
| **task** | Executable unit smaller than a workflow. | BPMN `Task` is an atomic Activity; Airflow Task is a scheduled DAG unit; Prefect Task is an instrumented Python callable; CrewAI Task is work assigned to an agent with an expected output; Temporal's user-domain external work is called an **Activity**, while “Workflow Task” has engine-specific runtime meaning; Flyte 2 makes *everything* a Task. [S25, S28, S35, S38, S43, S45] citeturn16search12turn6search5turn20view0turn11search5turn14search29turn22search27 |
| **step** | Position/unit in a larger workflow. | Galaxy step can be input/tool/subworkflow; CWL `WorkflowStep` invokes a process; GitHub step is subordinate to a job and runs on the job's runner; Workflow Run Crate uses `HowToStep` prospectively. [S1, S3, S18, S33] citeturn0search0turn0search1turn5search4turn10search0 |
| **job** | Scheduled/executable work item. | Pegasus Job is a DAG node; GitHub Job groups steps on a runner; Snakemake “job” commonly means one instantiated rule/wildcard combination; Dagster `job` is an executable graph/asset selection. These are not equivalent abstraction levels. [S8, S15, S30, S33] citeturn0search23turn1search2turn17search0turn10search14 |
| **activity** | Something that occurs in time. | PROV `Activity` is deliberately generic; BPMN `Activity` is a metaclass for task/subprocess behavior; Temporal **Activity** specifically means nondeterministic/side-effecting work called from a Workflow. [S22, S35, S38] citeturn22search0turn20view0turn11search5 |
| **run / execution / invocation / instance** | One occurrence of a definition. | Airflow `DagRun`, Prefect `FlowRun`, Galaxy `invocation`, Camunda `process instance`, Temporal `Workflow Execution`, GitHub `workflow run`, Flyte `run`, RO-Crate `CreateAction`. A neutral vocabulary should treat these as mappable specializations of an `Execution`, not as lexical synonyms in source data. [S18, S25, S29, S37–S40, S45] citeturn5search4turn16search8turn16search21turn18search8turn11search11turn18search2turn22search35 |
| **artifact** | Durable object associated with execution. | Argo artifact is data/file transferred via object storage; GitHub artifact is a run-upload/download bundle; Prefect Artifact is a user-facing Markdown/table/link/progress object; Dagster usually calls durable data products **assets**. [S30, S32–S33; Prefect official docs] citeturn16search13turn6search12turn17search9 |
| **asset** | Durable data/resource of interest. | Dagster makes asset identity the primary modeling abstraction; Airflow increasingly uses asset/dataset scheduling terminology, whereas many scientific systems call the same physical thing a dataset/file. The word should not be hard-wired to “task output.” [S30, S25; synthesis] citeturn17search9turn16search12 |
| **parameter / input** | Value supplied to something. | CWL/WDL input is a typed port/declaration; Airflow Param is runtime configuration validated by JSON Schema; GitHub action input is action metadata; MCP tool `inputSchema` defines a JSON request contract. [S4, S10, S25, S33, S46] citeturn0search5turn1search9turn6search16turn10search22turn15search13 |
| **version** | Identity of a revised definition/implementation. | Camunda numeric process-definition version, Git commit/tag/SHA, Airflow Dag version/bundle version, Prefect flow/deployment version and Temporal Worker Deployment Version are materially different identities. [S27, S29, S34, S37, S39] citeturn16search0turn16search17turn10search6turn18search4turn18search1 |
| **agent** | An actor with some causal/responsibility role. | PROV Agent may be person/software/organization; AutoGen/CrewAI agent is an autonomous LLM-driven participant; MCP uses client/server/tool terminology rather than making “agent” its fundamental semantic class. [S22, S43–S44, S46] citeturn22search0turn14search6turn14search17turn15search4 |

The safest strategy is therefore to use a deliberately neutral upper layer—`Plan`, `Step`, `Execution`, `DataEntity`, `Agent`, `Role`, `InputBinding`, `OutputBinding`, `Dependency`, `Decision`, `VersionIdentifier`—and attach source-system terms through mappings such as `exactMatch`, `closeMatch` or explicit adapter classes. Treating every source `task` as an exact semantic equivalent would lose information. [S22–S24, semantic-model evidence; synthesis]. citeturn22search0turn3search14turn22search6

**Question six — newer AI-agent workflow frameworks.**

LangGraph is closest to a durable state-machine workflow system. Its key abstraction is shared graph **state**, updated by nodes and persisted through checkpointers; subgraphs compose graphs; `interrupt()` creates durable HITL suspension; and stores add memory that can live beyond one invocation. [S42, official documentation]. citeturn14search8turn14search20turn14search0 The significant difference from CWL/WDL is that the “thing passed between steps” is often a changing state object rather than values flowing exclusively through named output-to-input ports. [S42 versus S3–S4; comparative inference]. citeturn14search28turn0search1

CrewAI exposes two levels: `Crew` organizes `Agent`s and `Task`s, while `Flow` adds explicit event-driven workflow control and state. `TaskOutput` can be raw text, JSON or Pydantic data; memory is available across crew/flow execution; human feedback can be requested explicitly. [S43, official docs]. citeturn14search17turn14search29turn14search13turn14search37 Its semantics are therefore more role/task oriented than LangGraph's state-graph semantics. [S42–S43; comparative inference]. citeturn14search28turn14search29

AutoGen centers on Agents, Teams and messages/events. Tool calls and results are part of the agent message stream; `UserProxyAgent` makes a human into an explicit participant; team strategies decide who speaks next. [S44, official docs]. citeturn14search10turn14search2turn14search14 This resembles an interaction protocol more than a conventional dataflow DAG.

MCP and ACP should be treated separately from those frameworks. **MCP standardizes the boundary between an AI application and context/tool providers**, including typed tools, resources, prompts, authorization, elicitation and the tasks extension. [S46, normative protocol]. citeturn15search4turn15search13turn15search11 **ACP standardizes the boundary between a coding agent and its interactive client/editor**, with sessions, prompt lifecycle, tool calls, plans and elicitation. [S47, official protocol]. citeturn15search2turn15search15 Neither standard defines a general ontology saying that an agentic workflow consists of particular kinds of plan/step/review/memory relationships.

That last gap is substantive. None of LangGraph, CrewAI or AutoGen was found to publish an RDF/OWL/SHACL process ontology; MCP and ACP publish machine-readable schemas but these schemas describe protocol messages. [S42–S47, primary-source review; null result]. citeturn14search12turn14search21turn14search18turn15search16turn15search3

For an agent-aware vocabulary, the concepts that appear worth adding beyond classical workflow models are consequently:

`AgentInvocation`, `ModelInvocation`, `ToolCall`, `ToolResult`, `Message`, `StateSnapshot`, `MemoryRead`, `MemoryWrite`, `Interrupt`, `HumanDecision`, and perhaps `Delegation/Handoff`. This is a synthesis from the frameworks rather than an existing standard term set. [S42–S47; synthesis]. citeturn14search8turn14search10turn15search13turn15search2

`Memory` deserves special care. LangGraph distinguishes thread/checkpoint state from long-term stores; CrewAI automatically recalls/stores facts in its memory subsystem; AutoGen's model context is largely message-context state. These should not all map directly to PROV `Entity` called “memory.” A better ontology would model **the stored entity** separately from a **memory operation** that reads or writes it. [S42–S44; comparative inference]. citeturn14search8turn14search13turn14search10

**Question seven — what domain experts find easiest to understand.**

The strongest evidence is in business-process-model comprehension, not in cross-tool workflow comparisons. Figl's peer-reviewed synthesis examined **40 empirical articles measuring objective process-model comprehension and seven measuring subjective comprehension/preferences**, demonstrating that the field has a substantial empirical base but also that comprehension is affected by many interacting factors. [P2, peer-reviewed literature review]. citeturn21search0

Mendling and colleagues' empirical work similarly finds that both properties of the model and properties of the reader affect comprehension; therefore the idea that a notation is inherently “easy” independently of model size and user experience is not supported. [P3, peer-reviewed empirical evidence]. citeturn21search1 Later BPMN work finds layout and scrolling relevant because technical and non-technical stakeholders must read and validate process diagrams. [P4, peer-reviewed empirical study]. citeturn21search4 Research on hierarchy further indicates that hiding task-irrelevant information in subprocesses can benefit comprehension, with effects varying with expertise. [P5, empirical research]. citeturn20search13

Scientific-workflow literature gives much weaker comparative evidence. Galaxy is explicitly designed around accessible graphical analysis/workflow construction, and its current platform literature emphasizes a graphical workflow editor and reproducibility for researchers. [P6, peer-reviewed Galaxy platform paper]. citeturn21search18 Scientific-workflow research has also argued that abstractions/motifs are useful because detailed real-world workflows become difficult to understand. [P7, peer-reviewed workflow study]. citeturn21search15 But neither of these establishes that Galaxy's model is objectively easier than KNIME, CWL, Nextflow or BPMN for the same domain experts.

The defensible conclusion is therefore:

**There is no evidence-supported total ranking of the systems in this review by domain-expert understandability.** What *is* supported is that visual presentation, familiar domain terminology, manageable graph size, meaningful decomposition/subworkflows, hiding irrelevant detail, and the user's existing expertise matter. [P2–P5, empirical evidence]. citeturn21search0turn21search1turn21search4turn20search13

For vocabulary design, that argues for **progressive disclosure**: retain a small domain-readable conceptual layer (`process → step → input/output → person → decision`) while keeping execution-engine details, provenance relations and technical implementation versions in additional layers. This is a design inference from the usability evidence, not a finding that any one ontology already implements the ideal. [P2–P5; synthesis]. citeturn21search0turn21search4

## Open problems and design implications

The first open problem is **prospective/retrospective alignment**. PROV-O is deliberately generic about what an Activity did, while executable languages know much more about the intended step. ProvONE, P-Plan and Workflow Run Crate address this gap in different ways. A new vocabulary should make the relation from `StepDefinition` to `StepExecution` explicit rather than attempting to infer it from labels. [S18, S22–S24; standards evidence]. citeturn5search4turn22search0turn3search14turn22search6

The second is **data typing versus semantic typing**. JSON Schema/CWL/WDL can say that an input is “array of records/files”; EDAM can say that it is, for example, a particular biological data concept or format. These statements are complementary. A reusable process ontology should permit a structural `datatype/schema` and a semantic `domainType` simultaneously. [S4, S10, S21, S46; standards evidence]. citeturn0search5turn1search9turn4search2turn15search13

The third is **cardinality versus execution multiplicity**. A collection-valued port, a scatter/matrix, a BPMN multi-instance task and a dynamically mapped task are not the same property. A robust vocabulary needs separate concepts for value cardinality and invocation multiplicity. [S4, S10, S33, S35; specifications]. citeturn0search5turn1search3turn10search4turn20view0

The fourth is **human responsibility and authorization**. PROV can say that an agent was associated with an activity, but retrospective responsibility is not the same as prospective authorization. BPMN/Camunda, GitHub environment reviewers and n8n tool approval all provide evidence that `eligibleToPerform`, `assignedTo`, `performedBy`, `reviewedBy` and `authorizedBy` should be distinct relations. [S22, S34–S36, S41; specifications/docs; synthesis]. citeturn22search8turn10search1turn11search1turn18search33

The fifth is **version identity**. A workflow has at least a conceptual revision, source revision, executable/code revision, dependencies, environment/container revision and potentially deployed engine version. Run reproducibility requires recording the identifiers actually selected, not merely the “latest version” visible today. Airflow's bundle pinning, Temporal Worker Versioning, Camunda definition versions and WorkflowHub DOI/freeze mechanisms demonstrate different pieces of this requirement. [S19, S27, S37, S39; primary evidence]. citeturn5search3turn16search0turn18search0turn18search17

The sixth is **agent decision provenance**. Existing workflow provenance can record that a tool executed, but an agent run may also need the model/version, prompt/context, proposed tool call, human approval, actual call, response, memory retrieval and subsequent decision. MCP standardizes the typed call boundary, LangGraph standardizes useful runtime machinery, and Workflow Run Crate/PROV offer provenance primitives, but no reviewed standard combines all of these into one accepted semantic model. [S18, S22, S42, S46; null/synthesis]. citeturn5search4turn22search0turn14search8turn15search13

The seventh is **evidence-based conceptual simplicity**. Semantic precision tends to increase model complexity. BPMN's empirical literature shows that complexity, visual arrangement and hierarchy affect human comprehension. A new vocabulary should therefore distinguish a normative semantic core from optional technical modules rather than making every engine-specific distinction mandatory for every user. [P2–P5; empirical evidence and design inference]. citeturn21search0turn21search1turn21search4turn20search13

Taken together, the strongest reusable architecture is:

**Core prospective layer:** `Plan/Workflow`, `Step`, `Subworkflow`, `Dependency`, `Input`, `Output`, `Parameter`, `DataEntity`.

**Human layer:** `HumanTask`, `Role`, `Eligibility`, `Assignment`, `Review`, `Decision`, `Approval`, `HumanInput`, `Authorization`.

**Execution/provenance layer:** `Execution`, `StepExecution`, `used`, `generated`, `Agent`, timestamps, status and causal links aligned closely with PROV-O and preferably exportable as Workflow Run Crate. [S18, S22; standards evidence]. citeturn5search4turn22search0

**Version layer:** distinct identities for plan revision, executable implementation, dependencies/environment and the versions actually used by an execution.

**Agent extension:** `AgentInvocation`, `ModelInvocation`, `ToolCall`, `ToolResult`, `Message`, `StateSnapshot`, `MemoryOperation`, `Interrupt/Handoff`; tool argument schemas can reuse JSON Schema/MCP conventions. [S42–S47; framework/protocol evidence]. citeturn14search10turn15search13turn15search2

**Domain annotation layer:** Bioschemas/schema.org for discoverability and EDAM or equivalent domain ontologies for operation/data/format semantics. [S20–S21, semantic profiles]. citeturn4search1turn4search2

This layered design avoids two traps visible across the surveyed ecosystem: pretending that every workflow engine has the same notion of a task, and inventing a completely new provenance/metadata stack despite mature existing standards.

## Bibliography and BibTeX

**Primary specifications, documentation, repositories and profiles**

**[S1] [Official documentation]** Galaxy Training Network. *Galaxy Workflow Editor*. Galaxy Training Materials, current documentation, accessed 2026-10-27. URL: `https://training.galaxyproject.org/training-material/topics/galaxy-interface/tutorials/workflow-editor/tutorial.html`. citeturn0search0

**[S2] [Official release documentation]** Galaxy Project. *Galaxy release documentation: conditional workflow step skipping and optional outputs*. Galaxy Project, 2023-era feature documentation, accessed 2026-10-27. citeturn0search16

**[S3] [Official language guide/specification]** Common Workflow Language Project. *Workflows — Common Workflow Language User Guide*. CommonWL.org, current documentation, accessed 2026-10-27. URL: `https://www.commonwl.org/user_guide/topics/workflows.html`. citeturn0search1

**[S4] [Official language guide]** Common Workflow Language Project. *Input Parameters / Types — Common Workflow Language User Guide*. CommonWL.org, current documentation, accessed 2026-10-27. URL: `https://www.commonwl.org/user_guide/`. citeturn0search5turn0search33

**[S5] [Official language documentation]** Seqera / Nextflow Project. *Nextflow migration/static typing documentation*. Nextflow Documentation, current 2026 documentation, accessed 2026-10-27. URL: `https://www.nextflow.io/docs/latest/`. citeturn0search6

**[S6] [Official documentation]** Nextflow Project. *Sharing and reproducibility of Nextflow pipelines*. Nextflow Documentation, accessed 2026-10-27. URL: `https://www.nextflow.io/docs/latest/`. citeturn0search22

**[S7] [Official repository]** Nextflow Project. *nf-prov: Nextflow provenance plugin*. GitHub, current release information, accessed 2026-10-27. URL: `https://github.com/nextflow-io/nf-prov`. citeturn19search10

**[S8] [Official documentation]** Snakemake Project. *Snakefiles and Rules*. Snakemake Documentation, current stable documentation, accessed 2026-10-27. URL: `https://snakemake.readthedocs.io/en/stable/snakefiles/rules.html`. citeturn0search7turn0search23turn0search27

**[S9] [Official documentation]** Snakemake Project. *Provenance / summary functionality*. Snakemake Documentation, accessed 2026-10-27. URL: `https://snakemake.readthedocs.io/`. citeturn0search31

**[S10] [Official specification/documentation]** OpenWDL Community. *Workflow Description Language documentation, including tasks, workflows, variables and scatter/gather*. OpenWDL, accessed 2026-10-27. URL: `https://docs.openwdl.org/`. citeturn1search7turn1search9turn1search3

**[S11] [Official documentation]** KNIME AG. *KNIME Analytics Platform workflow and component documentation*. KNIME Documentation, accessed 2026-10-27. URL: `https://docs.knime.com/`. citeturn2search0turn2search3turn2search5

**[S12] [Official documentation]** KNIME AG. *Business Hub workflow validation, approval and deployment versioning*. KNIME Documentation, accessed 2026-10-27. URL: `https://docs.knime.com/`. citeturn2search1turn2search12

**[S13] [Official API/model documentation]** Apache Taverna Project. *SCUFL2 API: WorkflowBundle and revision model*. Apache Taverna documentation/Javadocs, accessed 2026-10-27. URL: `https://taverna.incubator.apache.org/`. citeturn3search11turn3search13

**[S14] [Official vocabulary documentation]** Wf4Ever / Research Object community. *wfdesc and wfprov workflow/provenance vocabularies*. Research Object / Wf4Ever, accessed 2026-10-27. URL: `https://www.researchobject.org/`. citeturn3search2turn3search7

**[S15] [Official schema/documentation]** Pegasus Project / USC Information Sciences Institute. *Pegasus Abstract Workflow and Workflow Schema*. Pegasus Documentation, accessed 2026-10-27. URL: `https://pegasus.isi.edu/documentation/`. citeturn1search6turn1search2

**[S16] [Official documentation]** Pegasus Project / USC Information Sciences Institute. *Pegasus Submit Directory and runtime provenance*. Pegasus Documentation, accessed 2026-10-27. URL: `https://pegasus.isi.edu/documentation/`. citeturn1search4

**[S17] [Profile specification]** Research Object / WorkflowHub community. *Workflow RO-Crate 1.1*. ResearchObject.org, 2026-current profile, accessed 2026-10-27. URL: `https://www.researchobject.org/workflow-ro-crate/`. Persistent ID: `https://w3id.org/workflowhub/workflow-ro-crate/1.1`. citeturn5search0

**[S18] [Profile specification]** Research Object community. *Workflow Run RO-Crate — Provenance Run Crate 0.6*. ResearchObject.org, current profile, accessed 2026-10-27. URL: `https://www.researchobject.org/workflow-run-crate/`. Persistent ID: `https://w3id.org/ro/wfrun/provenance/0.6`. Licence: Apache-2.0. citeturn5search4

**[S19] [Official service documentation]** WorkflowHub Project. *WorkflowHub workflow registration, versions, DOI/citation and GA4GH TRS documentation*. WorkflowHub, accessed 2026-10-27. URL: `https://www.workflowhub.eu/`. citeturn5search2turn5search3turn5search11

**[S20] [Profile specification]** Bioschemas Community. *ComputationalWorkflow Profile 1.0-RELEASE*. Bioschemas, 2021-03-09; later draft revisions also reviewed; accessed 2026-10-27. URL: `https://bioschemas.org/profiles/ComputationalWorkflow/1.0-RELEASE`. Canonical type: `https://bioschemas.org/ComputationalWorkflow`. citeturn4search1turn4search7turn4search9

**[S21] [Ontology]** EDAM Ontology Project. *EDAM — ontology of bioinformatics operations, data, formats and topics*. EDAM, current ontology, accessed 2026-10-27. URL: `https://edamontology.org/`. Persistent term namespace: `http://edamontology.org/`. citeturn4search2turn4search4

**[S22] [W3C Recommendation]** Lebo, Timothy; Sahoo, Satya; McGuinness, Deborah, et al. *PROV-O: The PROV Ontology*. W3C Recommendation, 2013-04-30. URL: `https://www.w3.org/TR/prov-o/`. Namespace: `http://www.w3.org/ns/prov#`. Accessed 2026-10-27. citeturn22search0turn22search8

**[S23] [Ontology]** DataONE Provenance Working Group. *ProvONE: A PROV Extension Data Model for Scientific Workflow Provenance*. DataONE / official ontology repository, accessed 2026-10-27. citeturn3search14turn3search3

**[S24] [Ontology]** Garijo, Daniel; Gil, Yolanda. *P-Plan: The Ontology for Provenance and Plans*. OPMW/LinkedData vocabulary publication, 2012–2013, accessed 2026-10-27. URL: `https://www.opmw.org/model/p-plan10112012/`. citeturn22search6turn22search4

**[S25] [Official documentation]** Apache Software Foundation. *Dags — Apache Airflow 3.3.2 Documentation*, plus XCom/Params core documentation. Apache Airflow, 2026-current documentation, accessed 2026-10-27. URL: `https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dags.html`. citeturn16search12turn6search0turn6search16

**[S26] [Official documentation/release evidence]** Apache Software Foundation. *Human-in-the-loop task functionality*. Apache Airflow documentation/release notes, current 3.x series, accessed 2026-10-27. citeturn6search24

**[S27] [Official documentation]** Apache Software Foundation. *Dag Bundles*. Apache Airflow 3.3.2 Documentation, accessed 2026-10-27. URL: `https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/dag-bundles.html`. citeturn16search0turn16search8

**[S28] [Official documentation]** Prefect Technologies. *Flows and human-in-the-loop / pause-and-resume documentation*. Prefect 3 Documentation, accessed 2026-10-27. URL: `https://docs.prefect.io/v3/`. citeturn6search5turn6search1turn6search17

**[S29] [Official documentation/API]** Prefect Technologies. *How to version deployments* and *Create Flow Run From Deployment*. Prefect 3 Documentation, accessed 2026-10-27. URL: `https://docs.prefect.io/v3/how-to-guides/deployments/versioning`. citeturn16search1turn16search17

**[S30] [Official API/documentation]** Dagster Labs. *Types, Dynamic Mapping & Collect, and Assets*. Dagster Documentation, current 2026 documentation, accessed 2026-10-27. URL: `https://docs.dagster.io/api/dagster/types`. citeturn17search0turn17search3turn17search9

**[S31] [Official integration catalogue]** Dagster Labs. *Dagster & OpenLineage — community-supported integration*. Dagster Documentation, accessed 2026-10-27. URL: `https://docs.dagster.io/`. citeturn17search7

**[S32] [Official documentation/schema reference]** Argo Project. *Workflow Templates, artifacts, suspend templates and Field Reference*. Argo Workflows Documentation, accessed 2026-10-27. URL: `https://argo-workflows.readthedocs.io/en/latest/`. citeturn6search3turn6search12turn6search18turn16search7

**[S33] [Official documentation]** GitHub. *Workflow syntax for GitHub Actions; Jobs; Action metadata; Job outputs and matrices*. GitHub Docs, accessed 2026-10-27. URL: `https://docs.github.com/actions`. citeturn10search0turn10search14turn10search22turn10search4

**[S34] [Official documentation]** GitHub. *Required reviewers, reviewing deployments and action version references*. GitHub Docs, accessed 2026-10-27. URL: `https://docs.github.com/actions`. citeturn10search1turn10search5turn10search6turn10search11

**[S35] [Normative specification]** Object Management Group. *Business Process Model and Notation (BPMN), Version 2.0.2*. OMG, January 2014 adoption/publication family. URL: `https://www.omg.org/spec/BPMN/2.0.2/PDF`. Accessed 2026-10-27. citeturn13search0turn20view0turn20view1

**[S36] [Official documentation]** Camunda Services GmbH. *User Tasks, lifecycle listeners and authorization*. Camunda 8 Docs, current documentation, accessed 2026-10-27. URL: `https://docs.camunda.io/`. citeturn11search1turn11search10turn11search20

**[S37] [Official documentation]** Camunda Services GmbH. *Versioning process definitions* and *Camunda glossary: process definition version*. Camunda 8 Docs, accessed 2026-10-27. URL: `https://docs.camunda.io/docs/components/best-practices/operations/versioning-process-definitions/`. citeturn18search0turn18search4

**[S38] [Official documentation]** Temporal Technologies. *Workflows, Activities, Signals/Updates and Event History*. Temporal Documentation, accessed 2026-10-27. URL: `https://docs.temporal.io/`. citeturn11search5turn11search2turn11search11

**[S39] [Official documentation]** Temporal Technologies. *Worker Versioning* and *Safely deploying changes to Workflow code*. Temporal Documentation, accessed 2026-10-27. URL: `https://docs.temporal.io/production-deployment/worker-deployments/worker-versioning`. citeturn18search1turn18search17turn18search28

**[S40] [Official documentation]** n8n GmbH. *Work with data* and *Execute Sub-workflow*. n8n Documentation, updated 2026-10-12/current, accessed 2026-10-27. URL: `https://docs.n8n.io/build/work-with-data/`. citeturn18search14turn18search22

**[S41] [Official documentation/API]** n8n GmbH. *Human-in-the-loop for tools; approvals; workflow history and project roles*. n8n Documentation, updated 2026-10-12/current, accessed 2026-10-27. URL: `https://docs.n8n.io/build/integrate-ai/ai-examples/human-in-the-loop-for-tools/`. citeturn18search33turn18search30turn18search10turn18search11

**[S42] [Official documentation]** LangChain. *LangGraph: Interrupts, Persistence, Subgraphs, Thinking in LangGraph*. LangChain Docs, current 2026 documentation, accessed 2026-10-27. URL: `https://docs.langchain.com/oss/python/langgraph/`. citeturn14search0turn14search8turn14search20turn14search28

**[S43] [Official documentation]** CrewAI. *Flows, Tasks, Memory, Human Feedback and Tracing*. CrewAI Documentation, current 2026 documentation, accessed 2026-10-27. URL: `https://docs.crewai.com/`. citeturn14search1turn14search29turn14search13turn14search37turn14search21

**[S44] [Official documentation]** Microsoft. *AutoGen AgentChat: Agents, Teams, Tools and Human-in-the-Loop*. AutoGen Documentation, current stable documentation, accessed 2026-10-27. URL: `https://microsoft.github.io/autogen/stable/`. citeturn14search2turn14search6turn14search10turn14search14

**[S45] [Official documentation]** Flyte Project. *Flyte 2 Tasks and Workflows; Core Concepts; Run Context*. Flyte OSS Docs, current 2026 documentation, accessed 2026-10-27. URL: `https://docs.flyte.org/`. citeturn22search3turn22search35turn22search15

**[S46] [Normative protocol specification]** Model Context Protocol maintainers. *Model Context Protocol Specification, 2026-07-28*. ModelContextProtocol.io, 2026-07-28. URL: `https://modelcontextprotocol.io/specification/2026-07-28`. Accessed 2026-10-27. citeturn15search4turn15search13turn15search11turn15search16turn15search17

**[S47] [Official protocol specification]** Agent Client Protocol project. *Agent Client Protocol v1 Overview and Schema; ACP v2 Draft announcement*. AgentClientProtocol.com, v2 draft announced 2026-07-20; accessed 2026-10-27. URLs: `https://agentclientprotocol.com/protocol/v1/overview`, `https://agentclientprotocol.com/protocol/v1/schema`. citeturn15search2turn15search3turn15search21

**Peer-reviewed and research evidence**

**[P1] [Peer-reviewed/provenance research]** Leo, Simone, et al. *Recording provenance of workflow runs with RO-Crate*. 2024 publication/preprint record; arXiv:2312.07852. URL: `https://arxiv.org/abs/2312.07852`. Accessed 2026-10-27. The work describes Workflow Run RO-Crate, alignment with W3C PROV and implementations in multiple workflow systems. citeturn19search18turn19search3

**[P2] [Peer-reviewed literature review]** Figl, Kathrin. *Comprehension of Procedural Visual Business Process Models: A Literature Review*. *Business & Information Systems Engineering*, 59, 41–67, 2017. DOI: `10.1007/s12599-016-0460-2`. Accessed 2026-10-27. citeturn21search0

**[P3] [Peer-reviewed empirical study]** Mendling, Jan, et al. *Factors of process model comprehension—Findings from a series of experiments*. *Decision Support Systems*, 2012. Publisher URL: `https://www.sciencedirect.com/science/article/abs/pii/S0167923612000085`. Accessed 2026-10-27. citeturn21search1

**[P4] [Peer-reviewed empirical study]** Lübke, Daniel, et al. *Influence of diagram layout and scrolling on understandability of BPMN processes*. *Information Systems and e-Business Management*, 2021/2022 publication family. URL: `https://link.springer.com/article/10.1007/s10799-021-00327-7`. Accessed 2026-10-27. citeturn21search4

**[P5] [Empirical research]** *How Novices and Experts Understand Hierarchy in Business Process Modeling*. 2023. Research record reviewed 2026-10-27. citeturn20search13

**[P6] [Peer-reviewed platform paper]** Hiltemann, Saskia, et al. *The Galaxy platform for accessible, reproducible, and collaborative data analyses: 2024 update*. 2024. Publication record accessed 2026-10-27. citeturn21search18

**[P7] [Peer-reviewed scientific-workflow study]** Garijo, Daniel, et al. *Common Motifs in Scientific Workflows: An Empirical Analysis*. IEEE eScience, 2012. Publication record accessed 2026-10-27. citeturn21search15

**BibTeX**

```bibtex
@misc{galaxy_workflow_editor,
  author       = {{Galaxy Training Network}},
  title        = {Galaxy Workflow Editor},
  howpublished = {Galaxy Training Materials},
  url          = {https://training.galaxyproject.org/training-material/topics/galaxy-interface/tutorials/workflow-editor/tutorial.html},
  note         = {Accessed 2026-10-27}
}

@misc{galaxy_optional_outputs,
  author       = {{Galaxy Project}},
  title        = {Galaxy workflow conditional skipping and optional outputs},
  howpublished = {Galaxy release documentation},
  year         = {2023},
  note         = {Accessed 2026-10-27}
}

@misc{cwl_workflows,
  author       = {{Common Workflow Language Project}},
  title        = {Workflows -- Common Workflow Language User Guide},
  url          = {https://www.commonwl.org/user_guide/topics/workflows.html},
  note         = {Accessed 2026-10-27}
}

@misc{cwl_inputs,
  author       = {{Common Workflow Language Project}},
  title        = {Input Parameters and Types -- Common Workflow Language User Guide},
  url          = {https://www.commonwl.org/user_guide/},
  note         = {Accessed 2026-10-27}
}

@misc{nextflow_types,
  author       = {{Nextflow Project}},
  title        = {Nextflow Documentation: Static Types and Typed Workflows},
  url          = {https://www.nextflow.io/docs/latest/},
  note         = {Accessed 2026-10-27}
}

@misc{nextflow_sharing,
  author       = {{Nextflow Project}},
  title        = {Nextflow Pipeline Sharing and Reproducibility},
  url          = {https://www.nextflow.io/docs/latest/},
  note         = {Accessed 2026-10-27}
}

@misc{nextflow_nfprov,
  author       = {{Nextflow Project}},
  title        = {nf-prov: Nextflow Provenance Plugin},
  url          = {https://github.com/nextflow-io/nf-prov},
  note         = {Accessed 2026-10-27}
}

@misc{snakemake_rules,
  author       = {{Snakemake Project}},
  title        = {Snakefiles and Rules},
  url          = {https://snakemake.readthedocs.io/en/stable/snakefiles/rules.html},
  note         = {Accessed 2026-10-27}
}

@misc{snakemake_provenance,
  author       = {{Snakemake Project}},
  title        = {Snakemake Documentation: Workflow Provenance and Summary},
  url          = {https://snakemake.readthedocs.io/},
  note         = {Accessed 2026-10-27}
}

@misc{openwdl,
  author       = {{OpenWDL Community}},
  title        = {Workflow Description Language Documentation},
  url          = {https://docs.openwdl.org/},
  note         = {Accessed 2026-10-27}
}

@misc{knime_workflows,
  author       = {{KNIME AG}},
  title        = {KNIME Analytics Platform Workflow and Component Documentation},
  url          = {https://docs.knime.com/},
  note         = {Accessed 2026-10-27}
}

@misc{knime_hub_review,
  author       = {{KNIME AG}},
  title        = {KNIME Business Hub Validation, Approval and Workflow Versioning},
  url          = {https://docs.knime.com/},
  note         = {Accessed 2026-10-27}
}

@misc{taverna_scufl2,
  author       = {{Apache Taverna Project}},
  title        = {SCUFL2 Workflow Model and API},
  url          = {https://taverna.incubator.apache.org/},
  note         = {Accessed 2026-10-27}
}

@misc{wf4ever_vocab,
  author       = {{Wf4Ever and Research Object Community}},
  title        = {wfdesc and wfprov Workflow Vocabularies},
  url          = {https://www.researchobject.org/},
  note         = {Accessed 2026-10-27}
}

@misc{pegasus_schema,
  author       = {{Pegasus Project}},
  title        = {Pegasus Abstract Workflow and Workflow Schema},
  publisher    = {USC Information Sciences Institute},
  url          = {https://pegasus.isi.edu/documentation/},
  note         = {Accessed 2026-10-27}
}

@misc{pegasus_provenance,
  author       = {{Pegasus Project}},
  title        = {Pegasus Submit Directory and Runtime Provenance},
  publisher    = {USC Information Sciences Institute},
  url          = {https://pegasus.isi.edu/documentation/},
  note         = {Accessed 2026-10-27}
}

@misc{workflow_ro_crate,
  author       = {{Research Object and WorkflowHub Community}},
  title        = {Workflow RO-Crate 1.1},
  url          = {https://www.researchobject.org/workflow-ro-crate/},
  note         = {Persistent identifier: https://w3id.org/workflowhub/workflow-ro-crate/1.1; accessed 2026-10-27}
}

@misc{workflow_run_crate,
  author       = {{Research Object Community}},
  title        = {Workflow Run RO-Crate: Provenance Run Crate 0.6},
  url          = {https://www.researchobject.org/workflow-run-crate/},
  note         = {Persistent identifier: https://w3id.org/ro/wfrun/provenance/0.6; Apache-2.0; accessed 2026-10-27}
}

@misc{workflowhub,
  author       = {{WorkflowHub Project}},
  title        = {WorkflowHub Documentation},
  url          = {https://www.workflowhub.eu/},
  note         = {Accessed 2026-10-27}
}

@misc{bioschemas_computationalworkflow,
  author       = {{Bioschemas Community}},
  title        = {ComputationalWorkflow Profile 1.0-RELEASE},
  year         = {2021},
  month        = mar,
  url          = {https://bioschemas.org/profiles/ComputationalWorkflow/1.0-RELEASE},
  note         = {Accessed 2026-10-27}
}

@misc{edam,
  author       = {{EDAM Ontology Project}},
  title        = {EDAM: Ontology of Bioinformatics Operations, Data, Formats and Topics},
  url          = {https://edamontology.org/},
  note         = {Accessed 2026-10-27}
}

@techreport{prov_o,
  author       = {Lebo, Timothy and Sahoo, Satya and McGuinness, Deborah and others},
  title        = {PROV-O: The PROV Ontology},
  institution  = {World Wide Web Consortium},
  type         = {W3C Recommendation},
  year         = {2013},
  month        = apr,
  day          = {30},
  url          = {https://www.w3.org/TR/prov-o/},
  note         = {Accessed 2026-10-27}
}

@misc{provone,
  author       = {{DataONE Provenance Working Group}},
  title        = {ProvONE: A PROV Extension Data Model for Scientific Workflow Provenance},
  publisher    = {DataONE},
  note         = {Accessed 2026-10-27}
}

@misc{pplan,
  author       = {Garijo, Daniel and Gil, Yolanda},
  title        = {P-Plan: The Ontology for Provenance and Plans},
  year         = {2012},
  url          = {https://www.opmw.org/model/p-plan10112012/},
  note         = {Accessed 2026-10-27}
}

@misc{airflow_dags,
  author       = {{Apache Software Foundation}},
  title        = {Dags -- Apache Airflow 3.3.2 Documentation},
  url          = {https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dags.html},
  note         = {Accessed 2026-10-27}
}

@misc{airflow_hitl,
  author       = {{Apache Software Foundation}},
  title        = {Apache Airflow Human-in-the-Loop Task Documentation},
  url          = {https://airflow.apache.org/docs/apache-airflow/stable/},
  note         = {Accessed 2026-10-27}
}

@misc{airflow_dag_bundles,
  author       = {{Apache Software Foundation}},
  title        = {Dag Bundles -- Apache Airflow 3.3.2 Documentation},
  url          = {https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/dag-bundles.html},
  note         = {Accessed 2026-10-27}
}

@misc{prefect_hitl,
  author       = {{Prefect Technologies}},
  title        = {Prefect 3 Flows and Human-in-the-Loop Documentation},
  url          = {https://docs.prefect.io/v3/},
  note         = {Accessed 2026-10-27}
}

@misc{prefect_versions,
  author       = {{Prefect Technologies}},
  title        = {How to Version Deployments},
  url          = {https://docs.prefect.io/v3/how-to-guides/deployments/versioning},
  note         = {Accessed 2026-10-27}
}

@misc{dagster_types,
  author       = {{Dagster Labs}},
  title        = {Dagster Types, Dynamic Outputs and Assets},
  url          = {https://docs.dagster.io/api/dagster/types},
  note         = {Accessed 2026-10-27}
}

@misc{dagster_openlineage,
  author       = {{Dagster Labs}},
  title        = {Dagster and OpenLineage Integration},
  url          = {https://docs.dagster.io/},
  note         = {Community-supported integration; accessed 2026-10-27}
}

@misc{argo_workflows,
  author       = {{Argo Project}},
  title        = {Argo Workflows Documentation},
  url          = {https://argo-workflows.readthedocs.io/en/latest/},
  note         = {Accessed 2026-10-27}
}

@misc{github_actions,
  author       = {{GitHub}},
  title        = {GitHub Actions Workflow Syntax and Jobs},
  url          = {https://docs.github.com/actions},
  note         = {Accessed 2026-10-27}
}

@misc{github_actions_approval,
  author       = {{GitHub}},
  title        = {GitHub Actions Deployment Protection and Required Reviewers},
  url          = {https://docs.github.com/actions},
  note         = {Accessed 2026-10-27}
}

@techreport{bpmn202,
  author       = {{Object Management Group}},
  title        = {Business Process Model and Notation (BPMN), Version 2.0.2},
  institution  = {Object Management Group},
  year         = {2014},
  url          = {https://www.omg.org/spec/BPMN/2.0.2/PDF},
  note         = {Accessed 2026-10-27}
}

@misc{camunda_user_tasks,
  author       = {{Camunda Services GmbH}},
  title        = {Camunda 8 User Tasks and Authorization},
  url          = {https://docs.camunda.io/},
  note         = {Accessed 2026-10-27}
}

@misc{camunda_versioning,
  author       = {{Camunda Services GmbH}},
  title        = {Versioning Process Definitions},
  url          = {https://docs.camunda.io/docs/components/best-practices/operations/versioning-process-definitions/},
  note         = {Accessed 2026-10-27}
}

@misc{temporal_workflows,
  author       = {{Temporal Technologies}},
  title        = {Temporal Workflow and Activity Documentation},
  url          = {https://docs.temporal.io/},
  note         = {Accessed 2026-10-27}
}

@misc{temporal_worker_versioning,
  author       = {{Temporal Technologies}},
  title        = {Worker Versioning},
  url          = {https://docs.temporal.io/production-deployment/worker-deployments/worker-versioning},
  note         = {Accessed 2026-10-27}
}

@misc{n8n_data,
  author       = {{n8n GmbH}},
  title        = {Work with Data},
  url          = {https://docs.n8n.io/build/work-with-data/},
  note         = {Accessed 2026-10-27}
}

@misc{n8n_hitl,
  author       = {{n8n GmbH}},
  title        = {Human-in-the-Loop for Tools},
  url          = {https://docs.n8n.io/build/integrate-ai/ai-examples/human-in-the-loop-for-tools/},
  note         = {Accessed 2026-10-27}
}

@misc{langgraph,
  author       = {{LangChain}},
  title        = {LangGraph Documentation: Interrupts, Persistence and Subgraphs},
  url          = {https://docs.langchain.com/oss/python/langgraph/},
  note         = {Accessed 2026-10-27}
}

@misc{crewai,
  author       = {{CrewAI}},
  title        = {CrewAI Documentation: Tasks, Flows, Memory and Human Feedback},
  url          = {https://docs.crewai.com/},
  note         = {Accessed 2026-10-27}
}

@misc{autogen,
  author       = {{Microsoft}},
  title        = {AutoGen AgentChat Documentation},
  url          = {https://microsoft.github.io/autogen/stable/},
  note         = {Accessed 2026-10-27}
}

@misc{flyte2,
  author       = {{Flyte Project}},
  title        = {Flyte 2 Tasks, Workflows and Run Context},
  url          = {https://docs.flyte.org/},
  note         = {Accessed 2026-10-27}
}

@techreport{mcp20260728,
  author       = {{Model Context Protocol Maintainers}},
  title        = {Model Context Protocol Specification 2026-07-28},
  year         = {2026},
  month        = jul,
  day          = {28},
  url          = {https://modelcontextprotocol.io/specification/2026-07-28},
  note         = {Accessed 2026-10-27}
}

@techreport{acp,
  author       = {{Agent Client Protocol Project}},
  title        = {Agent Client Protocol v1 Specification and v2 Draft},
  year         = {2026},
  url          = {https://agentclientprotocol.com/protocol/v1/overview},
  note         = {ACP v2 draft announced 2026-07-20; accessed 2026-10-27}
}

@article{leo_workflow_run_crate,
  author       = {Leo, Simone and others},
  title        = {Recording provenance of workflow runs with RO-Crate},
  year         = {2024},
  eprint       = {2312.07852},
  archivePrefix= {arXiv},
  url          = {https://arxiv.org/abs/2312.07852}
}

@article{figl2017comprehension,
  author       = {Figl, Kathrin},
  title        = {Comprehension of Procedural Visual Business Process Models: A Literature Review},
  journal      = {Business \& Information Systems Engineering},
  year         = {2017},
  volume       = {59},
  pages        = {41--67},
  doi          = {10.1007/s12599-016-0460-2}
}

@article{mendling_process_comprehension,
  author       = {Mendling, Jan and others},
  title        = {Factors of process model comprehension---Findings from a series of experiments},
  journal      = {Decision Support Systems},
  year         = {2012},
  url          = {https://www.sciencedirect.com/science/article/abs/pii/S0167923612000085}
}

@article{lubke_bpmn_layout,
  author       = {L{\"u}bke, Daniel and others},
  title        = {Influence of diagram layout and scrolling on understandability of BPMN processes},
  journal      = {Information Systems and e-Business Management},
  year         = {2021},
  doi          = {10.1007/s10799-021-00327-7}
}

@misc{hierarchy_novices_experts,
  title        = {How Novices and Experts Understand Hierarchy in Business Process Modeling},
  year         = {2023},
  note         = {Empirical research record; accessed 2026-10-27}
}

@article{hiltemann_galaxy2024,
  author       = {Hiltemann, Saskia and others},
  title        = {The Galaxy platform for accessible, reproducible, and collaborative data analyses: 2024 update},
  year         = {2024},
  note         = {Publication record accessed 2026-10-27}
}

@inproceedings{garijo2012motifs,
  author       = {Garijo, Daniel and others},
  title        = {Common Motifs in Scientific Workflows: An Empirical Analysis},
  booktitle    = {Proceedings of IEEE eScience},
  year         = {2012},
  publisher    = {IEEE}
}
```