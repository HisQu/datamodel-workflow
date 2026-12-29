"""Version 1 of earlier-part reference material. No source text is manufactured.

Another Run's results enter a prompt here and nowhere else, for one person: first the project
admits them now, then each named Run is one they read. Both answers have their owners in the
services above (`TurnAccess`, `RunVisibility`), reached through the two ports below."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Protocol, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.domain.entries import HumanInputPayload
from dmw.threads.domain.turn_entries import InstanceDataSet, StepOutputPayload

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence

    from dmw.kernel.ids import ProjectId, ThreadId, UserId
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.thread_records import ThreadRecord

HEADING = "Earlier parts of this vita (context, not a source to quote)"


class ProjectAdmission(Protocol):
    async def reading_refusal(self, project_id: ProjectId, reader: UserId) -> DmwError | None:
        """Why nothing of the project may be read for `reader` now; `None` if it may."""


class RunReads(Protocol):
    async def sees_in(
        self, reader: UserId, project_id: ProjectId, record: ThreadRecord | None
    ) -> bool:
        """Whether the record is a Run of this project the reader reads."""


@final
class EarlierResults:
    __slots__ = ("_projects", "_runs", "_storage")

    def __init__(self, storage: ThreadsStorage, projects: ProjectAdmission, runs: RunReads) -> None:
        self._storage = storage
        self._projects = projects
        self._runs = runs

    async def admit(
        self, runs: Collection[ThreadId], *, project_id: ProjectId, reader: UserId
    ) -> None:
        """Return if `reader` may read the project and each of these Runs in it now; asked
        before anything of theirs is read."""
        if not runs:
            return
        refusal = await self._projects.reading_refusal(project_id, reader)
        if refusal is not None:
            raise refusal
        for run in dict.fromkeys(runs):
            record = await self._storage.threads.find(run)
            if not await self._runs.sees_in(reader, project_id, record):
                # The project is asked again: deleted or lost meanwhile, it answers for the Run.
                refusal = await self._projects.reading_refusal(project_id, reader)
                raise refusal or _unavailable()

    async def text(
        self, references: Sequence[str], *, project_id: ProjectId, reader: UserId
    ) -> str:
        """The earlier outputs a Run of `project_id` reads for `reader`: checked instance data
        of that project's own Runs. Every other reference is refused alike, whatever it names."""
        if not references:
            return ""
        named = [(reference, ThreadEntryRef.parse(reference)) for reference in references]
        await self.admit([ref.thread_id for _, ref in named], project_id=project_id, reader=reader)
        blocks = [HEADING]
        for reference, ref in named:
            stored = await self._storage.entries.find(ref.thread_id, ref.entry_number)
            if stored is None or stored.project_id != project_id.value:
                raise _unavailable()
            payload = stored.entry().payload
            output = payload.output if isinstance(payload, StepOutputPayload) else None
            if isinstance(payload, HumanInputPayload):
                output = payload.result
            if not isinstance(output, InstanceDataSet):
                raise _unavailable()
            blocks.append(render_output(reference, output))
        return "\n\n".join(blocks)


def _unavailable() -> DmwError:
    return DmwError(
        ErrorCode.INVALID_VALUE,
        "Earlier context must name checked instance data.",
        details={"reason": "earlier_results_unavailable"},
    )


def render_output(reference: str, output: InstanceDataSet) -> str:
    lines = [f"Output {reference}"]
    for index, statement in enumerate(output.statements, 1):
        lines.append(f"Statement {index}")
        names = sorted(set(re.findall(r"<urn:dmw:entity:([^>]+)>", "\n".join(statement.triples))))
        lines.extend(f"{name}: <urn:dmw:entity:{name}>" for name in names)
        lines.extend(statement.triples)
        lines.extend(
            f"Evidence: {span.segment} [{span.start}:{span.end}]" for span in statement.evidence
        )
    return "\n".join(lines)
