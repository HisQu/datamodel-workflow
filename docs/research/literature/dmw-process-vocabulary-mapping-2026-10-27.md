# DMW process vocabulary: R7/R8/R9 proposal for Johannes — 2026-10-27

**Proposal only. No vocabulary, exporter, item format or specification was edited.**
Read the real `dmw-process@2` file at
`C:\Users\Johannes\Documents\DMW\.local\wt\integrate-7\server\src\dmw\content\process\graph\dmw-process.ttl`.
It has 452 triples, 55 explicitly declared local OWL classes and 38 local properties
(22 object, 14 datatype, two annotation). The SHA-256 at inspection is
`0d5247a8739a5218a7d10220aa8aa3b7d1a29f0f0a1db672e816614d3ef8af2d`.
Release 1 means the `v2` branch file; this inventory is **release 2**, not that file.
The report prompts' roughly 18 base types are not an authoritative count for this file.

R9 update: the [engine citation audit](r9-workflow-tools-citation-audit-2026-10-27.md) and
[English synthesis](r9-workflow-tools-synthesis-2026-10-27.md) add a **R9 change** column
to every local class/property row below. The local inventory/hash remains the R7/R8
inspection; no runtime or newer vocabulary snapshot is inferred.

The reports could not read the private repository. Their comments on DMW were based on
the prompt, not its classes, exporter or SHACL. This proposal combines their audited
evidence with the local declarations and comments. It does not reconstruct runtime
behavior from class names. PG-1 and ADR-0021 supply design context; ADR-0032 portions
in the file are explicitly provisional. Johannes retains design authority.

## Identity and release timing

The owner states that **neither release is published**. Release 2 is unpublished, and
release 1's website PR is open and on hold. R8's “second public release” premise is
therefore wrong for DMW. A meaningful IRI rename is **comparatively cheap now**, before
external datasets, queries and publications depend on it. It still costs coordinated
changes to the exporter, parsers, shapes, queries, examples and internal references;
absence of public publication is not proof that no private consumer exists. That is an
engineering inference, not a measured literature cost estimate.

**Style changes do not justify new IRIs.** Improve labels and definitions while retaining
the IRI for the same concept. Consider an IRI change now only for a misleading semantic
boundary that Johannes wants to change. If a later published meaning changes, retain
historical identities and document replacement/migration. Replacement metadata is not
OWL equivalence. LIT-944–LIT-945, LIT-949, LIT-954, LIT-960; IMP-195, IMP-200.

`dmwp:` below expands to `https://w3id.org/hisqu/dmw/process#`. External prefixes:

| Prefix | Namespace |
|---|---|
| `prov:` | `http://www.w3.org/ns/prov#` |
| `p-plan:` | `http://purl.org/net/p-plan#` |
| `wfdesc:` / `wfprov:` | `http://purl.org/wf4ever/wfdesc#` / `http://purl.org/wf4ever/wfprov#` |
| `opmw:` | `http://www.opmw.org/ontology/` |
| `provone:` | `http://purl.dataone.org/provone/2015/01/15/ontology#` |
| `schema:` | `https://schema.org/` |
| `bioschemas:` | `https://bioschemas.org/terms/` (RO-Crate 1.3 context) |
| `dcterms:` | `http://purl.org/dc/terms/` |
| `obo:` | `http://purl.obolibrary.org/obo/` |
| `dul:` | `http://www.ontologydesignpatterns.org/ont/dul/DUL.owl#` |
| `crm:` / `crmdig:` | `http://www.cidoc-crm.org/cidoc-crm/` / `http://www.ics.forth.gr/isl/CRMdig/` |

“Keep” retains the local term and any explicitly justified existing alignment. “Label”
changes only its human-facing label; all local IRIs stay the same. “Align” names a
candidate external relation and its strength. “Open” identifies missing evidence or an
unsettled semantic decision. A correspondence in this table asserts **no**
`owl:equivalentClass` or `owl:equivalentProperty`. Broader/narrower readings are explicit.

## Classes: reusable definitions, items and slots

