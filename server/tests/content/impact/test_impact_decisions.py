"""M3-3: explicit impact acknowledgement, immutable decisions and proposed revisions."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.api.resources import ApplicationResources
from dmw.content.persistence.mongo import MongoContentRecords
from dmw.content.public.corpus import CorpusImportRecord, CorpusImportRequest, ImportMode
from dmw.content.public.project import CreateItem, FewShotExampleContent, FewShotExampleVersion
from dmw.content.public.reviews import (
    ImpactAcknowledgement,
    ImpactAcknowledgementRecord,
    ImpactDecision,
    ImpactDecisionKind,
    ImpactDecisionRequest,
)
from dmw.content.public.versioning import ChangeSetOrigin, ChangeSetState
from dmw.content.services.corpus.impact import Dependent
from dmw.kernel.anchor_impact import AnchorImpact
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ProjectId, UserId
from dmw.kernel.refs import GitObjectId, SegmentPath, SegmentRef
from tests.content.corpus.test_corpus_lookup_routes import _administrator, _outsider
from tests.content.corpus.test_corpus_segment_changes import NEW_TEXT, OLD_TEXT, PROVENANCE
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.content.mongo_support import (
    drop_test_database,
    mongo_test_connection,
    mongo_test_settings,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from dmw.content import ContentModule
    from dmw.content.public.services import CorpusChangeSetView
    from dmw.kernel.refs import VersionRef
    from tests.content.in_memory_records import InMemoryContentRecords

pytestmark = pytest.mark.asyncio
PROJECT = ProjectId.generate()
ACTOR = UserId.generate()


class _Source:
    def __init__(self, dependents: list[Dependent], project_id: ProjectId = PROJECT) -> None:
        self.project_id = project_id
        self.dependents = dependents
        self.applied: list[tuple[ImpactDecision, ...]] = []

    async def dependents_of(
        self, project_id: ProjectId, documents: frozenset[VersionRef]
    ) -> list[Dependent]:
        assert project_id == self.project_id
        assert documents
        return self.dependents

    async def apply(self, decisions: Sequence[ImpactDecision]) -> None:
        self.applied.append(tuple(decisions))


async def _proposal(
    content: ContentModule, project_id: ProjectId = PROJECT
) -> tuple[CorpusChangeSetView, _Source]:
    overview = await content.corpora.create_corpus(
        project_id=project_id,
        name="Fictional register",
        segmentation=REGISTER_SEGMENTATION,
        actor=ACTOR,
    )
    corpus_id = overview.record.collection_id
    await content.corpora.import_documents(
        corpus_id=corpus_id,
        actor=ACTOR,
        expected_version=None,
        request=CorpusImportRequest(
            (
                CorpusImportRecord(key="changes", text=OLD_TEXT),
                CorpusImportRecord(key="removed", text="A fictional discarded note."),
            ),
            ImportMode.REPLACE_ALL,
            None,
        ),
    )
    view = await content.corpus_change_sets.propose_import(
        corpus_id=corpus_id,
        actor=ACTOR,
        title="Update fictional text",
        request=CorpusImportRequest(
            (CorpusImportRecord(key="changes", text=NEW_TEXT),), ImportMode.REPLACE_ALL, None
        ),
        origin=ChangeSetOrigin(()),
        provenance=PROVENANCE,
    )
    assert view is not None
    changed = next(d for d in view.documents if d.key == "changes")
    removed = next(d for d in view.documents if d.key == "removed")
    assert changed.old_reference is not None
    assert removed.old_reference is not None
    source = _Source(
        [
            Dependent(
                "data",
                "result",
                "changed",
                SegmentRef(changed.old_reference, SegmentPath.parse("subentry.1")),
                "Granted.",
            ),
            Dependent(
                "data",
                "result",
                "unchanged",
                SegmentRef(changed.old_reference, SegmentPath.parse("subentry.2")),
                "Unchanged.",
            ),
            Dependent("data", "result", "moved", changed.old_reference, "2. Unchanged."),
            Dependent("data", "result", "removed", removed.old_reference, None),
        ]
    )
    source.project_id = project_id
    content.impact.add_source(source)
    return view, source


async def _merge(content: ContentModule, view: CorpusChangeSetView) -> None:
    await content.corpus_change_sets.merge(
        view.record.change_set_id,
        reviewed_head=view.head,
        actor=ACTOR,
        reason="Inspected fictional impact.",
        impact_acknowledgement=ImpactAcknowledgement("Review changed and removed results next."),
    )


async def test_merge_needs_and_records_exact_impact_acknowledgement(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    view, source = await _proposal(content_module)
    change_set = view.record.change_set_id
    with pytest.raises(DmwError) as raised:
        await content_module.corpus_change_sets.merge(
            change_set, reviewed_head=view.head, actor=ACTOR, reason="Inspected."
        )
    assert raised.value.code is ErrorCode.REVIEW_ACKNOWLEDGEMENT_REQUIRED
    assert raised.value.details == {"changed": 1, "removed": 1}
    assert await content_records.impact_decisions.list_for(change_set) == []
    await _merge(content_module, view)
    (record,) = await content_records.impact_decisions.list_for(change_set)
    assert isinstance(record, ImpactAcknowledgementRecord)
    assert (record.kind, record.head, record.changed, record.removed) == (
        "acknowledgement",
        view.head,
        1,
        1,
    )
    assert record.decided_by == ACTOR
    assert record.decided_at.tzinfo is not None
    assert record.note == "Review changed and removed results next."
    await _merge(content_module, view)
    assert await content_records.impact_decisions.list_for(change_set) == [record]
    assert source.applied == []


async def test_easy_findings_need_no_merge_acknowledgement(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    view, source = await _proposal(content_module)
    source.dependents = [d for d in source.dependents if d.identifier in {"unchanged", "moved"}]
    merged = await content_module.corpus_change_sets.merge(
        view.record.change_set_id, reviewed_head=view.head, actor=ACTOR, reason="Inspected."
    )
    assert merged.record.state is ChangeSetState.MERGED
    assert await content_records.impact_decisions.list_for(view.record.change_set_id) == []


async def test_stale_head_is_refused_before_acknowledgement_is_recorded(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    view, _ = await _proposal(content_module)
    with pytest.raises(DmwError) as raised:
        await content_module.corpus_change_sets.merge(
            view.record.change_set_id,
            reviewed_head=view.record.base_commit,
            actor=ACTOR,
            reason="Stale review.",
            impact_acknowledgement=ImpactAcknowledgement("Inspected."),
        )
    assert raised.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    assert await content_records.impact_decisions.list_for(view.record.change_set_id) == []


async def test_bulk_carries_exactly_easy_findings_once_and_reports_decisions(
    content_module: ContentModule,
) -> None:
    view, source = await _proposal(content_module)
    await _merge(content_module, view)
    change_set = view.record.change_set_id
    recorded = await content_module.impact.carry_forward_easy(change_set, ACTOR)
    assert {d.identifier for d in recorded} == {"unchanged", "moved"}
    new_document = next(d.new_reference for d in view.documents if d.key == "changes")
    assert new_document is not None
    for decision in recorded:
        expected = (
            str(SegmentRef(new_document, SegmentPath.parse("subentry.2")))
            if decision.identifier == "unchanged"
            else str(new_document)
        )
        assert decision.new_anchor == expected
        assert decision.decision is ImpactDecisionKind.CARRY_FORWARD
    moved = next(d for d in recorded if d.identifier == "moved")
    start = NEW_TEXT.index("2. Unchanged.")
    assert moved.new_span == (start, start + len("2. Unchanged."))
    assert source.applied == [recorded]
    assert await content_module.impact.carry_forward_easy(change_set, ACTOR) == ()
    report = await content_module.impact.report(change_set)
    assert report.head == view.head
    assert report.undecided == 2
    assert {f.dependent.identifier for f in report.findings if f.decision} == {"unchanged", "moved"}
    # Applying a proposed revision can remove the old dependents from a module's current view.
    source.dependents = [d for d in source.dependents if d.identifier in {"changed", "removed"}]
    assert len((await content_module.impact.report(change_set)).findings) == 4


async def test_invalid_or_repeated_decisions_change_nothing_else(
    content_module: ContentModule,
) -> None:
    view, source = await _proposal(content_module)
    await _merge(content_module, view)
    change_set = view.record.change_set_id
    with pytest.raises(DmwError) as raised:
        await content_module.impact.decide(
            change_set,
            [
                ImpactDecisionRequest("unchanged", ImpactDecisionKind.CARRY_FORWARD),
                ImpactDecisionRequest("changed", ImpactDecisionKind.CARRY_FORWARD),
            ],
            ACTOR,
        )
    assert raised.value.code is ErrorCode.INVALID_VALUE
    assert all(
        f.decision is None for f in (await content_module.impact.report(change_set)).findings
    )
    request = ImpactDecisionRequest("changed", ImpactDecisionKind.RE_REVIEW, "Inspect again.")
    (decision,) = await content_module.impact.decide(change_set, [request], ACTOR)
    assert decision.new_anchor is None
    assert decision.note == "Inspect again."
    assert source.applied == [(decision,)]
    assert (await content_module.impact.report(change_set)).undecided == 1
    with pytest.raises(DmwError) as raised:
        await content_module.impact.decide(change_set, [request], ACTOR)
    assert raised.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS
    with pytest.raises(DmwError) as raised:
        await content_module.impact.decide(
            change_set, [ImpactDecisionRequest("not-a-finding", ImpactDecisionKind.WITHDRAW)], ACTOR
        )
    assert raised.value.code is ErrorCode.INVALID_VALUE


async def test_decisions_and_bulk_are_refused_before_merge(content_module: ContentModule) -> None:
    view, _ = await _proposal(content_module)
    with pytest.raises(DmwError) as raised:
        await content_module.impact.decide(
            view.record.change_set_id,
            [ImpactDecisionRequest("changed", ImpactDecisionKind.RE_RUN)],
            ACTOR,
        )
    assert raised.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    with pytest.raises(DmwError) as raised:
        await content_module.impact.carry_forward_easy(view.record.change_set_id, ACTOR)
    assert raised.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION


async def test_moved_segment_keeps_its_path_at_the_new_document_version(
    content_module: ContentModule,
) -> None:
    view, source = await _proposal(content_module)
    source.dependents = [replace(source.dependents[0], quote="1.")]
    await content_module.corpus_change_sets.merge(
        view.record.change_set_id, reviewed_head=view.head, actor=ACTOR, reason="Inspected."
    )
    (decision,) = await content_module.impact.carry_forward_easy(view.record.change_set_id, ACTOR)
    new_document = next(d.new_reference for d in view.documents if d.key == "changes")
    assert new_document is not None
    assert decision.impact is AnchorImpact.MOVED
    assert decision.new_anchor == str(SegmentRef(new_document, SegmentPath.parse("subentry.1")))
    assert decision.new_span == (0, 2)


async def test_few_shots_propose_one_change_set_with_new_segment_versions(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
) -> None:
    view, source = await _proposal(content_module)
    source.dependents = []
    anchor = next(d.old_reference for d in view.documents if d.key == "changes")
    assert anchor is not None
    old_source = str(SegmentRef(anchor, SegmentPath.parse("subentry.2")))
    initial = await content_module.project_change_sets.propose_change_set(
        project_id=PROJECT,
        title="Fictional examples",
        actor=ACTOR,
        edits=[
            CreateItem(
                FewShotExampleContent(
                    kind="few_shot_example",
                    name=f"Fictional example {i}",
                    input_text="Unchanged.",
                    source=old_source,
                    output_turtle="",
                    notes="",
                    tags=(),
                )
            )
            for i in range(2)
        ],
    )
    await content_module.change_sets.merge_change_set(
        initial.record.change_set_id,
        reviewed_head=initial.diff.head,
        actor=ACTOR,
        reason="Fixture.",
    )
    await _merge(content_module, view)
    decisions = await content_module.impact.carry_forward_easy(view.record.change_set_id, ACTOR)
    assert len(decisions) == 2
    collection = await content_module.project_content.project_content(PROJECT)
    proposals = await content_records.change_sets.list_for_collection(
        collection.collection_id, state=ChangeSetState.OPEN, limit=10
    )
    assert len(proposals) == 1
    proposed = await content_module.project_change_sets.change_set_view(proposals[0].change_set_id)
    assert len(proposed.diff.items) == 2
    new_document = next(d.new_reference for d in view.documents if d.key == "changes")
    assert new_document is not None
    new_source = str(SegmentRef(new_document, SegmentPath.parse("subentry.2")))
    for item in proposed.diff.items:
        assert item.new is not None
        example = await content_module.project_content.open_item(item.new)
        assert isinstance(example, FewShotExampleVersion)
        assert example.content.source == new_source
    # Main still holds the reviewed old examples until a curator merges the proposal.
    for decision in decisions:
        old = next(item.old for item in proposed.diff.items if str(item.old) == decision.identifier)
        assert old is not None
        example = await content_module.project_content.open_item(old)
        assert isinstance(example, FewShotExampleVersion)
        assert example.content.source == old_source


@pytest.mark.mongo_integration
async def test_mongo_decisions_and_acknowledgements_round_trip(tmp_path: Path) -> None:
    at = datetime(2026, 10, 21, tzinfo=UTC)
    decision = ImpactDecision(
        change_set_id=ChangeSetId.generate(),
        module="data",
        kind="result",
        identifier="fictional",
        anchor="fictional-old-anchor",
        impact=AnchorImpact.MOVED,
        decision=ImpactDecisionKind.CARRY_FORWARD,
        new_anchor="fictional-new-anchor",
        new_span=(3, 7),
        decided_by=ACTOR,
        decided_at=at,
        note="Carried after review.",
    )
    ack = ImpactAcknowledgementRecord(
        change_set_id=decision.change_set_id,
        head=GitObjectId.parse("a" * 40),
        changed=1,
        removed=2,
        decided_by=ACTOR,
        decided_at=at,
        note="Inspected findings.",
    )
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        records = MongoContentRecords(connection)
        await records.ensure_ready()
        store = records.impact_decisions
        await store.insert(decision)
        await store.insert(ack)
        stored = await store.list_for(decision.change_set_id)
        assert decision in stored
        assert ack in stored
        assert len(stored) == 2
        for duplicate in (replace(decision, decision=ImpactDecisionKind.RE_RUN), ack):
            with pytest.raises(DmwError) as raised:
                await store.insert(duplicate)
            assert raised.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS
        other = replace(decision, identifier="fictional-other", new_anchor=None, new_span=None)
        await store.insert(other)
        assert other in await store.list_for(decision.change_set_id)


@pytest.mark.mongo_integration
async def test_routes_require_curators_and_return_recorded_impact(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(create_app(settings)) as client:
            administrator = _administrator(client)
            outsider = _outsider(client, administrator)
            project = client.post(
                "/api/projects", headers=administrator, json={"name": "Fictional impact review"}
            )
            assert project.status_code == 201, project.text
            project_id = ProjectId.parse(project.json()["id"])
            resources = client.app_state["application_resources"]
            assert isinstance(resources, ApplicationResources)
            assert client.portal is not None
            view, _ = client.portal.call(_proposal, resources.content, project_id)
            root = f"/api/content/corpus-change-sets/{view.record.change_set_id}"
            decisions = {
                "decisions": [
                    {
                        "identifier": "changed",
                        "decision": "re_review",
                        "note": "Inspect fictional result.",
                    }
                ]
            }
            for path, body in (("/impact/decisions", decisions), ("/impact/carry-forward", {})):
                assert client.post(root + path, headers=outsider, json=body).status_code == 403
                assert client.post(root + path, headers=administrator, json=body).status_code == 409
            merge: dict[str, object] = {
                "reviewed_head": str(view.head),
                "reason": "Inspected fictional impact.",
            }
            refused = client.post(root + "/merge", headers=administrator, json=merge)
            assert refused.status_code == 409
            assert refused.json()["code"] == "review_acknowledgement_required"
            merge["impact_acknowledgement"] = {"note": "Inspected changed and removed results."}
            merged = client.post(root + "/merge", headers=administrator, json=merge)
            assert merged.status_code == 200, merged.text
            bulk = client.post(root + "/impact/carry-forward", headers=administrator)
            assert bulk.status_code == 200, bulk.text
            assert {d["identifier"] for d in bulk.json()} == {"unchanged", "moved"}
            recorded = client.post(
                root + "/impact/decisions", headers=administrator, json=decisions
            )
            assert recorded.status_code == 200, recorded.text
            assert recorded.json()[0]["decision"] == "re_review"
            assert (
                client.post(
                    root + "/impact/decisions", headers=administrator, json=decisions
                ).status_code
                == 409
            )
            report = client.get(root + "/impact", headers=administrator)
            assert report.status_code == 200, report.text
            assert report.json()["undecided"] == 1
            changed = next(f for f in report.json()["findings"] if f["identifier"] == "changed")
            assert changed["decision"]["note"] == "Inspect fictional result."
    finally:
        drop_test_database(settings)
