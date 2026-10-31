"""Johannes's two step axes (30 Oct 11:35; "Yes", 14:20; WD-1+3): what a step's kind alone says
on them, and whether an LLM carries out part of one step. Whether a placement needs a person is
the planner's (`input_sources.StepPlan.needs_person`), which reads the kinds' table here. Pure.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, Literal

from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.tools import ModelUse

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.process.steps import StepDefinition
    from dmw.content.process.tools import ToolInterface

type StepKind = Literal["agent", "human", "tool", "talk"]
"""A step definition's `kind`."""


@dataclass(frozen=True, slots=True)
class KindAxes:
    """What a step's kind alone says on the two axes."""

    needs_person: bool | None
    """A person answers every step of the kind; `None` where its placement decides."""
    uses_llm: bool
    """An LLM carries out part of every step of the kind; a tool step's own tool's contract
    says it for that step (`uses_llm`), and no tool contract can say yes yet."""


KIND_AXES: Final[Mapping[StepKind, KindAxes]] = MappingProxyType(
    {
        "agent": KindAxes(needs_person=None, uses_llm=True),
        "human": KindAxes(needs_person=True, uses_llm=False),
        "tool": KindAxes(needs_person=None, uses_llm=False),
        "talk": KindAxes(needs_person=True, uses_llm=True),
    }
)
"""The one table of what each step kind implies: a person step's response and a talk step's
request are a person's; an agent's and a talk step's agent is an LLM. The planner
(`StepPlan.needs_person`) and `uses_llm` read it, and the web app is served it, so a kind's
mark and the legend say what the kind implies and a card marks only the rest."""


def uses_llm(definition: StepDefinition, tool: ToolInterface | None) -> bool | None:
    """Whether an LLM carries out part of the step (Johannes, 30 Oct: "agentic ones having
    LLMs as part of it"): what its kind implies (`KIND_AXES`), but for a tool step its pinned
    tool's contract (`model_use`): no tool use writes text with an LLM (`completion` is
    reserved, `tools.parse_tool`), and an embedding model is no LLM. `None` while the tool
    doesn't resolve: unknown, never a guessed no."""
    if isinstance(definition, ToolStepDefinition):
        return None if tool is None else _tool_uses_llm(tool.model_use)
    return KIND_AXES[definition.kind].uses_llm


def _tool_uses_llm(use: ModelUse) -> bool:
    """Each model use, named, so a new one needs its own answer here."""
    match use:
        case ModelUse.NONE | ModelUse.EMBEDDING:
            return False