| Local class | What the file actually means | Proposal and exact external candidate | Evidence / reason | R9 change |
|---|---|---|---|---|
| `Item` | Identity across versions, with lifecycle/module/curators at content version | **Label:** “process library item”; keep IRI and broad `prov:Entity` superclass | Broad local identity, not a run or merely a physical artifact. Generic names are not empirically disallowed. LIT-708, LIT-979. | No engine-wide Item equivalent: retain governed library identity. LIT-1025, LIT-1030. |
| `ItemVersion` | One version of an item; also a runtime base type under Data | **Label:** “process item version”; keep `Data`; use existing `versionOf`, not equivalence to `prov:Plan` | All item kinds can be data; only some are plans. LIT-708, LIT-944. | Definition/deployment/source versions differ; retain local governed content version. LIT-1036, LIT-1044. |
| `Workflow` | Versioned workflow definition | **Keep:** narrower than `p-plan:Plan` and `wfdesc:Workflow`, as already asserted; **open** Bioschemas ComputationalWorkflow export for executable computational subset | A definition is not `prov:Activity`, `schema:Action` or `crm:E7_Activity`. Not all human workflows are computational artifacts. LIT-963, LIT-998, LIT-1006–LIT-1007. | Keep definition; nested workflow is a Workflow placed as a step. LIT-962, LIT-1023, LIT-1052. |
| `Step` | Reusable versioned step definition; abstract exporter superclass | **Label:** “step definition”; keep `prov:Plan` | Not automatically `p-plan:Step`: DMW assigns that to a keyed occurrence in a particular Workflow. LIT-708, LIT-963. | Keep reusable step definition; engines do not agree on task granularity. LIT-962, LIT-1042, LIT-1052. |
| `AgentStep` | Agent-performed step definition | **Label:** “AI agent step definition”; keep under Step; distinguish performer as `prov:SoftwareAgent` in future run provenance | A plan is not the agent that executes it. The file does not declare an AI-agent class. LIT-708. | Keep only AI-agent-specific definition semantics; agent is performer, tool/model calls are executions. LIT-1050–LIT-1053. |
| `HumanStep` | Human-performed step definition | **Label:** “human step definition”; keep; actual performer may be `prov:Person` | Not a Person or CRM Actor itself. LIT-708, LIT-968. | Use human task wording; UserTask fits software-assisted subset, ManualTask differs. LIT-1042–LIT-1043. |
| `ToolStep` | Tool-oriented step definition | **Label:** “tool step definition”; keep; do not make it a runtime Activity | P-Plan separates specification from execution. LIT-963. | Use automated/tool task wording; do not add separate local ServiceTask aliases. LIT-1042, LIT-1053. |
| `StepUse` | Keyed use of a step/subworkflow in one workflow version | **Label:** “workflow step use”; keep existing narrower `p-plan:Step`, `wfdesc:Process` alignment | “Use” here means planned placement, not temporal execution; give that counterexample. `opmw:WorkflowTemplateProcess` is a candidate correspondence, not required equivalence. LIT-963, LIT-996, LIT-998. | Label workflow step: CWL WorkflowStep/WDL call support placement distinct from reusable target. LIT-962, LIT-1023. |
| `Prompt` | Versioned prompt content | **Keep:** `schema:CreativeWork`; optional information-content bridge to `obo:IAO_0000030` remains **open** | No evidence for replacing a prompt with an executed action. Full IAO commitments need a pinned bridge. LIT-1000, LIT-1009. | No cross-engine prompt class established; retain content semantics. LIT-1050, LIT-1053. |
| `Skill` | Versioned skill content | **Keep:** `schema:CreativeWork`; `prov:Plan` only for a skill whose content really specifies actions | A package may contain code, data and instructions; name alone does not entail plan semantics. LIT-708, LIT-1000. | No tool consensus makes every skill a workflow or executable task. LIT-1050, LIT-1053. |
| `Artifact` | Versioned artifact item | **Label:** “artifact item version”; keep `schema:CreativeWork` | DMW Artifact is narrower than arbitrary `prov:Entity`/run output; not all run results are these library items. Avoid blanket `wfprov:Artifact` equivalence. LIT-708, LIT-999. | Run artifacts may be files/values; keep narrower library item meaning explicit. LIT-1039, LIT-1047, LIT-710. |
| `LabelList` | Versioned label-list content | **Label:** “label list version”; keep CreativeWork; **open** SKOS ConceptScheme export when entries really are concepts | A string list is not automatically a SKOS thesaurus. LIT-019, LIT-1000. | No R9 replacement established; domain annotation does not make every list a concept scheme. LIT-1031. |
| `Tool` | Versioned source-code/process-implementation item | **Label:** “tool implementation version”; keep narrower `schema:SoftwareSourceCode`, `wfdesc:ProcessImplementation` | Neither a tool execution nor necessarily an installed `schema:SoftwareApplication` or acting `prov:SoftwareAgent`. LIT-998, LIT-1008. | Keep implementation distinct from interface and invocation. LIT-1020, LIT-1053. |
| `Cookbook` | Reserved versioned collection of skills | **Keep:** `prov:Collection`, subject to membership semantics; label “skill cookbook version” | Collection membership is not execution order or a complete workflow plan. LIT-708. | Task/flow composition gives no equivalent for a governed skill collection. LIT-1050. |
| `Bindings` | Artifact filling library roles with project items and pinned versions | **Label:** “project binding set”; keep Artifact | No checked external term matches the combined configuration/governance semantics. LIT-963, LIT-996; local file. | Parameter wiring is established; this governed project binding set remains local. LIT-962, LIT-1040. |
| `AnnotationSet` | Reviewed annotations from a run, recorded as an artifact | **Label:** “reviewed annotation set”; keep Artifact; **open** collection/annotation export | An annotation bundle is not the review activity or a CRMinf belief by default. LIT-708, LIT-969, LIT-974. | Tool-call approval and reviewed result annotations are different subjects. LIT-1048. |
| `Role` | Named library data slot, filled by project bindings | **Label + open:** “project data role”; review the existing `prov:Role` subclass against actual usage/generation roles | PROV roles can describe data participation, not only agents. A definition-time placeholder is not automatically a BFO dependent-continuant role or DUL Role. Keep local identity pending a concrete example. LIT-708, LIT-1010, LIT-1013. | Rename label project data role for clarity; BPMN resource/assignee role is a different scope. LIT-1042–LIT-1043. |
| `Binding` | Selector-based filling of a placeholder/tool input | **Keep:** label “input binding”; **open** `provone:Port`/connection correspondence only for relevant subset | Selector configuration is neither concrete data nor necessarily a data-flow edge between two ports. LIT-1005. | Reuse input binding wording; selector binding need not be a dataflow link. LIT-962, LIT-1023. |
| `Port` | Slot/output part/export, including declared step/workflow input/output | **Align:** keep local IRI and `p-plan:Variable`; propose replacing erroneous external superclass `schema:FormalParameter` with `bioschemas:FormalParameter` where parameter semantics fit | Checked 1.3 context places FormalParameter in Bioschemas. Retain directional `wfdesc:Input`/`wfdesc:Output` typing at use sites; compare `provone:Port` without equating all export/part nodes. LIT-960, LIT-963, LIT-998, LIT-1005, LIT-1007. | Typed port is established; correct parameter superclass only for matching subset/context. LIT-1024, LIT-1029, LIT-1007. |
| `OntologyModule` | Versioned ontology content item | **Keep:** under ItemVersion; **open** IAO information-content alignment | An ontology content item is not necessarily the `owl:Ontology` resource itself. LIT-976, LIT-1009. | No engine term replaces versioned ontology content. R9 adds no alignment evidence. |
| `ShapesGraph` | Versioned shapes-graph item | **Keep:** under ItemVersion | Content/version identity differs from a node shape or graph name. No exact external superclass established by reports. LIT-976; local file. | Keep validation artifact; engine schema and SHACL graph are different contracts. LIT-1039, LIT-1053. |
| `CompetencyQuestion` | Versioned CQ item | **Label:** “competency question version”; keep; **open** stronger information-content subtype | CQ usefulness is methodological evidence, not a checked universal CQ class IRI. LIT-957 unresolved, LIT-981. | R9 offers no checked replacement; expert comprehension studies do not define a CQ class. LIT-1054–LIT-1057. |
| `FewShotExample` | Versioned example item | **Label:** “few-shot example version”; keep | Neither a model run nor a workflow step merely because used by one. LIT-708; local file. | Keep content/example identity; not a task invocation. LIT-1050. |
| `CapabilityOverrides` | Versioned capability override configuration | **Label:** “capability override configuration”; keep | No checked vocabulary provides exact semantics for DMW overrides. LIT-994 supports meaning-led reuse, not forced matching. | No equivalent in R9 checked model; keep local configuration meaning. LIT-1053. |

