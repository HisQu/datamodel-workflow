"""Which `dmwp:pins` statement states each exact version an item names: one table from a
reference field to its pin property and the node that holds it (audit D1 (a), built
provisionally, awaiting acceptance).

The references are `definition_references`'s, the one reading of what a definition depends on
that runs, upgrades and discovery use, so the graph pins exactly what a run may read. It reads
`possible_pins`, every version the item could name whatever the data types, so the triples
still depend on the version alone and stay cached per blob (`item_triples.py`). Lineage
(`derived_from`, `kind_of`) is no pin: `item_triples.py` states it as derivation and
specialisation. A reference field this table does not know is a defect of the table, and the
writer says so rather than drop the pin. Pure."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

from dmw.content.process.definition_references import ReferencePurpose, possible_pins
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.skills import SkillContent
from dmw.content.process.workflows import WorkflowContent
from dmw.kernel.instance_iris import workflow_step_of
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.graph.version_triples import VersionTriples
    from dmw.kernel.instance_iris import InstanceIris
    from dmw.kernel.rdf import Iri

type _Holder = Callable[[Iri, ProcessContent, re.Match[str]], Iri]


def _the_version(subject: Iri, _content: ProcessContent, _match: re.Match[str]) -> Iri:
    return subject


def _placement(subject: Iri, content: ProcessContent, match: re.Match[str]) -> Iri:
    """The workflow step that places the definition (`steps.<n>`)."""
    if not isinstance(content, WorkflowContent):
        raise _unknown(match.string)
    return workflow_step_of(subject, content.steps[int(match["step"])].key)


def _definition_binding(subject: Iri, content: ProcessContent, match: re.Match[str]) -> Iri:
    """A sub-workflow placement's binding of one abstract step (ADR-0043 D8)."""
    return _placement(subject, content, match).child("definitions", match["key"])


def _input_source(subject: Iri, _content: ProcessContent, match: re.Match[str]) -> Iri:
    """The input source of a placeholder or input a selector fills (`binding_triples.py`)."""
    return subject.child("bindings", match["name"])


def _bundled_file(subject: Iri, content: ProcessContent, match: re.Match[str]) -> Iri:
    """The input source of a skill's bundled artifact, keyed by its path (`item_triples.py`)."""
    if not isinstance(content, SkillContent):
        raise _unknown(match.string)
    return subject.child("bindings", quote(content.files[int(match["file"])].path, safe=""))


@dataclass(frozen=True, slots=True)
class _PinField:
    pattern: re.Pattern[str]
    property: Iri
    holder: _Holder


def _field(pattern: str, pin_property: Iri, holder: _Holder) -> _PinField:
    return _PinField(re.compile(pattern), pin_property, holder)


_SELECTED: Final = r"\.selector\.(?:[^.]+\.)*?version"
PIN_FIELDS: Final = (
    _field(r"steps\.(?P<step>\d+)\.(?:step|workflow)", DMWP.term("usesDefinition"), _placement),
    _field(
        r"steps\.(?P<step>\d+)\.definitions\.(?P<key>[^.]+)\.definition",
        DMWP.term("bindsDefinition"),
        _definition_binding,
    ),
    _field(r"definition\.prompt", DMWP.term("usesPrompt"), _the_version),
    _field(r"definition\.agent_instructions", DMWP.term("usesAgentInstructions"), _the_version),
    _field(r"definition\.skills\.\d+\.skill", DMWP.term("usesSkill"), _the_version),
    _field(r"definition\.response\.talk", DMWP.term("offersTalk"), _the_version),
    _field(r"definition\.(?:tool|tools\.item_tools\.\d+)", DMWP.term("usesTool"), _the_version),
    _field(r"files\.\d+\.tool", DMWP.term("usesTool"), _the_version),
    _field(
        rf"definition\.(?:placeholders|inputs)\.(?P<name>[^.]+){_SELECTED}",
        DMWP.term("bindsVersion"),
        _input_source,
    ),
    _field(r"files\.(?P<file>\d+)\.artifact\.version", DMWP.term("bindsVersion"), _bundled_file),
    _field(
        r"(?:definition\.)?declared_inputs\.\d+\.default(?:\.\d+)?(?:\.ref)?",
        DMWP.term("usesDefaultValue"),
        _the_version,
    ),
)
"""Each reference field, by its path as `possible_pins` names it, with its pin property and
the node that states it: the version itself, a workflow step, a definition binding or an
input source."""


def pin_statements(
    triples: VersionTriples, subject: Iri, content: ProcessContent, iris: InstanceIris
) -> None:
    """Each exact version `content` names, as the pin its field says, from the node that holds
    it, and the pinned version's `dmwp:versionOf`."""
    for path, text in possible_pins(content, purpose=ReferencePurpose.RUN):
        pin_field, match = _pin_field(path)
        reference = VersionRef.parse(text)
        target = iris.item_version(reference)
        holder = pin_field.holder(subject, content, match)
        triples.add(holder, pin_field.property, target)
        triples.add(target, DMWP.term("versionOf"), iris.item(reference.item_id))


def _pin_field(path: str) -> tuple[_PinField, re.Match[str]]:
    for pin_field in PIN_FIELDS:
        match = pin_field.pattern.fullmatch(path)
        if match is not None:
            return pin_field, match
    raise _unknown(path)


def _unknown(path: str) -> LookupError:
    return LookupError(f"no pin property for the reference field {path} (pin_triples.PIN_FIELDS)")
