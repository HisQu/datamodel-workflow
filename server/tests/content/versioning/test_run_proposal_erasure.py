"""Spec (the orchestrator's brief of 4 Nov, after Johannes's go of 07:55 to 08:08 to purge four
test Runs in RG; the orchestrator's 09:00 word that the ability itself stays wanted; the design
note of 4 Nov 08:42): module B erases a scrapped change set that only the erased Runs proposed,
with its review records and its Git refs. Anything else that holds one keeps it, named by
kind: a state other than scrapped, a proposal or review of another Thread, a comment or issue
about it or written in its review (Sol r1 S2), notices not yet delivered, and being only
reviewed by the Runs. A merged change set is never erased; a refusal names what the call
erased before it. The shape the hand purge of 4 Nov found goes whole.

How it holds against concurrent writers: `test_run_proposal_erasure_races.py`. Content
records in memory, repositories in a temporary directory; fictional data only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import CreateItem, OntologyModuleContent
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.content.public.versioning import ChangeSetKeep, ChangeSetOrigin, ChangeSetState
from dmw.content.versioning.repository_layout import (
    ChangeSetArchiveOutcome,
    change_set_archive_reference,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId
from dmw.kernel.refs import ThreadEntryRef
from tests.content.versioning.proposal_erasure_support import (
    ADMINISTRATOR,
    CURATOR,
    PROPOSER,
    comment,
    corpus,
    proposal,
    refs_of,
    store_of,
)
from tests.fictional_ontologies import PREFIXES
from tests.support import admit_any_pins, in_a_team_by_default

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.config import ContentSettings
    from tests.content.in_memory_records import InMemoryContentRecords


@pytest.mark.asyncio
async def test_only_a_scrapped_proposal_of_the_runs_alone_goes_and_each_keeper_is_named(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    run, other = ThreadId.generate(), ThreadId.generate()
    collection_id = await corpus(content_module)
    erasable = await proposal(content_module, collection_id, run)
    still_open = await proposal(content_module, collection_id, run, scrapped=False)
    shared = await proposal(content_module, collection_id, run, other)
    discussed = await proposal(content_module, collection_id, run)
    await content_records.comments.insert(comment(discussed.change_set_id))
    talked_about = await proposal(content_module, collection_id, run)
    await content_records.comments.insert(comment(talked_about.change_set_id, about_it=True))
    claimed = await proposal(content_module, collection_id, run)
    await content_module.review_subjects.claim(
        claimed.change_set_id, thread_id=other, step_key="review"
    )
    reviewed = await proposal(content_module, collection_id, other)
    await content_module.review_subjects.claim(
        reviewed.change_set_id, thread_id=run, step_key="review"
    )
    pending = await proposal(content_module, collection_id, run, notices_delivered=False)

    listed = await content_module.run_proposal_erasure.change_sets_of_runs([run])

    assert {found.change_set_id: (found.via, found.keeps) for found in listed} == {
        str(erasable.change_set_id): ("proposed", ()),
        str(still_open.change_set_id): ("proposed", (ChangeSetKeep.STATE,)),
        str(shared.change_set_id): ("proposed", (ChangeSetKeep.PROPOSED_WITH_OTHERS,)),
        str(discussed.change_set_id): ("proposed", (ChangeSetKeep.DISCUSSED,)),
        str(talked_about.change_set_id): ("proposed", (ChangeSetKeep.DISCUSSED,)),
        str(claimed.change_set_id): ("proposed", (ChangeSetKeep.REVIEWED_ELSEWHERE,)),
        str(reviewed.change_set_id): ("reviewed", (ChangeSetKeep.REVIEWED_ONLY,)),
        str(pending.change_set_id): ("proposed", (ChangeSetKeep.NOTICES_PENDING,)),
    }


@pytest.mark.asyncio
async def test_erasing_takes_the_change_set_its_review_records_and_its_refs_and_nothing_else(
    content_module: ContentModule, content_settings: ContentSettings
) -> None:
    run = ThreadId.generate()
    collection_id = await corpus(content_module)
    change_sets = content_module.change_sets
    opened = await proposal(content_module, collection_id, run, scrapped=False)
    kept = await proposal(content_module, collection_id, run, scrapped=False)
    for record in (opened, kept):
        await content_module.review_requests.request(
            record.change_set_id, asked=CURATOR, unit_keys=(), note="Look at it", actor=PROPOSER
        )
        await content_module.review_subjects.claim(
            record.change_set_id, thread_id=run, step_key="review"
        )
    scrapped = await change_sets.scrap_change_set(
        opened.change_set_id, actor=CURATOR, reason="A try-out"
    )
    await change_sets.confirm_delivered(
        scrapped.change_set_id, outcomes=scrapped.undelivered_outcomes
    )
    store = store_of(content_settings, collection_id)
    erased_id = scrapped.change_set_id

    await content_module.run_proposal_erasure.erase([erased_id], of_runs=[run], actor=ADMINISTRATOR)

    with pytest.raises(DmwError) as raised:
        await change_sets.change_set(erased_id)
    assert raised.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert await content_module.review_requests.list_for(erased_id) == []
    assert await content_module.review_subjects.find(erased_id) is None
    assert refs_of(store, erased_id) == set()
    listed = await content_module.run_proposal_erasure.change_sets_of_runs([run])
    assert [found.change_set_id for found in listed] == [str(kept.change_set_id)]
    assert len(await content_module.review_requests.list_for(kept.change_set_id)) == 1
    assert await content_module.review_subjects.find(kept.change_set_id) is not None
    assert await change_sets.change_set_head(kept.change_set_id) is not None


@pytest.mark.asyncio
async def test_a_merged_change_set_is_never_erased(
    content_module: ContentModule, content_settings: ContentSettings
) -> None:
    run = ThreadId.generate()
    collection_id = await corpus(content_module)
    record = await proposal(content_module, collection_id, run, scrapped=False)
    head = await content_module.change_sets.change_set_head(record.change_set_id)
    assert head is not None
    await content_module.change_sets.merge_change_set(
        record.change_set_id, reviewed_head=head, actor=CURATOR, reason="Fine"
    )
    store = store_of(content_settings, collection_id)

    with pytest.raises(DmwError) as raised:
        await content_module.run_proposal_erasure.erase(
            [record.change_set_id], of_runs=[run], actor=ADMINISTRATOR
        )

    assert raised.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    merged = await content_module.change_sets.change_set(record.change_set_id)
    assert merged.state is ChangeSetState.MERGED
    assert merged.erasing is None
    assert (
        store.read_reference(
            change_set_archive_reference(record.change_set_id, ChangeSetArchiveOutcome.MERGED)
        )
        == head
    )


@pytest.mark.asyncio
async def test_a_scrapped_proposal_shaped_like_the_purged_ones_goes_whole(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    content_settings: ContentSettings,
) -> None:
    """The shape the hand purge of 4 Nov found in RG (the orchestrator, 09:00): its record, one
    check run, one conflict check, one review decision and its `scrapped` archive ref."""
    run = ThreadId.generate()
    view = await content_module.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="Annotations of a fictional document",
        edits=[
            CreateItem(
                OntologyModuleContent(
                    kind="ontology_module",
                    name="Fictional core",
                    turtle=PREFIXES + 'ex:Monk a owl:Class ; rdfs:label "Monk"@en .\n',
                )
            )
        ],
        actor=PROPOSER,
        origin=ChangeSetOrigin(thread_entries=(ThreadEntryRef(run, 11),)),
        admit_pins=admit_any_pins,
    )
    change_set_id, head = view.record.change_set_id, view.diff.head
    await content_module.reviews.decide(
        change_set_id,
        kind=ReviewDecisionKind.SCRAP,
        reviewed_head=head,
        covered_items=frozenset(),
        comment="A try-out",
        actor=CURATOR,
        second_reviewer_required=in_a_team_by_default,
    )
    scrapped = await content_module.change_sets.change_set(change_set_id)
    await content_module.change_sets.confirm_delivered(
        change_set_id, outcomes=scrapped.undelivered_outcomes
    )
    store = store_of(content_settings, scrapped.collection_id)
    assert scrapped.state is ChangeSetState.SCRAPPED
    assert await content_records.check_runs.latest_for(change_set_id, head) is not None
    assert await content_records.conflict_checks.latest_for(change_set_id, head) is not None
    assert len(await content_records.review_decisions.list_for(change_set_id)) == 1
    assert refs_of(store, change_set_id) == {
        str(change_set_archive_reference(change_set_id, ChangeSetArchiveOutcome.SCRAPPED))
    }

    await content_module.run_proposal_erasure.erase(
        [change_set_id], of_runs=[run], actor=ADMINISTRATOR
    )

    assert await content_records.change_sets.find(change_set_id) is None
    assert await content_records.check_runs.latest_for(change_set_id, head) is None
    assert await content_records.conflict_checks.latest_for(change_set_id, head) is None
    assert await content_records.review_decisions.list_for(change_set_id) == []
    assert refs_of(store, change_set_id) == set()


@pytest.mark.asyncio
async def test_a_refusal_names_what_the_call_erased_before_it(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    """Module C names them as already erased without reading them again (the F158 coder)."""
    run = ThreadId.generate()
    collection_id = await corpus(content_module)
    first = await proposal(content_module, collection_id, run)
    second = await proposal(content_module, collection_id, run)
    await content_records.comments.insert(comment(second.change_set_id))

    with pytest.raises(DmwError) as refused:
        await content_module.run_proposal_erasure.erase(
            [first.change_set_id, second.change_set_id], of_runs=[run], actor=ADMINISTRATOR
        )

    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert dict(refused.value.details) == {
        "change_set_id": str(second.change_set_id),
        "state": ChangeSetState.SCRAPPED.value,
        "keeps": [ChangeSetKeep.DISCUSSED.value],
        "erased": [str(first.change_set_id)],
    }
    assert await content_records.change_sets.find(first.change_set_id) is None
    kept = await content_records.change_sets.find(second.change_set_id)
    assert kept is not None
    assert kept.erasing is None