## Classes: values, runtime bases and open data hierarchy

These are **OWL classes of DMW data**, not RDF datatypes or port nodes. A class is
also typed `BaseType` for the application. That metamodel pattern does not itself make
an OWL reasoner enforce DMW's “one most-specific runtime base” rule. In particular,
RDF literal `42` is not automatically an individual of `dmwp:Integer`.

| Local class | Proposal and exact candidate | Evidence / reason | R9 change |
|---|---|---|---|
| `Data` | **Label:** “process data value”; keep broad `prov:Entity` provisionally; **open** identity of primitive values | File means anything a step takes/gives, including item versions. Not the class of data-type definitions. Do not rename it to DataType while keeping current semantics. LIT-708, LIT-1007. | Keep data value meaning; distinguish type/schema descriptors and execution instances. LIT-1017, LIT-1047. |
| `BaseType` | **Label:** “runtime base type”; keep local metaclass | Marks software-supported classes. No equivalent PROV/P-Plan/BFO term was verified. LIT-963, LIT-1009; local definition. | No common engine metaclass replaces DMW runtime classification; do not equate with OWL literal datatype. LIT-1023, LIT-1037. |
| `Text` | **Keep** label “text”; **open** export via `schema:Text`/`xsd:string` values, without OWL equivalence | Runtime value representation is uninspected; literal datatypes and OWL classes differ. LIT-1007. | Use standard string datatype in serialization where it fits; local entity-class contract remains open. LIT-1017, LIT-1023. |
| `Choice` | **Label:** “choice value”; keep narrower Text | Allowed label/value selection, not a BFO role or workflow branching activity. LIT-1007; local definition. | Describe allowed/enum value; no evidence to turn it into branching or task choice. LIT-1033, LIT-1053. |
| `Number` | **Label:** “numeric value”; **open** `schema:Number`/XSD numeric serialization | Do not equate a local entity class with all numeric literals. LIT-1007. | Standard numeric schemas can describe serialization; entity/value identity remains a DMW decision. LIT-1023, LIT-1053. |
| `Integer` | **Label:** “integer value”; keep narrower Number; **open** `schema:Integer`/`xsd:integer` export | Value serialization needs an explicit contract. LIT-1007. | Standard integer type is familiar; no automatic class-to-datatype OWL equivalence. LIT-1017, LIT-1023. |
| `Boolean` | **Label:** “boolean value” with user label “yes or no”; **open** `schema:Boolean`/`xsd:boolean` export | User-facing wording can change independently of IRI. LIT-946, LIT-1007. | Boolean value is established and separate from condition/approval semantics. LIT-1015, LIT-1048. |
| `Annotation` | **Align, conditional:** `http://www.w3.org/ns/oa#Annotation` if the value actually has body/target semantics; otherwise **open** | File says proposed content annotation; not enough to prove Web Annotation conformance. Never classify the proposed assertion as its generating activity. LIT-974. | No R9 evidence changes conditional Web Annotation bridge; review of an action is different. LIT-1048. |
| `ExtractionResult` | **Keep:** “extracted instance data”; **open** collection/result export | Result is annotations proposed for knowledge data, not an extraction execution or accepted truth. LIT-708, LIT-974. | Keep result data distinct from extraction activity and reviewed acceptance. LIT-708, LIT-1048. |
| `TextUnit` | **Keep** label; **open** Web Annotation `SpecificResource` plus selectors only if source/selection model fits | Text with a map back to its source is more than an arbitrary string; source mapping needs inspection. LIT-974. | No checked engine term captures source-mapped text identity; retain earlier conditional mapping. |
| `RankedReference` | **Keep:** reference with score; **open** schema PropertyValue representation as an export pattern | A scored search result is not the referred resource itself; no exact equivalence checked. LIT-1000; local definition. | No checked engine-wide ranked-reference concept; retain local scored-result semantics. |
| `TermCard` | **Keep:** “term card”; **open** distinction between card record and the ontology term it describes | The reports supply no exact class covering this structured value. LIT-994; local file. | No replacement established; semantic annotations and a card record differ. LIT-1031. |
| `CheckReport` | **Label:** “validation report”; keep; **open** SHACL ValidationReport only for actual SHACL-conforming subset | A generic DMW report can include other checks. R7/R8 do not audit SHACL report semantics. Local definition. | Validation report wording fits; Hub approval label is a governance result, not SHACL conformance. LIT-1025. |
| `DerivedData` | **Label:** “local derived-data manifest”; **open** whether the class denotes data or manifest | File says host-local data by digest, only manifest recorded. Separate representation from represented data before aligning to prov Entity/RO-Crate File. LIT-708, LIT-1007. | Files/values/manifests must be distinguished before crate export; no automatic class collapse. LIT-710, LIT-1028. |
| `WorkspaceFile` | **Keep:** workspace file; **align, conditional** `schema:MediaObject` for a digital file representation in a crate | RO-Crate JSON-LD File is an alias, not a `schema:File` class. A workspace-relative path is not sufficient export identity. LIT-1007. | Files are common workflow data; exported identity/path must remain explicit. LIT-962, LIT-1027, LIT-1029. |
| `CorpusImport` | **Label:** “corpus import proposal”; keep | Describes proposed documents, not the import activity or accepted corpus version. LIT-708; local comment. | Keep proposal artifact, separate from an import task/run. LIT-708. |
| `SourceVersion` | **Label:** “hosted source revision”; keep; **open** `prov:Entity` / `schema:SoftwareSourceCode` for software-specific subset | Contains a hosted-source commit and paths, not the revision activity. LIT-708, LIT-1008. | Commit/revision identity fits source-version wording; a branch is not a frozen reference. LIT-1019, LIT-1040. |
| `ChangeSet` | **Keep:** “change set”; explain it as a proposed item change | Proposed changes before merge, not a review event, approval state or published release. Better final label needs Johannes's review: “change set” may already be clearest. LIT-979; local definition. | Versioned change proposal differs from workflow execution and review decision. LIT-1025, LIT-1041. |
| `CorpusEntry` | **Keep:** corpus entry | A document or segment, not automatically an archival physical item or `crm:E73_Information_Object` under every corpus model. LIT-968. | No R9 domain-equivalent class checked; keep corpus-entry meaning. |
| `Document` | **Keep:** document; **open** narrower `schema:CreativeWork` or `crm:E73_Information_Object` when content/record identity is settled | Do not impose a physical-object category merely from the word document. LIT-968, LIT-1000. | No R9 reason to impose physical-object or workflow-run semantics. |
| `Segment` | **Label:** “document segment”; **open** `oa:SpecificResource` if selector/source conditions fit | File's string segment type is not itself a selector. LIT-974. | Keep document segment/source selection; engine parameter is not its semantic replacement. |
| `Corpus` | **Label:** “corpus version”; **align, conditional** `schema:Dataset` for dataset representation | The file means a whole corpus at one version, not a corpus assembly activity. LIT-1007. | Dataset/corpus version remains data, not workflow execution. LIT-710. |
| `ModelRoute` | **Label:** “model execution route”; keep; **open** route/service versus model artifact | Current label “model” hides that it denotes agent/API routing. Neither `prov:SoftwareAgent` nor `schema:SoftwareApplication` is automatically identical to a route. LIT-708, LIT-1008. | Use model execution route; protocol tool/agent identifiers do not identify model weights. LIT-1053, LIT-395. |
| `Memory` | **Label:** “memory record”; keep reserved status; **open** eventual payload and epistemic semantics | Do not equate a saved memory with a BFO disposition, CRMinf Belief or agent mental state. LIT-969, LIT-1009. | LangGraph state/checkpoints and framework memory have different meanings; keep reserved record scope. LIT-1049–LIT-1051. |
| `ReleaseRequest` | **Label:** “dataset release request”; keep | A progressively filled request is an information artifact, not the release activity or dataset release. LIT-708. | Keep request data distinct from deployment approval and publication execution. LIT-1041. |
| `Release` | **Label:** “dataset release”; **align, conditional** `schema:Dataset` and PROV Entity for the versioned dataset | File explicitly says a dataset version made by a step. Not `prov:Activity`; use a separate publishing activity if needed. LIT-708, LIT-1007. | Keep dataset release as entity; record generation/publishing separately. LIT-708, LIT-710. |
| `HtmlPage` | **Keep:** HTML page; **align, conditional** `schema:WebPage` for a page artifact | Whether a sandbox-only local rendered fragment is a WebPage remains a scope question; not the rendering activity. LIT-1000. | Keep generated page artifact distinct from render/tool run. LIT-708. |

