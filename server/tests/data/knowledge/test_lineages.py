"""Accepting a correction of instance data (knowledge-data.md K-9, companion-proposals.md
CP-6): the base must be the lineage's accepted head and the candidate its newest proposal,
else `correction_base_stale`; the accepted head is readable. MongoDB; fictional facts."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.data import (
    CurationDecisionKind,
    CurationState,
    ExtractionFacts,
    HumanGeneration,
    InstanceDataFacts,
    RecordedEvidence,
    RecordedStatement,
    open_data_module,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.content.mongo_support import (
    KNOWLEDGE_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.data.knowledge import fictional_facts as fictional

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.data import KnowledgeData

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

CURATOR: Final = UserId.generate()
ADA: Final = "<urn:dmw:entity:ada> <http://example.invalid/fictional#name> "


def _instance(name: str, *, entity_root: str | None) -> InstanceDataFacts:
    return InstanceDataFacts(
        model=fictional.CONTENT_VERSION,
        entity_root=entity_root,
        statements=(
            RecordedStatement(
                triples=(f'{ADA}"{name}" .',),
                evidence=(
                    RecordedEvidence(
                        segment=f"{fictional.DOCUMENT}#entry.1",
                        start=0,
                        end=14,
                        quote="Ada of Elsewhy",
                    ),
                ),
                note="",
            ),
        ),
    )


def _first() -> ExtractionFacts:
    return fictional.agent_facts(output_entry=7).model_copy(
        update={
            "label_list": None,
            "annotations": (),
            "labels": (),
            "instance_data": _instance("Ada", entity_root=None),
        }
    )


def _correction(entry: int, base: ExtractionFacts, name: str, minutes: int) -> ExtractionFacts:
    root = base.instance_data.entity_root if base.instance_data else None
    return ExtractionFacts(
        project_id=fictional.PROJECT,
        thread_id=fictional.THREAD,
        output_entry=entry,
        recorded_at=fictional.AT + timedelta(minutes=minutes),
        document=fictional.DOCUMENT,
        instance_data=_instance(name, entity_root=root or str(base.source)),
        generation=HumanGeneration(
            kind="human_review",
            step_request_entry=entry - 1,
            step_key="correct",
            step=fictional.REVIEW_STEP,
            reviewer=fictional.REVIEWER,
            reviewed_output=str(base.source),
        ),
    )


@pytest_asyncio.fixture
async def knowledge(tmp_path: Path) -> AsyncIterator[KnowledgeData]:
    settings = mongo_test_settings(tmp_path, database_prefix=KNOWLEDGE_TEST_DATABASE_PREFIX)
    try:
        async with (
            open_mongo_database_connection(settings.mongo) as connection,
            open_data_module(
                settings.data, connection, now=lambda: datetime.now(UTC), store_directory=None
            ) as data,
        ):
            await data.knowledge.recover()
            yield data.knowledge
    finally:
        drop_test_database(settings)


async def _accept(knowledge: KnowledgeData, facts: ExtractionFacts) -> None:
    await knowledge.extractions.decide(
        facts.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=CURATOR
    )


async def test_a_correction_is_accepted_only_against_the_head_and_as_the_newest_proposal(
    knowledge: KnowledgeData,
) -> None:
    first = _first()
    await knowledge.extractions.record(first)
    await _accept(knowledge, first)
    older = _correction(11, first, "Ada of Elsewhy", minutes=1)
    newer = _correction(15, first, "Adelheid", minutes=2)
    await knowledge.extractions.record(older)
    await knowledge.extractions.record(newer)

    with pytest.raises(DmwError) as not_newest:
        await _accept(knowledge, older)
    assert not_newest.value.code is ErrorCode.CORRECTION_BASE_STALE
    assert not_newest.value.details["newest_proposal"] == str(newer.source)

    await _accept(knowledge, newer)
    head = await knowledge.extractions.lineage_head(first.source)
    assert head is not None
    assert head.facts.source == newer.source

    with pytest.raises(DmwError) as stale:
        await _accept(knowledge, older)
    assert stale.value.code is ErrorCode.CORRECTION_BASE_STALE
    assert stale.value.details["accepted_head"] == str(newer.source)
    assert stale.value.details["base"] == str(first.source)
    # Rejecting a stale correction stays possible.
    rejected = await knowledge.extractions.decide(
        older.source, kind=CurationDecisionKind.REJECT, comment="Stale.", curator=CURATOR
    )
    assert rejected.state is CurationState.REJECTED


async def test_a_correction_of_the_head_is_accepted_and_annotations_have_no_lineage(
    knowledge: KnowledgeData,
) -> None:
    first = _first()
    await knowledge.extractions.record(first)
    await _accept(knowledge, first)
    correction = _correction(11, first, "Adelheid", minutes=1)
    await knowledge.extractions.record(correction)

    await _accept(knowledge, correction)

    annotations = fictional.agent_facts(output_entry=21)
    await knowledge.extractions.record(annotations)
    assert await knowledge.extractions.lineage_head(annotations.source) is None
