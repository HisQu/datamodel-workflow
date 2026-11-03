"""The flat plan: what flattening a Workflow version gives, read by the runner, `prepare`,
validation and module C (processes.md P-13, ADR-0043 D5, D7). Pure data."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Annotated, Final

from pydantic import StringConstraints

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.steps import StepDefinition
    from dmw.content.process.value_kinds import ValueKind
    from dmw.content.process.workflow_outcomes import OutcomeCondition
    from dmw.content.process.workflows import StepStart, WorkflowRole
    from dmw.kernel.refs import VersionRef

KEY_SEPARATOR: Final = "."
FLAT_STEP_KEY_PATTERN: Final = r"^[a-z][a-z0-9_]{0,62}(\.[a-z][a-z0-9_]{0,62}){0,7}$"
FlatStepKey = Annotated[str, StringConstraints(pattern=FLAT_STEP_KEY_PATTERN)]
"""A step's key in the flattened Workflow, `<outer key>.<inner key>` inside sub-workflows, as
every module that records a step's run names it."""

type DefinitionReader = Callable[[VersionRef], ProcessContent | None]
"""The definition a pinned reference names, or `None` if there is none."""
type PartKinds = Mapping[str, frozenset[ValueKind]]
"""A step's output parts, each with the value kinds it may hold (W-6)."""
type FlatSource = tuple[str, str]
"""(flat key, part) of an earlier flat step, or (`FORK_POINT_STEP`, part)."""


@dataclass(frozen=True, slots=True)
class BindingSite:
    """Where a wire is written, so a problem points at its file (AU-6)."""

    within: str
    """Flat key of the Workflow use whose file holds the binding; "" for the flattened one."""
    path: str
    """Where in that file: `steps.3.definitions.produce.input_bindings.slice`."""

    def described(self) -> str:
        return self.path if not self.within else f"'{self.within}' at {self.path}"


@dataclass(frozen=True, slots=True)
class AbstractOrigin:
    """The abstract step a flat step fills."""

    workflow: VersionRef
    """The Workflow version that places the abstract step."""
    key: str
    """Its key there."""


@dataclass(frozen=True, slots=True)
class FlatStep:
    key: str
    """`<outer key>.<inner key>` inside sub-workflows."""
    step: VersionRef
    definition: StepDefinition
    role: WorkflowRole
    start: StepStart
    input_bindings: Mapping[str, FlatSource]
    """Input slot → (flat key of an earlier step, its part)."""
    enclosing: tuple[str, ...]
    """The flat keys of the sub-workflow uses around it, outermost first."""
    abstract: AbstractOrigin | None = None
    """For a step that fills an abstract step: which one. The view and the graph use it."""
    binding_sites: Mapping[str, BindingSite] = field(default_factory=lambda: MappingProxyType({}))
    """For each input binding: where it is written."""


@dataclass(frozen=True, slots=True)
class ResolvedOutcome:
    """An outcome condition with the flat step and part it reads (ADR-0043 D7)."""

    condition: OutcomeCondition
    """As the Workflow declares it; what reports show."""
    step: str
    """The flat step whose recorded output it reads."""
    part: str
    """That step's part: the export's inner part, or `choice` for a step's choice."""


@dataclass(frozen=True, slots=True)
class FlatTree:
    """A Workflow's steps as one sequence, whether it is saved or a draft."""

    steps: tuple[FlatStep, ...]
    exports: Mapping[str, FlatSource]
    """Export name → (flat key, part); an export of an absent part is left out."""
    sub_workflows: Mapping[str, VersionRef]
    """Flat key of each sub-workflow use, and of each abstract step bound to a Workflow →
    the Workflow version it runs."""
    resolved_outcomes: tuple[ResolvedOutcome, ...] | None
    """What a run must show (W-22), each with the flat step it reads. `None`: the Workflow
    declares none."""
    export_sources: tuple[tuple[BindingSite, FlatSource], ...] = field(default=(), kw_only=True)
    """Every present export of every Workflow of the tree, where it is written and the flat
    step and part it reads, so its validation checks that part exists (ADR-0043 D4)."""

    def step(self, key: str) -> FlatStep | None:
        return next((step for step in self.steps if step.key == key), None)


@dataclass(frozen=True, slots=True)
class FlatWorkflow(FlatTree):
    workflow: VersionRef

    def placement(self, step: FlatStep) -> tuple[VersionRef, str]:
        """The Workflow version that places `step` itself, and its key there: this Workflow
        for a top-level step, else the innermost sub-workflow around it (`dmwp:WorkflowStep`);
        a filled abstract step's is the skeleton that places it."""
        if not step.enclosing:
            return self.workflow, step.key
        around = step.enclosing[-1]
        return self.sub_workflows[around], step.key.removeprefix(f"{around}{KEY_SEPARATOR}")


class Absent:
    """A part of an absent placement: an unbound optional abstract step."""

    __slots__ = ()