## Classes: module ownership and lifecycle

| Local class | Proposal and external candidate | Evidence / reason | R9 change |
|---|---|---|---|
| `Module` | **Keep:** local module container; **open** `prov:Collection` only if membership is explicit | Abstract item container, not necessarily an ontology module or a plan. LIT-708; local file. | No engine-wide equivalent for DMW owner container; retain. |
| `Project` | **Keep:** project module; do not equate with `dul:Project`, `prov:Activity` or CRM Activity | DMW defines a Module specialization. DUL Project is a plan-like candidate requiring separate primary-source verification; same label is insufficient. LIT-1013. | Keep module specialization; repository project and workflow run are not equivalent. LIT-1041, LIT-1052. |
| `Library` | **Label:** “process library”; keep Module specialization | Storage/governance collection, not an execution engine. No exact external class established. LIT-994. | Process library wording fits reuse; not an engine, deployment or run. LIT-1030. |
| `LifecycleState` | **Keep:** local governed-item lifecycle state; **open** SKOS concept scheme presentation | Review/retirement controls are DMW-specific; `schema:ActionStatusType` describes actions, not interchangeable item governance. LIT-019, LIT-954, LIT-1000. | Separate governed item state from task/run state and reviewer decision. LIT-1025, LIT-1041. |

## Object properties (22)

