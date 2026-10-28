"""Spec: one Thread step decides a result (ADR-0026-D3, slice 3a). The first acceptance step
asked for it claims it and keeps it; an answer repeated after a stop finds its decision
instead of deciding again. MongoDB; fictional facts and people only."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.data import CurationDecisionKind, CurationState, open_data_module
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId, UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.data.knowledge import fictional_facts as fictional

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.data import KnowledgeData

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest_asyncio.fixture
async def knowledge(tmp_path: Path) -> AsyncIterator[KnowledgeData]:
    settings = mongo_test_settings(tmp_path)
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
        release_test_database(settings)


async def test_the_first_acceptance_step_keeps_the_result(knowledge: KnowledgeData) -> None:
    facts = fictional.agent_facts()
    await knowledge.extractions.record(facts)
    first, second = ThreadId.generate(), ThreadId.generate()

    claimed = await knowledge.extractions.claim_acceptance(
        facts.key, thread_id=first, step_key="accept"
    )
    again = await knowledge.extractions.claim_acceptance(
        facts.key, thread_id=second, step_key="accept"
    )

    assert claimed == again
    assert claimed.is_step(str(first), "accept")
    assert (await knowledge.extractions.view(facts.key)).acceptance_subject == claimed


async def test_an_answer_repeated_after_a_stop_decides_once(knowledge: KnowledgeData) -> None:
    facts = fictional.agent_facts()
    await knowledge.extractions.record(facts)
    curator = UserId.generate()

    for _ in range(2):
        decided = await knowledge.extractions.decide(
            facts.key,
            kind=CurationDecisionKind.ACCEPT,
            comment="",
            curator=curator,
            answer_key="thread:human-input:accept",
        )

    assert decided.record.state is CurationState.ACCEPTED
    assert [decision.answer_key for decision in decided.record.decisions] == [
        "thread:human-input:accept"
    ]
    with pytest.raises(DmwError) as another:
        await knowledge.extractions.decide(
            facts.key,
            kind=CurationDecisionKind.REJECT,
            comment="A second answer.",
            curator=curator,
            answer_key="thread:human-input:reject",
        )
    assert another.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION


async def test_no_step_claims_a_result_that_was_never_recorded(knowledge: KnowledgeData) -> None:
    with pytest.raises(DmwError) as missing:
        await knowledge.extractions.claim_acceptance(
            fictional.agent_facts().key, thread_id=ThreadId.generate(), step_key="accept"
        )
    assert missing.value.code is ErrorCode.RESOURCE_NOT_FOUND
