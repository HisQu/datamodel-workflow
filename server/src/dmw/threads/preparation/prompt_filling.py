"""Filling an agent step's prompt (threads.md T-4 steps 1 to 3; workflows.md W-4): the run's
values fitted to the step's inputs, each placeholder filled from its selector or input,
compaction to the step's budget, the template rendered. The one fill a turn sends and a read
of its parts shows before the step runs (F148), so what a person reviews is what it sends.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, final

from dmw.content.public.item_reads import item_read_inputs, item_read_selector, selector_inputs
from dmw.content.public.process import InputSource, SelectorSource, step_declarations
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import UserId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.turn_entries import PlaceholderUse
from dmw.threads.preparation.compaction import compact
from dmw.threads.preparation.few_shot_examples import ranking_for
from dmw.threads.preparation.prompt_parts import (
    FilledPart,
    PromptPart,
    PromptParts,
    refused_inputs,
    unfilled_part,
)
from dmw.threads.preparation.turn_inputs import (
    InputContext,
    fitted_inputs,
    fitted_values,
    input_text,
    render_template,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.process import AgentStepDefinition, Selector
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView, WorkflowOutline
    from dmw.threads.domain.turn_entries import CompactionReport
    from dmw.threads.preparation.selector_reads import SelectorReader, Subject
    from dmw.threads.preparation.turn_builder import TurnPlan
    from dmw.threads.preparation.turn_policy import PreparationPolicy


@dataclass(frozen=True, slots=True)
class FilledPrompt:
    text: str
    uses: tuple[PlaceholderUse, ...]
    """How each placeholder was filled, at the reduction level compaction chose."""
    label_lists: Mapping[str, VersionRef]
    """For each label list placeholder: the version it resolved to."""
    input_entries: tuple[int, ...]
    compaction: CompactionReport
    values: Mapping[str, JsonValue]
    """The run's values as fitted to the step's inputs."""


@final
class PromptFiller:
    __slots__ = ("_content", "_policy", "_selectors")

    def __init__(
        self, content: ContentModule, selectors: SelectorReader, policy: PreparationPolicy
    ) -> None:
        self._content = content
        self._selectors = selectors
        self._policy = policy

    async def fill(
        self,
        view: PathView,
        outline: WorkflowOutline | None,
        path: Sequence[ThreadEntry],
        plan: TurnPlan,
        step: AgentStepDefinition,
    ) -> FilledPrompt:
        """The step's prompt as its turn sends it; raises the first problem."""
        inputs = step_declarations(step, None).inputs
        given = plan.input_values
        values = await fitted_values(self._content, step, inputs, plan, view=view, outline=outline)
        plan = replace(plan, input_values=values)
        subject = await self._selectors.subject(view.bindings)
        context = InputContext(view=view, outline=outline, path=path, plan=plan)
        filled = {
            name: await self._fill_part(
                name, source, context, subject, step, read_from=_read_from(source, given, values)
            )
            for name, source in step.placeholders.items()
        }
        text, levels, compaction = await self._rendered(step, filled)
        return FilledPrompt(
            text=text,
            uses=tuple(
                part.use.model_copy(update={"reduction_level": levels.get(name, 0)})
                for name, part in filled.items()
            ),
            label_lists={
                name: part.label_list
                for name, part in filled.items()
                if part.label_list is not None
            },
            input_entries=tuple(
                sorted(
                    {
                        entry
                        for part in filled.values()
                        if (entry := part.use.input_entry) is not None
                    }
                )
            ),
            compaction=compaction,
            values=values,
        )

    async def parts(
        self,
        view: PathView,
        outline: WorkflowOutline | None,
        path: Sequence[ThreadEntry],
        plan: TurnPlan,
        step: AgentStepDefinition,
    ) -> PromptParts:
        """Each part the step's prompt fills itself, and the prompt, as `fill` would fill
        them now (F148). A part whose input has no value or output yet waits; one that
        fails otherwise carries the run's problem. The prompt is `None` while a part can't
        be filled. Writes nothing."""
        inputs = step_declarations(step, None).inputs
        refused: DmwError | None
        try:
            values, refused = await fitted_inputs(
                self._content, step, inputs, plan, view=view, outline=outline
            )
        except DmwError as error:
            # A picked item the Run can't read refuses its values as a whole (Sol r2 N1): every
            # input part carries it; the selectors still fill.
            refused, refused_here = error, frozenset(entry.name for entry in inputs)
        else:
            plan = replace(plan, input_values=values)
            # A value that doesn't fit, or a required one missing, leaves its own part unfilled.
            refused_here = refused_inputs(refused)
        subject = await self._selectors.subject(view.bindings)
        context = InputContext(view=view, outline=outline, path=path, plan=plan)
        input_of = _inputs_read(step)
        # A part that shows an input's content goes with that input's card (#231); only the
        # inputs it reads refuse it.
        types = await self._content.process_contracts.type_model(
            CollectionVersionRef.parse(view.bindings.content_version)
        )
        shown_with = {**selector_inputs(step, types), **input_of}
        filled: dict[str, FilledPart] = {}
        unfilled: dict[str, PromptPart] = {}
        for name, source in step.placeholders.items():
            try:
                if refused is not None and input_of.get(name) in refused_here:
                    raise refused
                filled[name] = await self._fill_part(name, source, context, subject, step)
            except DmwError as error:
                unfilled[name] = unfilled_part(name, source, shown_with.get(name), error)
        levels: Mapping[str, int] = {}
        prompt: str | None = None
        if not unfilled and refused is None:
            prompt, levels, _ = await self._rendered(step, filled)
        return PromptParts(
            prompt=prompt,
            parts=tuple(
                unfilled[name]
                if name in unfilled
                else filled[name].part(levels.get(name, 0), shown_with.get(name))
                for name, source in step.placeholders.items()
            ),
        )

    async def _rendered(
        self, step: AgentStepDefinition, filled: Mapping[str, FilledPart]
    ) -> tuple[str, Mapping[str, int], CompactionReport]:
        """The template filled at the levels compaction chose for the step's budget."""
        prompt = await self._content.process_items.open_prompt(VersionRef.parse(step.prompt))
        template = prompt.template()
        texts = {name: part.texts for name, part in filled.items()}
        levels, compaction = compact(
            step.context_compaction,
            {name: len(part) for name, part in texts.items()},
            lambda chosen: render_template(template, texts, chosen),
            characters_per_token=self._policy.characters_per_token,
            exempt_characters=sum(part.exempt_characters for part in filled.values()),
        )
        return render_template(template, texts, levels), levels, compaction

    async def _fill_part(  # noqa: PLR0913 - one placeholder, then what it read from by keyword
        self,
        name: str,
        source: SelectorSource | InputSource,
        context: InputContext,
        subject: Subject | None,
        step: AgentStepDefinition,
        *,
        read_from: tuple[str, ...] = (),
    ) -> FilledPart:
        """One placeholder's text at each reduction level, and how it was filled; `read_from`:
        the version an input's value was read in place of (`_read_from`)."""
        if isinstance(source, SelectorSource):
            ranking = ranking_for(context, step, source)
            plan = context.plan
            rendered = await self._selectors.render(
                _selector_read(name, source, step, plan.input_values),
                context.view.bindings,
                subject,
                ranking,
                project_id=plan.project_id,
                # Who asked for the turn, or views its preview; else the Run's host now.
                reader=UserId.parse(plan.requested_by or context.view.host),
            )
            return FilledPart(
                texts=rendered.levels,
                use=PlaceholderUse(
                    placeholder=name,
                    source="selector",
                    selector_kind=source.selector.kind,
                    selector_version=source.selector.version,
                    references_read=rendered.references_read,
                    input_entry=ranking.entry if ranking is not None else None,
                    reduction_level=0,
                ),
                label_list=rendered.resolved,
                kept=rendered.kept,
                exempt_characters=rendered.exempt_characters,
            )
        text, entry = input_text(
            context, slot=source.input, required=step.inputs[source.input].required
        )
        return FilledPart(
            texts=(text,),
            use=PlaceholderUse(
                placeholder=name,
                source="input",
                selector_kind=None,
                selector_version=None,
                references_read=read_from,
                input_entry=entry,
                reduction_level=0,
            ),
            label_list=None,
        )