| Local property | Proposal and external candidate | Evidence / reason | R9 change |
|---|---|---|---|
| `versionOf` | **Keep:** existing narrower `dcterms:isVersionOf` | Distinguishes a content version from its stable item identity; not automatically `prov:wasRevisionOf` (version-to-version). LIT-944, LIT-708. | Retain stable item/version relation; distinguish deployment and worker-code versions. LIT-1036, LIT-1044, LIT-1046. |
| `inModule` | **Label:** “belongs to module”; keep functional ownership relation | `schema:isPartOf` is only a broad correspondence; module ownership has a specific one-owner rule. No equivalence established. LIT-1000; local shape. | Keep local ownership; workflow containment and module ownership differ. LIT-1040. |
| `dependsOn` | **Label:** “depends on library version”; keep; broad correspondence `dcterms:requires` | Exact module/library version dependency is not `owl:imports`: it does not load ontology axioms. LIT-944, LIT-976. | Retain exact library-dependency meaning; control/data edges need separate semantics. LIT-1032, LIT-1037. |
| `pins` | **Keep:** “pins version”; existing narrower `dcterms:requires` | Exact reference/pinning is stronger than a generic dependency and differs from actual runtime `prov:used`. LIT-944, LIT-708. | Keep exact selected-version meaning and record what run actually used separately. LIT-1034, LIT-1046. |
| `runs` | **Label:** “uses step definition”; keep narrower pins | `StepUse` points to a definition; it does not assert an execution. No replacement with `prov:wasAssociatedWith`/`prov:used`. LIT-963, LIT-708. | Label uses step definition; a definition edge must not imply executed run. LIT-962, LIT-1023, LIT-1012. |
| `usesPrompt` | **Label:** “pins prompt version”; keep pins specialization | Definition dependency, not runtime usage. LIT-944, LIT-708. | Keep definition pin; actual prompt usage belongs in run provenance. LIT-708, LIT-1053. |
| `usesTool` | **Label:** “pins tool version”; keep pins specialization | Actual runtime instrument/agent mapping is separate. `schema:instrument` applies to actions and is not equivalent here. LIT-1008, LIT-1012. | Keep definition pin; runtime instrument and tool call are separate. LIT-1012, LIT-1053. |
| `usesSkill` | **Label:** “pins skill version”; keep pins specialization | Cookbook membership/export may additionally use `prov:hadMember`; that does not make all usesSkill edges membership. LIT-708. | Keep definition dependency; no universal engine skill-use relation found. LIT-1050. |
| `usesCookbook` | **Label:** “pins cookbook version”; keep reserved pins specialization | Not necessarily execution or ordered plan membership. LIT-708, LIT-944. | Keep collection dependency; not ordered execution. LIT-1050. |
| `derivedFrom` | **Keep:** existing narrower `prov:wasDerivedFrom` between Workflow versions | Explicitly provenance, not a pin. Identity-preserving label improvement is optional. LIT-708. | Keep derivation between versions; neither task order nor a pin. LIT-708, LIT-710. |
| `binds` | **Label:** “has input binding”; keep local Binding range | Neither PROV qualifiedUsage nor a port-to-port data link without actual provenance/wiring semantics. LIT-708, LIT-998. | Input binding is common; do not replace selector object with a graph edge by name. LIT-962. |
| `bindsItem` | **Label:** “selects item”; keep; define floating versus pinned targets in examples | `dcterms:references` is only broad; arbitrary `prov:used` would incorrectly imply an Activity subject. LIT-944, LIT-708. | Document floating versus pinned selection; record concrete run input separately. LIT-1034, LIT-710. |
| `bindsRole` | **Label:** “selects project data role”; keep | Binding target in a prospective configuration; not automatically `prov:hadRole` on a qualified involvement. LIT-708. | Project data placeholder differs from human performer eligibility. LIT-1042–LIT-1043. |
| `runsWorkflow` | **Label:** “selects library workflow”; keep | Subject is Bindings artifact; object is the workflow item, not an execution or necessarily an exact version. LIT-963; local comment. | Label selects library workflow; subject is configuration rather than a run. LIT-962, LIT-710. |
| `exports` | **Keep:** “has exported output”; existing narrower `wfdesc:hasOutput` | Exported workflow result declaration is still prospective. LIT-998. | Keep prospective exported output; concrete result belongs to run. LIT-1029, LIT-1012. |
| `proposes` | **Label:** “may propose item type”; keep local class-valued relation | Describes permitted output item classes, not concrete `prov:wasGeneratedBy` results or a review decision. LIT-708, LIT-976. | Keep allowed output item type; not review approval or generation event. LIT-1048. |
| `dataType` | **Label:** “accepts or produces data class”; keep; **open** directional split if needed | File's multiple targets mean alternatives; RDF/OWL property assertions do not themselves encode union validation. `schema:additionalType` is a possible export correspondence, not automatic equivalence. LIT-1007. | Pair semantic class with structural schema; define alternatives explicitly. LIT-1017, LIT-1031, LIT-1053. |
| `holds` | **Label:** “permits changed item class”; keep | Specializes ChangeSet port content; not collection membership or generic data type identity. Class targets need an explicit metamodel/validation account. LIT-976; local comment. | Keep ChangeSet-specific allowed item classes; no general engine equivalent checked. |
| `mentionsIri` | **Keep:** “mentions IRI”; reserved; broad correspondence `dcterms:references` remains **open** | Text mention is weaker than semantic dependency and must not be promoted to imports/pins. LIT-944. | Keep weak textual mention; no implication of runtime dependency. LIT-708. |
| `curatedBy` | **Keep:** “has curator”; **open** narrower attribution/role mapping | Assigned curator is not necessarily author or responsible agent for this version's generation; no unconditional `prov:wasAttributedTo`. LIT-708. | Curator assignment differs from actual reviewer, assignee and permission. LIT-1041, LIT-1043. |
| `touchedIn` | **Label:** “changed in content version”; keep local change-context relation | Relation is not derivation, generation activity or same-as. Content-version target needs its own documented identity. LIT-708; local comment. | Keep content-change context; do not substitute run timestamp or generation. LIT-708. |
| `lifecycle` | **Label:** “has item lifecycle state”; keep functional local relation | Mirror to `owl:deprecated` is an application rule, not OWL entailment or equivalence with ActionStatus. LIT-954, LIT-976. | Keep item-state relation; review decision and task status differ. LIT-1025, LIT-1041. |

## Datatype properties (14)

