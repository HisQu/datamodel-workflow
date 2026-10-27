"""`few_shot_examples@1`: few-shot example items for a prompt or a tool (vector-search.md
V-7, Q-69).

The examples come from one of three sources, read at exact versions:

- `ranking`: the `item_refs` an earlier step recorded (a similarity search), best first,
  each reference once. Each must be a few-shot example version the project's content can
  read (its own, or a library it pins); the recorded version is read as it is, so a rerun
  shows the same examples (V-6).
- `tags`: the examples in the project's own content at the Thread's bound version that
  carry every tag, in creation order (examples of pinned libraries are not listed).
- `items`: these examples, floating or pinned, in this order.

At most `maximum_examples` are kept. As text each is a block in v1's example format
(`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/knowledge/examples.py`):
its input text, its expected output graph as Turtle and, if asked, its notes. Built
provisionally, awaiting acceptance (Q-69 asks Johannes to confirm the format). The
reduction ladder drops the notes, then examples from the end, down to none. As a tool
input value it is `text_units`: one unit per example, `unit` its `VersionRef`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from pydantic import TypeAdapter, ValidationError

from dmw.content.public.process import (
    FewShotExamplesSelector,
    PinnedExamples,
    PinnedItemSelector,
    RankedExamples,
    RankedReference,
    ValueKind,
)
from dmw.content.public.project import FewShotExampleVersion, ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef
from dmw.threads.preparation.rendering import text_unit
from dmw.threads.preparation.turn_inputs import missing_input, slot_value

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.process import (
        AgentStepDefinition,
        ItemSelector,
        SelectorSource,
        TaggedExamples,
    )
    from dmw.content.public.project import FewShotExampleContent
    from dmw.kernel.refs import CollectionVersionRef
    from dmw.threads.preparation.turn_inputs import InputContext

LISTING_PAGE_SIZE: Final = 200
NO_EXAMPLES: Final = "(No examples.)"
_RANKING: Final = TypeAdapter(tuple[RankedReference, ...])


@dataclass(frozen=True, slots=True)
class Ranking:
    """The `item_refs` value bound to a ranked source, and the entry it came from."""

    kind: ValueKind
    value: JsonValue
    entry: int


def ranking_for(
    context: InputContext, step: AgentStepDefinition, source: SelectorSource
) -> Ranking | None:
    """The ranking a `few_shot_examples` selector's ranked source reads from its input
    slot; `None` for other selectors, or when an optional slot has no output yet."""
    selector = source.selector
    if not isinstance(selector, FewShotExamplesSelector) or not isinstance(
        selector.examples, RankedExamples
    ):
        return None
    slot = selector.examples.input
    bound = slot_value(context, slot)
    if bound is None:
        declared = step.inputs.get(slot)
        if declared is not None and declared.required:
            raise missing_input(slot, "A required input of the step has no output yet.")
        return None
    kind, value, entry = bound
    return Ranking(kind=kind, value=value, entry=entry)


@dataclass(frozen=True, slots=True)
class FewShotExample:
    reference: VersionRef
    content: FewShotExampleContent


@final
class FewShotExampleReader:
    """Reads the examples a `few_shot_examples` selector names, at exact versions."""

    __slots__ = ("_content",)

    def __init__(self, content: ContentModule) -> None:
        self._content = content

    async def examples(
        self,
        version: CollectionVersionRef,
        selector: FewShotExamplesSelector,
        ranking: Ranking | None,
    ) -> tuple[FewShotExample, ...]:
        source = selector.examples
        if isinstance(source, RankedExamples):
            references = await self._ranked(version, source, ranking, selector.maximum_examples)
        elif isinstance(source, PinnedExamples):
            references = [
                await self._resolve(version, item)
                for item in source.items[: selector.maximum_examples]
            ]
        else:
            references = await self._tagged(version, source, selector.maximum_examples)
        return tuple([await self._open(reference) for reference in references])

    async def _ranked(
        self,
        version: CollectionVersionRef,
        source: RankedExamples,
        ranking: Ranking | None,
        maximum: int,
    ) -> list[VersionRef]:
        if ranking is None:
            return []
        if ranking.kind is not ValueKind.ITEM_REFS:
            raise _ranking_invalid(
                source.input, f"The input holds '{ranking.kind}', not item_refs."
            )
        try:
            ranked = _RANKING.validate_python(ranking.value)
        except ValidationError as error:
            raise _ranking_invalid(source.input, "The input is not a ranking.") from error
        references: list[VersionRef] = []
        for ref in dict.fromkeys(hit.ref for hit in ranked):
            if len(references) >= maximum:
                break
            try:
                reference = VersionRef.parse(ref)
            except DmwError as error:
                raise _ranking_invalid(
                    source.input, f"'{ref}' is not a few-shot example version."
                ) from error
            references.append(
                await self._resolve(version, PinnedItemSelector(version=str(reference)))
            )
        return references

    async def _tagged(
        self, version: CollectionVersionRef, source: TaggedExamples, maximum: int
    ) -> list[VersionRef]:
        wanted = frozenset(source.tags)
        found: list[VersionRef] = []
        project_content = self._content.project_content
        offset = 0
        while len(found) < maximum:
            page = await project_content.list_items(version, offset=offset, limit=LISTING_PAGE_SIZE)
            for item in page.items:
                if item.kind is not ProjectItemKind.FEW_SHOT_EXAMPLE or len(found) >= maximum:
                    continue
                opened = await project_content.open_item(item.reference)
                if (
                    isinstance(opened, FewShotExampleVersion)
                    and wanted <= set(opened.content.tags)
                    and not await self._content.ontology.retired_terms_in(
                        version, opened.content.output_turtle
                    )  # one that uses a retired term is not eligible (V-7, Q-OS-5 d)
                ):
                    found.append(item.reference)
            offset += len(page.items)
            if not page.items or offset >= page.total_item_count:
                break
        return found

    async def _resolve(self, version: CollectionVersionRef, item: ItemSelector) -> VersionRef:
        """A few-shot example of the Thread's project content; refuses anything else."""
        return await self._content.process_items.resolve_item(
            version, item, ProjectItemKind.FEW_SHOT_EXAMPLE
        )

    async def _open(self, reference: VersionRef) -> FewShotExample:
        opened = await self._content.project_content.open_item(reference)
        if not isinstance(opened, FewShotExampleVersion):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The reference names no few-shot example.",
                details={"resource_kind": "item", "reference": str(reference)},
            )
        return FewShotExample(reference=reference, content=opened.content)


