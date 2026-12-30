"""`few_shot_examples@1` with accepted annotation sets (workflow-design-proposal.md 0.4,
Annotation mode step 1): a ranking may name `dmw-annotation-set/1` artifacts, and each reaches
the annotate agent as its raw entry with its accepted annotations, never expanded text (L-A:
"the 5 and 3 examples are raw"). The ladder drops the notes, then examples from the end.
Fictional data only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.public.corpus import CorpusDocument, Segment
from dmw.content.public.process import (
    ANNOTATION_SET_SCHEMA,
    ArtifactContent,
    ArtifactMediaType,
    FewShotExamplesSelector,
    RankedExamples,
    ValueKind,
)
from dmw.content.public.project import ProcessItemVersion, ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads.preparation.few_shot_examples import (
    NO_EXAMPLES,
    FewShotExampleReader,
    Ranking,
    example_levels,
    example_units,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.process import ItemSelector

TEXT: Final = "Konrad dux. Monten.\nKonrad de ante diem."
"""A fictional regest, abbreviated as the source writes it: a head, then one subentry."""
DOCUMENT: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("b" * 40))
LABELS: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("c" * 40))
ANNOTATION_SET: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("d" * 40))
CONTENT_VERSION: Final = CollectionVersionRef(
    collection_id=CollectionId.generate(), commit=GitObjectId("e" * 40)
)


def _annotation_set() -> ArtifactContent:
    def mark(quote: str, label: str, note: str = "") -> JsonValue:
        start = TEXT.index(quote)
        return {
            "segment": f"{DOCUMENT}#head",
            "start": start,
            "end": start + len(quote),
            "quote": quote,
            "label": label,
            "note": note,
        }

    return ArtifactContent(
        kind="artifact",
        name="Annotations of 10300115",
        media_type=ArtifactMediaType.JSON,
        schema=ANNOTATION_SET_SCHEMA,
        derived_from=(str(DOCUMENT), str(LABELS)),
        content={
            "document": str(DOCUMENT),
            "label_list": str(LABELS),
            "annotations": [
                mark("Konrad", "person"),
                mark("Monten", "place", note="The town, abbreviated as in the source."),
            ],
        },
    )


def _content() -> ContentModule:
    head = Segment("head", None, 0, TEXT.index("\n"), ())
    subentry = Segment("subentry", 1, TEXT.index("\n") + 1, len(TEXT), ())
    root = Segment("regest", None, 0, len(TEXT), (head, subentry))
    document = CorpusDocument(DOCUMENT.item_id, "10300115", {}, TEXT, root)

    async def resolve_item(
        version: CollectionVersionRef, selector: ItemSelector, kind: ProjectItemKind
    ) -> VersionRef:
        assert version == CONTENT_VERSION
        if kind is ProjectItemKind.ARTIFACT and getattr(selector, "version", None) == str(
            ANNOTATION_SET
        ):
            return ANNOTATION_SET
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, f"No {kind.value} for this selector.")

    async def open_item(reference: VersionRef) -> ProcessItemVersion:
        assert reference == ANNOTATION_SET
        return ProcessItemVersion(reference=reference, content=_annotation_set())

    async def documents_of_set(reference: VersionRef) -> tuple[SimpleNamespace, ...]:
        assert reference == ANNOTATION_SET
        return (SimpleNamespace(reference=DOCUMENT, document=document),)

    return cast(
        "ContentModule",
        SimpleNamespace(
            process_items=SimpleNamespace(resolve_item=resolve_item),
            project_content=SimpleNamespace(open_item=open_item),
            document_annotations=SimpleNamespace(documents_of_set=documents_of_set),
        ),
    )


def _ranked_selector() -> FewShotExamplesSelector:
    return FewShotExamplesSelector(
        kind="few_shot_examples",
        version=1,
        examples=RankedExamples(source="ranking", input="similar"),
        maximum_examples=5,
        include_notes=True,
    )


@pytest.mark.asyncio
async def test_a_ranked_annotation_set_reaches_the_prompt_as_its_raw_entry_and_annotations() -> (
    None
):
    """Spec: 0.4 step 1 and 2: the annotation pool's examples are raw entries with their
    accepted annotations; the agent reads no expanded text (WI-4.2)."""
    ranking = Ranking(
        kind=ValueKind.ITEM_REFS,
        value=[{"ref": str(ANNOTATION_SET), "score": 0.9, "refers_to": "item"}],
        entry=3,
    )

    examples = await FewShotExampleReader(_content()).examples(
        CONTENT_VERSION, _ranked_selector(), ranking
    )
    levels = example_levels(examples, include_notes=True)

    assert [example.reference for example in examples] == [ANNOTATION_SET]
    assert levels[0] == (
        "--- EXAMPLE 1: Annotations of 10300115 ---\n\n"
        "[SOURCE TEXT]\n"
        "[head] Konrad dux. Monten.\n"
        "[subentry.1] Konrad de ante diem.\n\n"
        "[EXPECTED OUTPUT]\n"
        "Annotations:\n"
        '- [head] "Konrad" → person\n'
        '- [head] "Monten" → place (The town, abbreviated as in the source.)\n\n'
        "--- END EXAMPLE 1 ---"
    )
    assert "(The town" not in levels[1]
    assert '- [head] "Monten" → place' in levels[1]
    assert levels[2] == NO_EXAMPLES
    [unit] = example_units(examples)
    assert isinstance(unit, dict)
    assert unit["unit"] == str(ANNOTATION_SET)
    assert unit["text"] == "[head] Konrad dux. Monten.\n[subentry.1] Konrad de ante diem."