| Local property | Proposal and external candidate | Evidence / reason | R9 change |
|---|---|---|---|
| `selectorKind` | **Label:** “selector kind”; keep string | Schema/versioned selector vocabulary is local. Not a Web Annotation selector without conformance evidence. LIT-974. | No R9 external selector-schema replacement checked; keep local scope. |
| `selectorVersion` | **Label:** “selector schema version”; keep integer | Not item/ontology release version; no equivalence to `schema:version` established. LIT-953; local comment. | Keep selector schema version distinct from workflow/code/ontology version. LIT-1034, LIT-1044. |
| `proposesOutput` | **Label:** “tool output proposed as content”; keep string | Names an output in the tool contract, not the resulting entity. LIT-708; local comment. | Name tool contract output explicitly; different from a result value. LIT-1053, LIT-1012. |
| `key` | **Label:** “local step or port key”; keep string | Key scope matters; `schema:identifier` is a broad descriptive correspondence, not universal identity. LIT-1007. | Keep workflow-local step/port key distinct from global version identity. LIT-962, LIT-1040. |
| `valueKind` | **Label:** “serialized value-kind name”; keep; **open** long-term duplication with dataType | File explicitly keeps short-name storage separate from class IRI. No automatic replacement with literal datatype. Local file; LIT-1007. | Reconcile storage name with semantic dataType in one serialization contract; R9 supplies no exact equivalence. LIT-1023. |
| `required` | **Keep:** existing narrower `schema:valueRequired`; document Boolean input requirement | Port requirement is not the same as RDF property cardinality on every data instance. Check external entailments/profile before changing the axiom. LIT-1008. | Requiredness, nullable value, port connectivity and list length must be separate. LIT-962, LIT-1024, LIT-1008. |
| `segmentType` | **Label:** “corpus segment-type key”; keep string | Refers to a segment kind in the bound corpus; neither a class IRI nor MIME/format identifier. Local file; LIT-974. | Keep corpus segment-kind key; not generic type/schema or file format. LIT-1031. |
| `defaultValue` | **Keep:** narrower `schema:defaultValue`, conditional on canonical-JSON-text representation | A JSON string can encode a structured default; export must not silently treat that string as the structured value itself. LIT-1007–LIT-1008. | Reuse established default semantics while preserving decoded JSON value versus stored JSON text. LIT-962, LIT-1008. |
| `destination` | **Label:** “destination step-input key”; keep string; **open** structural wiring export | `<step>.<input>` is an address in a definition, not itself `wfdesc:DataLink` or `provone:Channel`. LIT-998, LIT-1005. | Keep destination address; port wiring export needs explicit source/target nodes. LIT-962, LIT-1039. |
| `runtime` | **Label:** “tool runtime”; keep; broad candidate `schema:runtimePlatform` is **open** | Need actual allowed values/version meanings before a subproperty assertion. LIT-1008; local file. | Distinguish runtime/environment from code revision and engine version. LIT-1034, LIT-1046. |
| `modelUse` | **Label:** “tool model-use declaration”; **open** meaning and exported values | Only a Tool/string domain/range is declared; reports cannot settle a more specific standard mapping. Local file. | No source establishes exact local semantics; protocol tool schema alone cannot settle it. LIT-1053. |
| `contentDigest` | **Label:** “canonical content digest”; keep | Excludes ID/name/lifecycle. Not an arbitrary file checksum or Workflow Run Crate content hash without matching canonicalization and scope. LIT-710; local comment. | Digest needs scope/canonicalization; deployment version and source tag are different. LIT-1034, LIT-1044. |
| `lifecycleReason` | **Label:** “item lifecycle reason”; keep string | A reason is not itself a review activity, CRMinf inference or standardized status code. LIT-969. | Keep item-governance reason distinct from run failure or human decision rationale. LIT-1025, LIT-1033. |
| `noReplacement` | **Label:** “has no replacement”; keep Boolean | Explicitly no successor; cannot be replaced by absence of `dcterms:isReplacedBy` under open-world semantics. LIT-944, LIT-976. | Keep explicit no-successor assertion; engine version history does not replace it. LIT-1036. |

## Annotation properties (2)

| Local property | Proposal | Evidence / reason | R9 change |
|---|---|---|---|
| `abstract` | **Keep:** label “not exported directly” | Application/exporter annotation, not an OWL abstract-class constraint. LIT-976; file header. | Keep exporter annotation; no task-kind, execution or OWL abstract-class equivalence follows. |
| `reservedFor` | **Keep:** label “implementation reserved for” | Records work-package status; not normative lifecycle/release metadata. LIT-976; file header. | Keep implementation reservation; no engine-neutral lifecycle term replaces it. |


## Lifecycle values, shapes and external terms

The five lifecycle values are **individuals**, not omitted OWL classes:

| Individual | Proposal |
|---|---|
| `Draft` | **Keep:** draft item; not schema PotentialActionStatus. |
| `Active` | **Keep:** active item; not ActiveActionStatus execution state. |
| `Deprecated` | **Keep:** deprecated item; document warning/no-new-pin behavior separately. |
| `Retired` | **Keep:** retired item; file allows existing running work to finish. |
| `Withdrawn` | **Keep:** withdrawn item; file stops use and lists prior results for re-review. |

LIT-954 and LIT-976 support distinguishing migration/deprecation from equivalence;
they do not prescribe these five states or the application's enforcement. None is
equated with a class of OWL ontology terms. IMP-198.

The seven local `sh:NodeShape` resources are **keep** as validation artifacts:
`ItemCardinality`, `ItemVersionCardinality`, `StepUseCardinality`,
`AgentStepCardinality`, `ToolStepCardinality`, `BindingCardinality`, `PortCardinality`.
Their SHACL constraints describe exported graph conformance, not additional runtime
execution classes. The reports supply no reason to rename their IRIs.

The following exhaust the 21 external PROV/P-Plan/wfdesc/schema IRIs actually occurring
in the Turtle. Prefix declarations alone do not import an ontology. Direct references
are distinct from the local declarations counted above.

| External terms actually used | Proposal |
|---|---|
| `prov:Entity`, `prov:Plan`, `prov:Collection`, `prov:Agent`, `prov:wasDerivedFrom` | **Keep** for the scopes in the corresponding rows; no blanket BFO/DUL equivalence. LIT-708. |
| `prov:Role` | **Open** data-role/participation interpretation; retain pending evidence, not an automatic agent-only rejection. LIT-708. |
| `p-plan:Plan`, `p-plan:Step`, `p-plan:Variable`, `p-plan:isStepOfPlan` | **Keep** prospective semantics; the last appears in a shape. LIT-963. |
| `wfdesc:Workflow`, `wfdesc:Process`, `wfdesc:ProcessImplementation`, `wfdesc:hasOutput` | **Keep** exact checked names. `wfdesc:Input`/`Output` and `hasInput` are discussed in comments/design but not explicit IRI triples in this file. LIT-998. |
| `schema:CreativeWork`, `schema:SoftwareSourceCode`, `schema:name` | **Keep** descriptive/implementation uses. LIT-1000, LIT-1008. |
| `schema:FormalParameter` | **Align correction proposed:** Bioschemas `/terms/FormalParameter` for appropriate parameter nodes. LIT-960, LIT-1007. |
| `schema:valueRequired`, `schema:multipleValues`, `schema:defaultValue` | **Keep provisionally**, inspect representation/profile semantics. MultipleValues states a Boolean plural capability; it does not express arbitrary min/max cardinalities. LIT-1008. |

