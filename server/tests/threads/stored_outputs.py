"""Instance-data outputs stored in a project's log without running the Run that made them."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from dmw.kernel.ids import ThreadId, TurnId
from dmw.threads.domain.entries import SYSTEM_AUTHOR, ThreadEntry
from dmw.threads.domain.turn_entries import (
    InstanceDataSet,
    InstanceEvidence,
    InstanceStatement,
    StepOutputPayload,
)
from dmw.threads.persistence.entries import stored_entry

if TYPE_CHECKING:
    from dmw.kernel.ids import ProjectId
    from tests.threads.support import World

LABEL = "http://www.w3.org/2000/01/rdf-schema#label"


def instance_data(world: World, name: str) -> InstanceDataSet:
    """One fictional person named `name`, said by the world's document."""
    return InstanceDataSet(
        output_kind="instance_data",
        document=str(world.document),
        model=world.bindings.content_version,
        statements=(
            InstanceStatement(
                triples=(f'<urn:dmw:entity:person> <{LABEL}> "{name}" .',),
                evidence=(
                    InstanceEvidence(
                        segment=f"{world.document}#head", start=0, end=8, quote="Invented"
                    ),
                ),
                note="",
            ),
        ),
    )


async def store_output(world: World, project_id: ProjectId, name: str) -> str:
    """A step's output in a Run of `project_id`, as its log stores it; its reference."""
    turn_id = TurnId.generate()
    entry = ThreadEntry(
        thread_id=str(ThreadId.generate()),
        number=3,
        at=datetime.now(UTC),
        author=SYSTEM_AUTHOR,
        payload=StepOutputPayload(
            kind="step_output",
            turn_id=str(turn_id),
            part="result",
            output=instance_data(world, name),
        ),
    )
    await world.threads.storage.entries.insert(
        stored_entry(
            entry, project_id=project_id, idempotency_key=None, search_text=None, turn_id=turn_id
        )
    )
    return f"{entry.thread_id}#{entry.number}"
