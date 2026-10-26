"""Fixtures for tests of what comes after curation (datasets, releases, exports): an
accepted fictional result, a stored dataset, and its next version. Production makes them
only through `Releases.release` (K-12); tests set up several datasets per project, which the
release flow never does."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.data import CurationDecisionKind, VersionRequest
from tests.data.knowledge import fictional_facts as fictional

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data import (
        DatasetId,
        DatasetMetadata,
        DatasetRecord,
        DatasetVersion,
        KnowledgeData,
        ResultReference,
    )
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import GitObjectId


async def accepted_result(
    knowledge: KnowledgeData, *, curator: UserId, output_entry: int = 7
) -> str:
    """The fictional agent result of `output_entry`, recorded and accepted; its reference."""
    recorded = await knowledge.extractions.record(fictional.agent_facts(output_entry=output_entry))
    source = recorded.record.facts.source
    await knowledge.extractions.decide(
        source, kind=CurationDecisionKind.ACCEPT, comment="", curator=curator
    )
    return str(source)


async def new_dataset(
    knowledge: KnowledgeData, project_id: ProjectId, metadata: DatasetMetadata, actor: UserId
) -> DatasetRecord:
    """A stored dataset without versions."""
    record = knowledge.datasets.new_record(project_id, metadata, actor)
    await knowledge.records.datasets.insert(record)
    return record


async def next_version(
    knowledge: KnowledgeData,
    dataset_id: DatasetId,
    *,
    members: Sequence[ResultReference],
    expected_latest_version: int,
    actor: UserId,
    model_version: GitObjectId | None = None,
) -> DatasetVersion:
    """The dataset's next version of these members, checked as a release."""
    request = VersionRequest(
        members=members,
        expected_latest_version=expected_latest_version,
        actor=actor,
        model_version=model_version,
    )
    return await knowledge.datasets.freeze(
        await knowledge.datasets.record(dataset_id), request, stored=True
    )