Dublin Core relations already used (`isVersionOf`, `requires`) remain as documented in
the property rows. RDFS/OWL/XSD/SKOS/SHACL infrastructure stays unchanged; it does not
constitute an upper-ontology alignment. No PROV Activity/run class is declared locally
in this vocabulary, so this mapping does not invent one.

## Cross-vocabulary choices for Johannes

| Family | Useful bridge | What remains unsettled |
|---|---|---|
| PROV-O | Entities/plans, derivation, agents and actual execution provenance. LIT-708. | Role interpretation and primitive-value representation need examples; qualified `prov:hadPlan` relates an Association to a Plan, not an arbitrary direct Activity-to-plan edge. |
| P-Plan | Workflow definition, keyed planned step, variable and execution correspondence. LIT-963. | Reusable Step versus keyed StepUse must stay explicit. `p-plan:correspondsToStep` belongs on execution, not on every definition pin. |
| OPMW | TemplateProcess/template artifact versus execution process/account. LIT-996. | Broader scientific-workflow correspondence, no evidence to replace DMW's governance/version model wholesale. |
| wfdesc/wfprov | Prospective Workflow/Process/Parameter/DataLink versus retrospective WorkflowRun/ProcessRun/Artifact. LIT-998–LIT-999. | Inspect exact release axioms and later run exporter before adding a formal bridge. |
| ProvONE | Program/Workflow/Port/Channel versus Execution. LIT-1005. | Definition wiring, channel and execution semantics are not interchangeable with DMW selector bindings. |
| schema.org | CreativeWork, SoftwareSourceCode, action and dataset export patterns. LIT-1000, LIT-1008. | Loose vocabulary expectations are not a proof of OWL equivalence; parameter class belongs to Bioschemas. |
| RO-Crate / Workflow Run Crate / Bioschemas | Portable description of software, parameter interfaces, execution results and step details. LIT-710, LIT-960, LIT-1006–LIT-1007, LIT-1012. | R9 closes the profile-scope comparison: LIT-1029, LIT-1012 and LIT-710 distinguish workflow packaging, run and tool/step detail; parameter requirements are conditional. Context/release pins still matter; no lossless DMW or governance replacement is established. |
| BFO / OBI / IAO | Distinguish a plan specification/information content from its realization. `obo:IAO_0000030` is a real ICE candidate. LIT-1001, LIT-1009–LIT-1010. | Current OBI has obsolete planned-process term and COB commitments; do not copy R7's wrong IDs or assume stable normative BFO mapping. Review pinned imports and class/individual treatment first. |
| DUL | `dul:Plan`, `dul:Task`, `dul:Role`, `dul:Situation` are potential conceptual comparisons. LIT-1013. | Primary route timed out; R7's analogies are not checked axioms. No formal bridge recommended yet. |
| CIDOC-CRM / CRMdig / CRMinf | Digital objects and their production histories; distinguish information object from Activity and inference-making. LIT-968–LIT-969, LIT-1002, LIT-1011. | `crm:E7_Activity`/CRMdig execution concepts fit actual acts, not Workflow definitions. Interpretation, belief and acceptance remain a sibling-model discussion with Daniel, not forced subclassing. |

Before any implementation, Johannes should settle the Port alignment correction,
Data/BaseType/primitive-value contract, Role interpretation, and the labels of Step,
StepUse and ModelRoute. Add a minimal example/counterexample per disputed term and
test the intended entailments under pinned bridge imports. This document has no
reasoner or engine-conformance results.

## What workflow tools agree on

Agreement here means recurring, checked practice, not an identical formal semantics
or a requirement to import every tool's model. The [R9 audit](r9-workflow-tools-citation-audit-2026-10-27.md)
records source scope and corrected report numbering.

| Topic | Shared practical meaning | Boundary DMW should preserve | Evidence |
|---|---|---|---|
| Step kinds | A workflow coordinates units of work, including reusable nested work | automated, human and agent performer are useful distinctions; task kinds vary by family. A subworkflow is reusable workflow placement, not necessarily a new class | LIT-962, LIT-1023, LIT-1024, LIT-1042, LIT-1052 |
| Typed ports and cardinality | Inputs/outputs/parameters describe values entering/leaving work | structural type, semantic type, requiredness, nullable values, collection shape, connection limits and repeated invocation are different contracts | LIT-1017, LIT-1023–LIT-1024, LIT-1031, LIT-1037, LIT-1008 |
| Human tasks and review | Some work requires a person or external decision before proceeding | UserTask/ManualTask, eligibility, assignment, actual performer, input wait, review result and authorization differ; artifact approval and proposed-call approval have different subjects | LIT-1025, LIT-1033, LIT-1035, LIT-1041–LIT-1043, LIT-1048–LIT-1051 |
| Versioning and pinning | Reusable definitions evolve and executions need identifiable selected versions | language, source, definition, deployment, dependencies/environment and worker versions differ; some refs are mutable and pinning is configuration/product-specific | LIT-1030, LIT-1034, LIT-1036, LIT-1044, LIT-1046 |
| Run provenance | A particular execution has actual inputs/results, actors, time and state | a definition pin is not actual usage; logs/state checkpoints are not automatically standard provenance or reproducibility proof | LIT-708, LIT-963, LIT-1028, LIT-1045, LIT-1012, LIT-710 |

## Recurring terms and their meanings

