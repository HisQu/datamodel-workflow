"""What an agent step's prompt fills itself, read before the step runs (F148; Johannes, 2 Nov:
"Same as reviwing them beofre the step goes"): each placeholder with the text its turn would
send now, and the prompt as filled. The turn builder fills both through one path, so what a
person reviews is what the step sends (`TurnBuilder.prompt_parts`); this module holds the
parts and the rule for one that can't be filled yet."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.public.process import DisabledCode, InputSource, SelectorSource
from dmw.kernel.error_codes import ErrorCode
from dmw.threads.domain.turn_entries import PlaceholderUse, RecordedProblem

if TYPE_CHECKING:
    from dmw.kernel.errors import DmwError
    from dmw.kernel.refs import VersionRef


@dataclass(frozen=True, slots=True)
class PromptPart:
    """One placeholder of the step's prompt, as its turn would fill it now."""

    use: PlaceholderUse
    """How it is filled: by which selector or input, reading what, at which reduction level."""
    input: str | None
    """The step input whose content it shows: the one an `input` placeholder or an item read
    takes, the subject's binding for its text, the ranking's input for its examples
    (`selector_inputs`); `None` for another selector."""
    text: str | None
    """Its text as the prompt would hold it; `None` while it can't be filled."""
    problem: RecordedProblem | None
    """Why it can't be filled, as the run would fail; `None` while it only waits for its
    input's value or an earlier step's output."""
    references_shown: tuple[str, ...] = ()
    """Of what it read (`use.references_read`), the versions its text holds at the level
    compaction chose: fewer examples where the prompt had to shrink (#230/#231 review R2-05)."""


@dataclass(frozen=True, slots=True)
class PromptParts:
    prompt: str | None
    """The prompt as its turn would send it; `None` while a part can't be filled."""
    parts: tuple[PromptPart, ...]
    """In the step's placeholder order."""


@dataclass(frozen=True, slots=True)
class FilledPart:
    """One placeholder filled, as a turn and a read of its parts share it."""

    texts: tuple[str, ...]
    """The text at each reduction level, level 0 first."""
    use: PlaceholderUse
    label_list: VersionRef | None
    """For a label list selector: the version it resolved to."""
    kept: tuple[int, ...] | None = None
    """How many of the references read the text at each level holds; `None`: all of them."""
    exempt_characters: int = 0
    """What its text names, not carries, which the budget doesn't measure (`RenderedSelector`)."""

    def part(self, level: int, input_name: str | None) -> PromptPart:
        """The part at the reduction level compaction chose; `input_name`, the step input it
        reads, if any."""
        read = self.use.references_read
        return PromptPart(
            use=self.use.model_copy(update={"reduction_level": level}),
            input=input_name,
            text=self.texts[level],
            problem=None,
            references_shown=read if self.kept is None else read[: self.kept[level]],
        )


def unfilled_part(
    name: str, source: SelectorSource | InputSource, input_name: str | None, error: DmwError
) -> PromptPart:
    """A placeholder its fill refused: it waits for its input's value or an earlier step's
    output (`missing_input`), or for values given to another input to fit; any other refusal
    is the problem its run would fail with."""
    selector = source.selector if isinstance(source, SelectorSource) else None
    slot = input_name
    return PromptPart(
        use=PlaceholderUse(
            placeholder=name,
            source="selector" if selector is not None else "input",
            selector_kind=selector.kind if selector is not None else None,
            selector_version=selector.version if selector is not None else None,
            references_read=(),
            input_entry=None,
            reduction_level=0,
        ),
        input=slot,
        text=None,
        problem=None if _waits(error, slot) else RecordedProblem.of(error),
    )


def refused_inputs(error: DmwError | None) -> frozenset[str]:
    """The step inputs a refusal of a run's values names (`input_values.<input>`)."""
    problems = error.details.get("problems") if error is not None else None
    if not isinstance(problems, list):
        return frozenset()
    fields = (problem.get("field") for problem in problems if isinstance(problem, dict))
    prefix = "input_values."
    return frozenset(
        field[len(prefix) :]
        for field in fields
        if isinstance(field, str) and field.startswith(prefix)
    )


def _waits(error: DmwError, slot: str | None) -> bool:
    if error.details.get("resource_kind") == "input":
        return True
    problems = error.details.get("problems")
    if error.code is not ErrorCode.INVALID_VALUE or not isinstance(problems, list):
        return False
    own = [
        problem
        for problem in problems
        if isinstance(problem, dict) and problem.get("field") == f"input_values.{slot}"
    ]
    return all(problem.get("rule") == DisabledCode.MISSING_INPUT.value for problem in own)
