"""Reuse warnings travel through the ordinary conflict-check lifecycle."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.content.conflicts.duplicates import possible_duplicates
from dmw.content.process.discovery.ranking import DiscoverableItem
from dmw.content.process.tools import parse_tool
from dmw.content.public.process import PromptContent
from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.content.public.reviews import ConflictLevel, FindingKind
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from tests.content.process.test_process_item_formats import TOOL_FILE
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from tests.content.in_memory_records import InMemoryContentRecords


def _item(name: str, digest: str, executable: str | None = None) -> DiscoverableItem:
    return DiscoverableItem(
        VersionRef(ItemId.generate(), GitObjectId("a" * 40)),
        ProjectItemKind.TOOL,
        name,
        "",
        {},
        digest,
        executable,
    )


def test_duplicate_reasons_thresholds_kind_and_creation_only() -> None:
    existing = _item("Expand abbreviations", "one", "script")
    identical = _item(existing.name, "one")
    same_script = _item("Prepare text", "two", "script")
    similar = _item("Expand abbreviations documents", "three")
    unrelated = _item("Export ontology", "four")
    findings = possible_duplicates(
        [existing], [existing, identical, same_script, similar, unrelated], threshold=0.8
    )
    own = {
        finding.item.name: finding
        for finding in findings
        if finding.item is not None and finding.via == existing.reference
    }
    assert own[identical.name].message == "identical to Expand abbreviations"
    assert own[identical.name].level is ConflictLevel.CHECK
    assert own[same_script.name].level is ConflictLevel.CHECK
    assert own[similar.name].level is ConflictLevel.INFO
    assert "consider reusing or extending" in (own[similar.name].message or "")
    assert unrelated.name not in own
    assert possible_duplicates([existing], [existing], threshold=0.8) == ()
    assert possible_duplicates([existing], [existing, similar], threshold=0.81) == ()
    described = replace(existing, description="Expand abbreviations in documents")
    renamed = replace(unrelated, description=described.description)
    assert (
        possible_duplicates([described], [described, renamed], threshold=0.85)[0].level
        is ConflictLevel.INFO
    )
    different_kind = replace(identical, kind=ProjectItemKind.STEP)
    assert possible_duplicates([existing], [existing, different_kind], threshold=0.8) == ()


@pytest.mark.asyncio
async def test_actual_digests_prompts_tools_and_stored_review_findings(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
) -> None:
    content = content_module
    project, actor = ProjectId.generate(), UserId.generate()
    prompt = PromptContent(kind="prompt", name="Summarise", text="Read   this entry.\n")
    tool = parse_tool(TOOL_FILE.encode()).content
    base = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Reusable library",
        actor=actor,
        edits=[CreateItem(prompt), CreateItem(tool)],
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        base.record.change_set_id, reviewed_head=base.diff.head, actor=actor, reason="Library."
    )
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Potential duplicates",
        actor=actor,
        edits=[
            CreateItem(prompt),
            CreateItem(
                prompt.model_copy(update={"name": "Read entry", "text": "read this entry."})
            ),
            CreateItem(
                tool.model_copy(update={"name": "prepare_units", "description": "Prepare units."})
            ),
            CreateItem(PromptContent(kind="prompt", name="Export graph", text="Export triples.")),
        ],
        admit_pins=admit_any_pins,
    )
    run = await content_records.conflict_checks.latest_for(
        view.record.change_set_id, view.diff.head
    )
    assert run is not None
    findings = [
        finding
        for finding in run.outcome.findings
        if finding.kind is FindingKind.POSSIBLE_DUPLICATE
    ]
    assert len(findings) == 4  # renamed prompt matches both the old and the new identical prompt
    assert all(
        finding.level is ConflictLevel.CHECK and finding.via is not None for finding in findings
    )
    assert all(
        finding.item is not None and finding.item.name != "Export graph" for finding in findings
    )
    index = await content.process_discovery.index_at(
        CollectionVersionRef(view.record.collection_id, view.diff.head)
    )
    identical = [item for item in index.items if item.name == "Summarise"]
    assert len(identical) == 2
    assert identical[0].reference != identical[1].reference
    assert identical[0].content_digest == identical[1].content_digest