def example_levels(examples: tuple[FewShotExample, ...], *, include_notes: bool) -> tuple[str, ...]:
    """Level 0 with notes, if asked; then without notes; then one example fewer per level,
    down to none."""
    without_notes = tuple(
        render_examples(examples[:count], notes=False) for count in range(len(examples), -1, -1)
    )
    if not include_notes:
        return without_notes
    return (render_examples(examples, notes=True), *without_notes)


def render_examples(examples: tuple[FewShotExample, ...], *, notes: bool) -> str:
    if not examples:
        return NO_EXAMPLES
    return "\n\n".join(
        _example_block(index, example.content, notes=notes)
        for index, example in enumerate(examples, start=1)
    )


def _example_block(index: int, example: FewShotExampleContent, *, notes: bool) -> str:
    parts = [
        f"--- EXAMPLE {index}: {example.name} ---",
        f"[SOURCE TEXT]\n{example.input_text.strip()}",
        f"[EXPECTED OUTPUT]\nTurtle:\n```ttl\n{example.output_turtle.strip()}\n```",
    ]
    if notes and example.notes.strip():
        parts.append(f"[NOTES]\n{example.notes.strip()}")
    parts.append(f"--- END EXAMPLE {index} ---")
    return "\n\n".join(parts)


def example_units(examples: tuple[FewShotExample, ...]) -> list[JsonValue]:
    """`text_units`: one unit per example, its `VersionRef` and its input text."""
    return [text_unit(str(example.reference), example.content.input_text) for example in examples]


def _ranking_invalid(slot: str, message: str) -> DmwError:
    return DmwError(
        ErrorCode.DEFINITION_INVALID,
        f"The few-shot examples' ranking cannot be read: {message}",
        details={"slot": slot},
    )
