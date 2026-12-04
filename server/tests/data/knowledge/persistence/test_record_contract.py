"""What every store of knowledge records keeps (`data/knowledge/persistence/ports.py`): of two
conditional changes from one state one wins; a repeated write finds the first; a curation
decision and its state change are one write; records read back as written. Each case runs
against every adapter in `STORES`."""

from __future__ import annotations

import asyncio
import uuid
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.data.knowledge.companion_admissions.models import AdmissionEvent
from dmw.data.knowledge.domain.curation import CurationDecisionKind, CurationState
from dmw.data.knowledge.domain.exports import ExportEvent, ExportState
from dmw.data.knowledge.domain.values import DatasetId
from dmw.data.knowledge.persistence.mongo import MongoKnowledgeRecords
from dmw.data.knowledge.researchspace.domain import PublicationEvent, PublicationState
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.persistence import fictional_records as fictional_record

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable, Coroutine
    from contextlib import AbstractAsyncContextManager
    from pathlib import Path

    from dmw.data.knowledge.persistence.ports import KnowledgeRecords

pytestmark = pytest.mark.asyncio

ANSWER: Final = f"{fictional.THREAD}#20"
OTHER_ANSWER: Final = f"{fictional.THREAD}#21"


@asynccontextmanager
async def _mongo(tmp_path: Path) -> AsyncIterator[KnowledgeRecords]:
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        yield MongoKnowledgeRecords(connection)


STORES: Final = (pytest.param(_mongo, id="mongo", marks=pytest.mark.mongo_integration),)


@pytest_asyncio.fixture(params=STORES)
async def records(
    request: pytest.FixtureRequest, tmp_path: Path
) -> AsyncIterator[KnowledgeRecords]:
    opened: Callable[[Path], AbstractAsyncContextManager[KnowledgeRecords]] = request.param
    async with opened(tmp_path) as stores:
        await stores.ensure_ready()
        yield stores


async def _race[RecordT](
    *writes: Coroutine[object, object, RecordT],
) -> tuple[RecordT, list[ErrorCode]]:
    """The one write that won, and the error codes of the others."""
    outcomes = await asyncio.gather(*writes, return_exceptions=True)
    errors = [outcome for outcome in outcomes if isinstance(outcome, BaseException)]
    won = [outcome for outcome in outcomes if not isinstance(outcome, BaseException)]
    assert len(won) == 1, outcomes
    assert all(isinstance(error, DmwError) for error in errors), errors
    return won[0], [error.code for error in errors if isinstance(error, DmwError)]


async def test_a_result_is_recorded_once_and_reads_back_as_written(
    records: KnowledgeRecords,
) -> None:
    first = fictional_record.extraction()
    again = first.model_copy(update={"digests": first.digests.model_copy(update={"quads": 2})})

    assert await records.extractions.insert(first)
    assert not await records.extractions.insert(again)
    assert await records.extractions.find(first.facts.key) == first


async def test_of_two_decisions_from_one_state_one_wins_together_with_its_decision(
    records: KnowledgeRecords,
) -> None:
    record = fictional_record.extraction()
    await records.extractions.insert(record)
    accept = fictional_record.decision(record, CurationDecisionKind.ACCEPT)
    reject = fictional_record.decision(record, CurationDecisionKind.REJECT)

    won, lost = await _race(
        records.extractions.decide(record, accept), records.extractions.decide(record, reject)
    )

    assert lost == [ErrorCode.ILLEGAL_STATE_TRANSITION]
    stored = await records.extractions.find(record.facts.key)
    assert stored == won
    (decided,) = won.decisions
    expected = {
        accept.decision_id: CurationState.ACCEPTED,
        reject.decision_id: CurationState.REJECTED,
    }
    assert won.state is expected[decided.decision_id]


async def test_a_decision_the_curation_machine_refuses_changes_nothing(
    records: KnowledgeRecords,
) -> None:
    record = fictional_record.extraction()
    await records.extractions.insert(record)

    with pytest.raises(DmwError) as refused:
        await records.extractions.decide(
            record, fictional_record.decision(record, CurationDecisionKind.WITHDRAW)
        )

    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert await records.extractions.find(record.facts.key) == record


async def test_a_decision_from_a_stale_read_changes_nothing(records: KnowledgeRecords) -> None:
    record = fictional_record.extraction()
    await records.extractions.insert(record)
    accepted = await records.extractions.decide(
        record, fictional_record.decision(record, CurationDecisionKind.ACCEPT)
    )

    with pytest.raises(DmwError) as refused:
        await records.extractions.decide(
            record, fictional_record.decision(record, CurationDecisionKind.REJECT)
        )

    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert await records.extractions.find(record.facts.key) == accepted