def _read_from(
    source: SelectorSource | InputSource,
    given: Mapping[str, JsonValue],
    values: Mapping[str, JsonValue],
) -> tuple[str, ...]:
    """The version a person picked for the input a placeholder reads, where the server read
    what it names in its place (an item, F38; an annotation set, #230): what the text came
    from, and what a retry gives again (`retry_basis`). None for any other value."""
    if not isinstance(source, InputSource):
        return ()
    picked = given.get(source.input)
    if not isinstance(picked, str) or values.get(source.input) == picked:
        return ()
    try:
        return (str(VersionRef.parse(picked)),)
    except DmwError:
        return ()


def _inputs_read(step: AgentStepDefinition) -> Mapping[str, str]:
    """The step input each placeholder reads, by placeholder: an input's own, and the input a
    part read from one project item takes (Q1 option A)."""
    reads = {read.placeholder: name for name, read in item_read_inputs(step).items()}
    inputs = {
        name: source.input
        for name, source in step.placeholders.items()
        if isinstance(source, InputSource)
    }
    return {**reads, **inputs}


def _selector_read(
    name: str,
    source: SelectorSource,
    step: AgentStepDefinition,
    values: Mapping[str, JsonValue],
) -> Selector:
    """The placeholder's selector, reading the item version a run's value or a Workflow
    default gives its input instead of its own target (Q1 option A). A Workflow default comes
    in only where the project assigns nothing to the role (module B's plan, 3 Nov, 09:40). A
    run's value was read as an item of the Run's content version (`_items_read`); a default
    names only what the project may name, as its write admits each pin (`pin_admission`)."""
    for input_name, read in item_read_inputs(step).items():
        if read.placeholder != name or input_name not in values:
            continue
        return item_read_selector(read, input_name, values[input_name])
    return source.selector
