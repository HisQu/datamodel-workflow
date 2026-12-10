"""Release 2's renamed terms and what replaces each in the DMW process ontology 1.0.0 (V13,
V15, V21).

The upgrade's one input: nothing else reads it, and it is deleted with the upgrade. The
ontology declares none of the old terms, so `DMWP.term` refuses them and nothing writes
one. The replacements are named through the ontology and the standard namespaces, so a
target the ontology stops declaring fails when this module is imported. The terms are
grouped by how they are used, because only some uses can be rewritten without changing
what they mean (AR-05).
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.graph import renamed_classes
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE
from dmw.kernel.rdf_vocabularies import PROV, SCHEMA, XSD

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.kernel.rdf import Iri


def _literal(name: str) -> Iri:
    literal = XSD[name]
    if literal.value not in DMWP.literal_types:
        message = f"xsd:{name} is no literal type of the DMW process ontology."
        raise ValueError(message)
    return literal


_RENAMED: Final[Mapping[str, Iri]] = {
    "Step": DMWP.term("StepDefinition"),
    "AgentStep": DMWP.term("AgentStepDefinition"),
    "HumanStep": DMWP.term("HumanStepDefinition"),
    "ToolStep": DMWP.term("ToolStepDefinition"),
    "StepUse": DMWP.term("WorkflowStep"),
    "Port": DMWP.term("Parameter"),
    "ModelRoute": DMWP.term("LlmRoute"),
    "runs": DMWP.term("usesDefinition"),
    "runsWorkflow": DMWP.term("bindsWorkflow"),
    "curatedBy": DMWP.term("hasCurator"),
    "dataType": DMWP.term("valueType"),
    "required": SCHEMA["valueRequired"],
    "runtime": SCHEMA["runtimePlatform"],
    "defaultValue": SCHEMA["defaultValue"],
    "derivedFrom": PROV["wasDerivedFrom"],
    "Text": _literal("string"),
    "Choice": _literal("string"),
    "Number": _literal("decimal"),
    "Integer": _literal("integer"),
    "Boolean": _literal("boolean"),
}

RELEASE_2_TERMS: Final[Mapping[str, str]] = MappingProxyType(
    {f"{PROCESS_NAMESPACE}{name}": iri.value for name, iri in _RENAMED.items()}
)
"""Each release 2 IRI that 1.0.0 renamed or replaced → its replacement."""


def old_terms() -> Mapping[str, str]:
    """Every old IRI the upgrade rewrites → its replacement: release 2's terms, and the
    classes the ontology renamed since (`renamed_classes.RENAMED_CLASSES`), whose stored type
    references are read as their replacements and whose text is rewritten here."""
    return {**RELEASE_2_TERMS, **renamed_classes.RENAMED_CLASSES}


LITERAL_TYPES: Final = frozenset(
    f"{PROCESS_NAMESPACE}{name}" for name in ("Text", "Choice", "Number", "Integer", "Boolean")
)
"""Release 2's value classes, which 1.0.0 replaces by XML Schema datatypes. Only a declared
type reference means the same afterwards: a class extending one, a property ranging over
one, a shape or a query naming one would turn an entity class into a datatype."""

NOT_MECHANICAL: Final = frozenset(
    f"{PROCESS_NAMESPACE}{name}" for name in ("derivedFrom", "defaultValue", "dataType")
)
"""Replacements that change more than the IRI: `prov:wasDerivedFrom` is broader than the
Workflow-to-Workflow `derivedFrom`; `schema:defaultValue` takes an `rdf:JSON` literal where
`defaultValue` took plain text; and `dmwp:valueType` sits on each `dmwp:TypeAlternative` of
a parameter, one `dmwp:typeAlternative` hop from where `dataType` sat (V22). Only the
derived process graph wrote them, never stored; content naming one is named for its
curators, never rewritten blindly."""


def process_iri(local_name: str) -> str:
    """The IRI a local name has in the process namespace, whether 1.0.0 declares it or not:
    how the upgrade names the old terms it finds."""
    return f"{PROCESS_NAMESPACE}{local_name}"


STEP_DEFINITION_CLASSES: Final = frozenset(
    {
        *(f"{PROCESS_NAMESPACE}{name}" for name in ("Step", "AgentStep", "HumanStep", "ToolStep")),
        *(
            DMWP.term(name).value
            for name in (
                "StepDefinition",
                "AgentStepDefinition",
                "HumanStepDefinition",
                "ToolStepDefinition",
                "ItemVersion",
            )
        ),
    }
)
"""Classes whose members are definitions: release 2 gave them `p-plan:hasInputVar` and
`hasOutputVar`, which 1.0.0 keeps for Workflow steps (VR-4)."""

WORKFLOW_STEP_CLASSES: Final = frozenset(
    {f"{PROCESS_NAMESPACE}StepUse", DMWP.term("WorkflowStep").value}
)
"""Classes whose members keep `p-plan:hasInputVar` and `hasOutputVar` in 1.0.0."""
