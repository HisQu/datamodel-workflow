"""Talk steps: a person talks with the agent of a reviewed agent step, in that step's own
session (F105; workflows.md, As built: talk with the agent).

A review step that confirms or edits an agent step's output (`review_output`) may name a
talk step. While the review waits, the person sends what they changed and a request; the
agent of the reviewed step answers in its own session and submits a new output, which
updates the reviewed item. The talk step pins only the prompt that frames this follow-up:
the attached agent step's tools, output contract and limits apply, so one talk step fits
any review. Its run is a run of the reviewed agent step, never a Workflow step of its own.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final, Literal

from dmw.content.process.declarations.model import DeclaredInputs, DeclaredOutputs
from dmw.content.process.definition_values import (
    DefinitionModel,
    DefinitionText,
    ItemName,
    VersionRefText,
)
from dmw.content.process.lifecycle import OptionalLifecycle
from dmw.content.process.translations import Translations
from dmw.content.process.vocabulary_types import KindOf, ProjectTypes, StepDerivation

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.process.step_inputs import InputSlot
    from dmw.content.process.value_kinds import ValueKind

TALK_CHANGES_PLACEHOLDER: Final = "changes"
"""What the review changed in the agent's output, rendered by the server."""
TALK_REQUEST_PLACEHOLDER: Final = "request"
"""The person's request to the agent."""
TALK_PLACEHOLDERS: Final = frozenset({TALK_CHANGES_PLACEHOLDER, TALK_REQUEST_PLACEHOLDER})
"""A talk step's prompt has exactly these placeholders."""


class TalkStepDefinition(DefinitionModel):
    kind: Literal["talk"]
    name: ItemName
    description: DefinitionText
    translations: Translations = None
    prompt: VersionRefText
    """The prompt version that frames the follow-up, pinned (W-5); its placeholders are
    exactly `changes` and `request`."""
    lifecycle: OptionalLifecycle = None
    """`None` is active (process-governance.md PG-6)."""
    types: ProjectTypes = None
    """Classes of the project's vocabulary this step is (processes.md P-18)."""
    kind_of: KindOf = None
    """The more general item this one is a kind of (P-19); `None` for none."""
    derived_from: StepDerivation = None
    """The exact step versions this one was derived from (P-16); `None` for none."""
    declared_inputs: DeclaredInputs = None
    """Always none: the review gives the changes and the person the request."""
    declared_outputs: DeclaredOutputs = None
    """Always none: the output is the reviewed agent step's."""

    def slots(self) -> Mapping[str, InputSlot]:
        return MappingProxyType({})

    def output_part_kinds(self) -> Mapping[str, frozenset[ValueKind]]:
        return MappingProxyType({})
