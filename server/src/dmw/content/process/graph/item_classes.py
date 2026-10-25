"""The classes the process graph gives each item kind and lifecycle state, and the standard
classes they align with (process-governance.md PG-1)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.lifecycle import LifecycleState
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.rdf_vocabularies import P_PLAN, PROV, SCHEMA, WFDESC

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
overrides are configuration, not process; cookbooks have no format yet. Bindings are
artifacts of schema `dmw-bindings/1`, typed `dmwp:Bindings` as well (PG-5); a run's reviewed
annotations, schema `dmw-annotation-set/1`, are typed `dmwp:AnnotationSet`."""

KIND_CLASSES: Final[Mapping[ProjectItemKind, Iri]] = {
    ProjectItemKind.WORKFLOW: DMWP.term("Workflow"),
    ProjectItemKind.STEP: DMWP.term("Step"),
    ProjectItemKind.PROMPT: DMWP.term("Prompt"),
    ProjectItemKind.TOOL: DMWP.term("Tool"),
    ProjectItemKind.SKILL: DMWP.term("Skill"),
    ProjectItemKind.ARTIFACT: DMWP.term("Artifact"),
    ProjectItemKind.LABEL_LIST: DMWP.term("LabelList"),
    ProjectItemKind.ONTOLOGY_MODULE: DMWP.term("OntologyModule"),
    ProjectItemKind.SHAPES: DMWP.term("ShapesGraph"),
    ProjectItemKind.COMPETENCY_QUESTION: DMWP.term("CompetencyQuestion"),
    ProjectItemKind.FEW_SHOT_EXAMPLE: DMWP.term("FewShotExample"),
    ProjectItemKind.CAPABILITY_OVERRIDES: DMWP.term("CapabilityOverrides"),
}
"""The class of each item kind, as the object of `dmwp:proposes`. A step version is typed by
its step kind instead (`dmwp:AgentStep` …)."""

LIFECYCLE_STATES: Final[Mapping[LifecycleState, Iri]] = {
    LifecycleState.DRAFT: DMWP.term("Draft"),
    LifecycleState.ACTIVE: DMWP.term("Active"),
    LifecycleState.DEPRECATED: DMWP.term("Deprecated"),
    LifecycleState.RETIRED: DMWP.term("Retired"),
    LifecycleState.WITHDRAWN: DMWP.term("Withdrawn"),
}

ALIGNED_CLASSES: Final[Mapping[ProjectItemKind, tuple[Iri, ...]]] = {
    ProjectItemKind.WORKFLOW: (P_PLAN["Plan"], WFDESC["Workflow"]),
    ProjectItemKind.STEP: (DMWP.term("Step"), PROV["Plan"]),
    ProjectItemKind.PROMPT: (SCHEMA["CreativeWork"],),
    ProjectItemKind.TOOL: (SCHEMA["SoftwareSourceCode"], WFDESC["ProcessImplementation"]),
    ProjectItemKind.SKILL: (SCHEMA["CreativeWork"],),
    ProjectItemKind.ARTIFACT: (SCHEMA["CreativeWork"],),
    ProjectItemKind.LABEL_LIST: (SCHEMA["CreativeWork"],),
}