| Term | Recurring meaning | Important incompatible meanings / DMW wording |
|---|---|---|
| workflow / process / pipeline | coordinated reusable work | BPMN Process, Nextflow process and Temporal Workflow have different scope. DMW Workflow is a definition. LIT-1018, LIT-1042, LIT-1045 |
| step | placement/unit within a workflow | GitHub step is within a job; CWL WorkflowStep invokes a reusable Process. Label DMW StepUse workflow step and Step step definition. LIT-962, LIT-1040 |
| task | unit of work | WDL reusable computation, Airflow scheduled definition, BPMN atomic Activity and CrewAI agent assignment differ. Flyte 2 also uses task for orchestration. LIT-1023, LIT-1032, LIT-1042, LIT-1050, LIT-1052 |
| job | scheduled/grouped execution work | GitHub job groups ordered steps; Pegasus Job is a graph executable node; Dagster job is an executable op graph. Do not map solely by label. LIT-1027, LIT-1037, LIT-1040 |
| activity | work happening or modeled | PROV Activity is retrospective occurrence; BPMN Activity is a prospective metamodel superclass. DMW definitions stay plans. LIT-708, LIT-1042 |
| run / execution / invocation | one occurrence of executing work | granularity and retry behavior vary: workflow run, task/action run, Galaxy invocation, Temporal execution and Flyte Run/Action. A StepUse is none of these. LIT-1014, LIT-1045, LIT-1052 |
| input / output / parameter / port | interface and passed values | declaration versus concrete value; control-only dependency versus data connection; n8n batch versus typed file/record. LIT-962, LIT-1024, LIT-1037, LIT-1047 |
| artifact / asset / result | produced/consumed data or durable item | Argo artifact often denotes file-like data, Dagster asset a data-product abstraction, DMW Artifact a versioned library item. LIT-1039, LIT-1038, local inventory |
| human task / user task | work performed by a person | UserTask is software-assisted, ManualTask differs. It is not the person, authorization rule or a generic pause. LIT-1042–LIT-1043 |
| review / approval | evaluation/decision about a specified subject | version validation, deployment permission, final-answer review and pre-tool-call authorization differ. LIT-1025, LIT-1041, LIT-1048, LIT-1050 |
| version / revision / pin | identity of a selected evolving artifact/code | a user tag is not necessarily immutable, nor does worker pinning pin every dependency. LIT-1034, LIT-1036, LIT-1044, LIT-1046 |
| state / memory / checkpoint | retained information used by ongoing work | checkpointed graph state, agent memory, messages and local Memory records are not one agreed ontology term. LIT-1049–LIT-1051 |

## R9 closure of the earlier gaps

| Previously left to R9 | Checked resolution | Remaining bounded question |
|---|---|---|
| Engine vocabulary and step kinds | all requested families plus Flyte compared in the synthesis | feature absence outside inspected sections remains unknown |
| Parameter typing, optional/many/defaults | CWL/WDL and KNIME give concrete contracts; n8n/file/state models demonstrate differences | DMW literal/entity and arbitrary min/max validation contract still needs Johannes's decision |
| Scatter, iteration, branching, retries and dynamic work | CWL/WDL scatter/conditionals, GitHub matrices, BPMN multi-instance, Argo loops/retryStrategy, Snakemake checkpoints and Airflow control/dynamic DAGs provide different mechanisms | no universal class hierarchy, scheduling equivalence, retry identity or conformance test follows; LIT-962, LIT-1021, LIT-1023, LIT-1032, LIT-1039–LIT-1040, LIT-1042 |
| Nested workflow reuse | WorkflowStep/call, components, SubWorkflow and tasks calling tasks establish reusable nesting | ordinary placement can suffice; no mandatory new Subworkflow class |
| Version pins and environments | bundle, deployment/definition, source and worker versions are compared with explicit product/configuration limits | actual DMW run manifest and reproducibility require separate implementation evidence |
| Human work/review and governance | assignment/eligibility, input waits, artifact validation and action approval are separated | no standard determines DMW merge/curator/publication authority |
| Profile coverage and implemented mappings | Workflow RO-Crate 1.1, run profiles including Provenance 0.6, Bioschemas and nf-prov/WRROC implementations checked | executable round-trip conformance and lossless DMW export remain untested |
| Schemas versus ontologies | BPMN MOF/XSD, CWL/WDL language models, Argo CRD, MCP/ACP protocols and RDF vocabulary families are distinguished | current release/licence details outside audited routes remain unverified |

The five lifecycle individuals also retain their item scope after R9: Draft and Active
are item availability states; Deprecated, Retired and Withdrawn describe governed reuse
and consequences. None becomes an Airflow task state, Temporal execution state or GitHub
approval decision. All seven existing shapes remain validation artifacts. In particular,
PortCardinality validates the exported graph; it does not acquire scatter or multi-instance
execution semantics from a many-valued input. LIT-1025, LIT-1032, LIT-1041–LIT-1042.

R9 strengthens the existing external-term rows: retain PROV entities/plans/collections/
agents and derivation in their defined scopes; keep Role limited to participation semantics;
retain prospective P-Plan Plan/Step/Variable/isStepOfPlan; retain wfdesc Workflow/Process/
ProcessImplementation/hasOutput; use schema CreativeWork/SoftwareSourceCode/name for matching
metadata. Correct schema:FormalParameter conditionally to the selected Bioschemas context;
valueRequired/multipleValues/defaultValue still require the explicit value contract above.
No new owl:equivalentClass or owl:equivalentProperty is asserted. LIT-708, LIT-963,
LIT-998, LIT-1007–LIT-1008, LIT-1012, LIT-1029.

Still outside R9's resolved scope: maintained exact OWL-S/PSL/PWO/DUL bridges, SSSOM,
upper-ontology consistency, full AI/software-agent identity, claim/interpretation acceptance,
and adoption by historical/archive experts. EDAM's actual terms/licence are now checked
(LIT-1031); suitability for a DMW domain concept still requires an exact example. IMP-201's
comparison dependency is satisfied by this intake; IMP-202–IMP-209 retain these decisions
and conformance work as proposals rather than calling them missing research results.

## Smallest vocabulary rework recommended to Johannes

1. Keep `Workflow` for a workflow definition and `Step` for a reusable step definition.
2. Label `StepUse` “workflow step”; explain that it places a definition in one workflow.
3. Label `runs` “uses step definition”; reserve execution language for actual runs.
4. Keep `Port` for the broader local slot model; type genuine formal parameters with Bioschemas.
5. Correct the `schema:FormalParameter` alignment using the pinned RO-Crate 1.3 context.
6. Reuse P-Plan/wfdesc terms where their definitions fit; add no local synonym classes.
7. Keep data values, their types, collection shape and repeated execution separate.
8. Explain human tasks, input waits and review decisions with established terms and examples.
9. Retain local version, binding and governance terms only for DMW-specific meaning.
10. Use PROV terms directly for run provenance; keep existing IRIs when meaning is unchanged.