async def test_of_two_versions_with_one_number_exactly_one_is_kept(
    records: KnowledgeRecords,
) -> None:
    dataset_id = DatasetId.generate()
    first = fictional_record.version(dataset_id, 1, title="First")
    second = fictional_record.version(dataset_id, 1, title="Second")

    written = await asyncio.gather(records.versions.insert(first), records.versions.insert(second))

    assert sorted(written) == [False, True]
    kept = first if written[0] else second
    assert await records.versions.find(dataset_id, 1) == kept
    assert await records.versions.latest_number(dataset_id) == 1


async def test_a_datasets_latest_version_never_moves_back(records: KnowledgeRecords) -> None:
    dataset = fictional_record.dataset()
    dataset_id = DatasetId.parse(dataset.dataset_id)
    await records.datasets.insert(dataset)

    await records.datasets.note_version(dataset_id, 2, fictional_record.AT)
    await records.datasets.note_version(dataset_id, 1, fictional_record.AT)

    stored = await records.datasets.find(dataset_id)
    assert stored is not None
    assert stored.latest_version == 2


async def test_of_two_export_changes_from_one_state_one_wins(records: KnowledgeRecords) -> None:
    requested = fictional_record.export()
    await records.exports.insert(requested)
    running = requested.model_copy(update={"state": ExportState.RUNNING})
    failed = requested.model_copy(update={"state": ExportState.FAILED})

    won, lost = await _race(
        records.exports.transition(requested, ExportEvent.START, running),
        records.exports.transition(requested, ExportEvent.FAIL, failed),
    )

    assert lost == [ErrorCode.ILLEGAL_STATE_TRANSITION]
    assert won in (running, failed)
    assert await records.exports.list_in_state(won.state) == [won]
    assert await records.exports.list_in_state(ExportState.REQUESTED) == []


async def test_of_two_publication_changes_from_one_state_one_wins(
    records: KnowledgeRecords,
) -> None:
    requested = fictional_record.publication()
    await records.publications.insert(requested)
    exporting = requested.model_copy(update={"state": PublicationState.EXPORTING})
    failed = requested.model_copy(update={"state": PublicationState.FAILED})

    won, lost = await _race(
        records.publications.transition(requested, PublicationEvent.EXPORT, exporting),
        records.publications.transition(requested, PublicationEvent.FAIL, failed),
    )

    assert lost == [ErrorCode.ILLEGAL_STATE_TRANSITION]
    assert won in (exporting, failed)
    assert await records.publications.list_of_project(ProjectId.parse(requested.project_id)) == [
        won
    ]


async def test_an_admission_is_recorded_once_per_app_and_capture(
    records: KnowledgeRecords,
) -> None:
    capture = str(uuid.uuid4())
    first = fictional_record.admission(capture)

    assert await records.admissions.insert(first) == first
    assert await records.admissions.insert(fictional_record.admission(capture)) == first
    assert await records.admissions.find(fictional_record.APP, capture) == first


async def test_a_replayed_admission_change_returns_what_is_stored(
    records: KnowledgeRecords,
) -> None:
    admission = await records.admissions.insert(fictional_record.admission(str(uuid.uuid4())))
    delivered = admission.after(AdmissionEvent.DELIVER, answer_ref=ANSWER)
    elsewhere = admission.after(AdmissionEvent.DELIVER, answer_ref=OTHER_ANSWER)

    first = await records.admissions.transition(admission, AdmissionEvent.DELIVER, delivered)
    replayed = await records.admissions.transition(admission, AdmissionEvent.DELIVER, delivered)
    with pytest.raises(DmwError) as refused:
        await records.admissions.transition(admission, AdmissionEvent.DELIVER, elsewhere)

    assert first == replayed == delivered
    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION


async def test_opening_modelling_has_one_winner_even_with_the_same_facts(
    records: KnowledgeRecords,
) -> None:
    admission = await records.admissions.insert(fictional_record.admission(str(uuid.uuid4())))
    opening = admission.after(AdmissionEvent.OPEN_MODELLING, modelling_entry_ref=ANSWER)

    won, lost = await _race(
        records.admissions.transition(admission, AdmissionEvent.OPEN_MODELLING, opening),
        records.admissions.transition(admission, AdmissionEvent.OPEN_MODELLING, opening),
    )

    assert won == opening
    assert lost == [ErrorCode.ILLEGAL_STATE_TRANSITION]
    assert await records.admissions.find(fictional_record.APP, opening.proposal.delegation_ref) == (
        opening
    )
