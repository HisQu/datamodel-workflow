"""A release whose checks cannot be held is refused, never passed (D4; Sol review, round 3):
when the engine refuses a run with more checks than `maximum_checks_per_run`, and when the
member entries cannot fit `maximum_check_report_bytes`, before any check runs. Module D on
MongoDB, module B faked; fictional facts only."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final, override

import pytest
import pytest_asyncio

from dmw.data import (
    CurationDecisionKind,
    DatasetId,
    DatasetMetadata,
    MemberCheckStatus,
    ReleaseChecks,
    ShapesOutcome,
    open_data_module,
)
from dmw.data.checks.engine import RUN_CHECK_ID
from dmw.kernel.checks import CannotRunReason, CheckKind, CheckResult, CheckStatus
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.content.mongo_support import (
    KNOWLEDGE_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.companion_admissions.support import instance_facts
from tests.data.knowledge.curation_support import new_dataset, next_version
from tests.data.knowledge.passing_release_checks import PASSING_REPORT
from tests.data.knowledge.test_release_context_and_guard import FakeModuleB

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.data import KnowledgeData
    from dmw.kernel.checks import CheckReport
    from dmw.kernel.refs import CollectionVersionRef

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

CURATOR: Final = UserId.generate()
REFUSED_RUN: Final = replace(
    PASSING_REPORT,
    results=(
        CheckResult(
            check_id=RUN_CHECK_ID,
            kind=CheckKind.RUN,
            status=CheckStatus.CANNOT_RUN,
            summary="64,002 checks were requested, more than the 1,000 one run may hold. "
            "None ran: 64,002 omitted.",
            cannot_run_reason=CannotRunReason.TOO_MANY_CHECKS,
            findings=(),
            finding_count=0,
            solution_count=None,
        ),
    ),
)


class _ModuleB(FakeModuleB):
    """Module B whose engine refused the run, and which records whether it was asked."""

    def __init__(self) -> None:
        super().__init__()
        self.runs = 0

    @override
    async def check_published(
        self, content_version: CollectionVersionRef, graph: bytes
    ) -> CheckReport:
        del content_version, graph
        self.runs += 1
        return REFUSED_RUN


async def _knowledge(tmp_path: Path, configuration: str) -> AsyncIterator[KnowledgeData]:
    settings = mongo_test_settings(
        tmp_path, database_prefix=KNOWLEDGE_TEST_DATABASE_PREFIX, extra_configuration=configuration
    )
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


@pytest_asyncio.fixture
async def knowledge(tmp_path: Path) -> AsyncIterator[KnowledgeData]:
    async for value in _knowledge(tmp_path, ""):
        yield value


@pytest_asyncio.fixture
async def tight(tmp_path: Path) -> AsyncIterator[KnowledgeData]:
    """A stored report may take 1,000 bytes: no member entry and check fit."""
    async for value in _knowledge(
        tmp_path, "[data.knowledge]\nmaximum_check_report_bytes = 1000\n"
    ):
        yield value


async def _refusal(knowledge: KnowledgeData) -> tuple[ReleaseChecks, DatasetId]:
    facts = instance_facts().model_copy(update={"project_id": fictional.PROJECT})
    await knowledge.extractions.record(facts)
    await knowledge.extractions.decide(
        facts.key, kind=CurationDecisionKind.ACCEPT, comment="", curator=CURATOR
    )
    dataset = await new_dataset(
        knowledge,
        ProjectId.parse(fictional.PROJECT),
        DatasetMetadata(title="Fictional", description="", licence="CC0-1.0", keywords=()),
        CURATOR,
    )
    dataset_id = DatasetId.parse(dataset.dataset_id)
    with pytest.raises(DmwError) as refused:
        await next_version(
            knowledge, dataset_id, members=[facts.key], expected_latest_version=0, actor=CURATOR
        )
    assert refused.value.code is ErrorCode.DATASET_CHECKS_FAILED
    return ReleaseChecks.model_validate(refused.value.details["checks"]), dataset_id


async def test_a_run_the_engine_refused_for_its_size_refuses_the_release(
    knowledge: KnowledgeData,
) -> None:
    module_b = _ModuleB()
    knowledge.release_sources.attach(module_b)

    checks, dataset_id = await _refusal(knowledge)

    assert checks.status is CheckStatus.CANNOT_RUN
    assert [result.kind for result in checks.shapes.results] == [CheckKind.RUN]
    assert "None ran: 64,002 omitted." in checks.shapes.results[0].summary
    (member,) = checks.members
    assert (member.status, member.shapes) == (
        MemberCheckStatus.CANNOT_RUN,
        ShapesOutcome.CANNOT_RUN,
    )
    assert (await knowledge.datasets.view(dataset_id)).versions == ()


async def test_entries_that_cannot_fit_refuse_the_release_before_any_check_runs(
    tight: KnowledgeData,
) -> None:
    module_b = _ModuleB()
    tight.release_sources.attach(module_b)

    checks, dataset_id = await _refusal(tight)

    assert module_b.runs == 0, "no check ran"
    assert checks.status is CheckStatus.CANNOT_RUN
    (result,) = checks.shapes.results
    assert result.cannot_run_reason is CannotRunReason.REPORT_TOO_LARGE
    assert "No check ran; 1 member entries omitted." in result.summary
    assert (await tight.datasets.view(dataset_id)).versions == ()
