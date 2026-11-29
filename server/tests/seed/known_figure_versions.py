"""The annual-report starter's known figure quoted from its chapter, in four data model
versions (I-216; ADR-0045 D2, D4, D11): the right figure with its quote, a wrong quote, the
figure without its amount, and the repair. Each version replaces the prepared layer's
known-figure example; the passage is the project's own, named here as a project's people
would name it in their report (D9). The starter test and the sandbox walk's world both use
them. Fictional company and figures only."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.domain.project_items import FewShotExampleVersion
from dmw.content.public.project import ReplaceItem
from dmw.kernel.ids import ItemId
from tests.seed.annual_reports_files import PREPARED_DIRECTORY, layer_items
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import FewShotExampleContent
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import CollectionVersionRef

KNOWN_FIGURE_EXAMPLE: Final = ItemId.parse("01a1f4e2-8aec-74e9-b49b-2c5d4c9d225d")
CHAPTER: Final = "fabelwerk-2025-de/1.4"
"""Fabelwerk's management report on research and development, 2025, which says the figure."""
PASSAGE: Final = "paragraph.3"
"""The chapter's paragraph with "Die Zugänge zu den aktivierten Entwicklungskosten betrugen
640 Mio. €"."""
AMOUNT: Final = "ia:amount 640.0 ; "


class KnownFigureVersion(StrEnum):
    """The four versions, in the order they are merged."""

    QUOTED = "quoted"
    MISQUOTED = "misquoted"
    WITHOUT_AMOUNT = "without-amount"
    REPAIRED = "repaired"


def known_figure_example(version: KnownFigureVersion, passage: str) -> FewShotExampleContent:
    """The prepared example at `version`, quoted from `passage` (a `SegmentRef`)."""
    (item,) = (
        item
        for item in layer_items(PREPARED_DIRECTORY)
        if item.version.reference.item_id == KNOWN_FIGURE_EXAMPLE
    )
    assert isinstance(item.version, FewShotExampleVersion)
    prepared = item.version.content
    assert AMOUNT in prepared.output_turtle
    quote, output = prepared.input_text, prepared.output_turtle
    if version is KnownFigureVersion.MISQUOTED:
        quote = quote.replace("640 Mio.", "650 Mio.")
    if version is KnownFigureVersion.WITHOUT_AMOUNT:
        output = output.replace(AMOUNT, "")
    return prepared.model_copy(
        update={"source": passage, "input_text": quote, "output_turtle": output}
    )


async def merge_known_figure_versions(
    content: ContentModule, project: ProjectId, passage: str, actor: UserId
) -> dict[KnownFigureVersion, CollectionVersionRef]:
    """Each version merged in turn into `project`, whose data model is the starter's; the
    data model version each merge made. Merged as a trusted seed writes, without the review's
    merge rules, so the faulty versions exist for their verdicts to be read."""
    versions: dict[KnownFigureVersion, CollectionVersionRef] = {}
    for version in KnownFigureVersion:
        view = await content.project_change_sets.propose_change_set(
            project_id=project,
            title=f"The known figure: {version.value}",
            edits=[ReplaceItem(KNOWN_FIGURE_EXAMPLE, known_figure_example(version, passage))],
            actor=actor,
            admit_pins=admit_any_pins,
        )
        await content.change_sets.merge_change_set(
            view.record.change_set_id, reviewed_head=view.diff.head, actor=actor, reason="Seed."
        )
        versions[version] = await content.project_content.latest_version(project)
    return versions
