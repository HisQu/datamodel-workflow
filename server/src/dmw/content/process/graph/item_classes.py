"""The classes the process graph gives each item kind and lifecycle state
(process-governance.md PG-1). The standard classes they align with are the ontology's
`rdfs:subClassOf` statements alone: the graph states only DMW's own class, and a reader
derives the rest with OWL 2 RL (VR-7)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, Literal

from dmw.content.process.bindings import ModuleKind
from dmw.content.process.capability_overrides import OverrideRouteKind
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.lifecycle import LifecycleState
from dmw.content.process.work_areas import WorkArea
from dmw.content.process.workflow_purposes import WorkflowPurpose
from dmw.content.project.item_kinds import ProjectItemKind

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.kernel.rdf import Iri


PROCESS_ITEM_KINDS: Final = frozenset(
    {
        ProjectItemKind.WORKFLOW,
        ProjectItemKind.STEP,
        ProjectItemKind.PROMPT,
        ProjectItemKind.TOOL,
        ProjectItemKind.SKILL,
        ProjectItemKind.ARTIFACT,
        ProjectItemKind.LABEL_LIST,
    }
)
"""The kinds the process graph describes (process-governance.md, Concepts). Capability
overrides are configuration, not process. An artifact of a schema in
`item_terms.ARTIFACT_SCHEMA_CLASSES` is a version of that schema's kind, not a curated file."""

KIND_CLASSES: Final[Mapping[ProjectItemKind, Iri]] = {
    ProjectItemKind.WORKFLOW: DMWP.term("Workflow"),
    ProjectItemKind.STEP: DMWP.term("StepDefinition"),
    ProjectItemKind.PROMPT: DMWP.term("Prompt"),
    ProjectItemKind.TOOL: DMWP.term("Tool"),
    ProjectItemKind.SKILL: DMWP.term("Skill"),
    ProjectItemKind.ARTIFACT: DMWP.term("CuratedFile"),
    ProjectItemKind.LABEL_LIST: DMWP.term("LabelList"),
    ProjectItemKind.ONTOLOGY_MODULE: DMWP.term("OntologyModule"),
    ProjectItemKind.SHAPES: DMWP.term("ShapesGraph"),
    ProjectItemKind.COMPETENCY_QUESTION: DMWP.term("CompetencyQuestion"),
    ProjectItemKind.FEW_SHOT_EXAMPLE: DMWP.term("FewShotExample"),
    ProjectItemKind.DERIVATION_RULE: DMWP.term("DerivationRule"),
    ProjectItemKind.CAPABILITY_OVERRIDES: DMWP.term("CapabilityOverrides"),
}
"""The class of each item kind, as the object of `dmwp:proposes`. A step version is typed by
its step kind instead (`STEP_KIND_CLASSES`), an artifact of a schema with a kind of its own by
that kind (`item_terms.ARTIFACT_SCHEMA_CLASSES`)."""


ROUTE_KIND_CLASSES: Final[Mapping[OverrideRouteKind, Iri]] = {
    OverrideRouteKind.AGENT: DMWP.term("AgentRoute"),
    OverrideRouteKind.API_KEY: DMWP.term("ApiKeyRoute"),
}
"""The class of each kind of LLM route (F106), as a capability override and a turn name it."""

STEP_KIND_CLASSES: Final[Mapping[str, Iri]] = {
    "agent": DMWP.term("AgentStepDefinition"),
    "human": DMWP.term("HumanStepDefinition"),
    "tool": DMWP.term("ToolStepDefinition"),
    "talk": DMWP.term("TalkStepDefinition"),
}
"""The class of each step definition's `kind`: the class a step version is."""

WORKFLOW_PURPOSE_CLASSES: Final[Mapping[WorkflowPurpose, Iri]] = {
    WorkflowPurpose.EDIT_ITEM: DMWP.term("EditItemWorkflow"),
    WorkflowPurpose.CHANGE_PROCESS: DMWP.term("ChangeProcessWorkflow"),
    WorkflowPurpose.KEEP_MEMORY: DMWP.term("KeepMemoryWorkflow"),
    WorkflowPurpose.REVIEW_MEMORIES: DMWP.term("ReviewMemoriesWorkflow"),
    WorkflowPurpose.DRAFT_QUESTIONS: DMWP.term("DraftQuestionsWorkflow"),
    WorkflowPurpose.ACCEPT_RESULTS: DMWP.term("AcceptResultsWorkflow"),
    WorkflowPurpose.PRESENT_DOCUMENTS: DMWP.term("PresentDocumentsWorkflow"),
    WorkflowPurpose.IMPORT_UPSTREAM: DMWP.term("ImportUpstreamWorkflow"),
    WorkflowPurpose.IMPORT_DOCUMENT_RECORDS: DMWP.term("ImportDocumentRecordsWorkflow"),
    WorkflowPurpose.TAKE_OVER_VERSIONS: DMWP.term("TakeOverVersionsWorkflow"),
}
"""The class of each Workflow `purpose`: the class a Workflow version of that job is, under
`dmwp:Workflow`."""

WORK_AREAS: Final[Mapping[WorkArea, Iri]] = {
    WorkArea.CORPUS: DMWP.term("CorpusWork"),
    WorkArea.ONTOLOGY: DMWP.term("OntologyWork"),
    WorkArea.KNOWLEDGE_DATA: DMWP.term("KnowledgeDataWork"),
    WorkArea.MEMORIES: DMWP.term("MemoryWork"),
    WorkArea.PROCESS: DMWP.term("ProcessWork"),
}
"""The `dmwp:WorkArea` of each Workflow `theme`: what the process graph states as its
`dcat:theme` and the listing names (processes.md P-20)."""

PROPOSAL_CLASSES: Final[Mapping[ProjectItemKind | Literal["corpus"], Iri]] = {
    **{kind: KIND_CLASSES[kind] for kind in ProjectItemKind},
    "corpus": DMWP.term("CorpusImport"),
}
"""The class a tool step proposes, by its target's `kind`: an item of that kind, or an import
into the Thread's corpus."""

MODULE_CLASSES: Final[Mapping[ModuleKind, Iri]] = {
    ModuleKind.PROJECT: DMWP.term("Project"),
    ModuleKind.LIBRARY: DMWP.term("Library"),
}
"""The class of a project's module, as its bindings say (PG-5)."""

LIFECYCLE_STATES: Final[Mapping[LifecycleState, Iri]] = {
    LifecycleState.DRAFT: DMWP.term("Draft"),
    LifecycleState.ACTIVE: DMWP.term("Active"),
    LifecycleState.DEPRECATED: DMWP.term("Deprecated"),
    LifecycleState.RETIRED: DMWP.term("Retired"),
    LifecycleState.WITHDRAWN: DMWP.term("Withdrawn"),
}
