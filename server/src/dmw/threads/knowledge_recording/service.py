"""Handing Thread outputs that are data to module D (knowledge-data.md K-2).

Module C may call D; D never calls C (architecture §4.3). On every appended entry the
handoff checks whether it completes an output that is data; if so it folds the log into
D's `ExtractionFacts` and records them. A failure is a `problem` entry in the Thread
naming the output, never silent (NFR-5); `facts_at` lets a participant record it again.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.data import ResultKey, result_not_found
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId, TurnId
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.entries import (
    SYSTEM_AUTHOR,
    CorrectionBase,
    EntryKind,
    ForkOriginPayload,
    HumanInputPayload,
    ProblemConcern,
    ProblemPayload,
)
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import (
    AnnotationSet,
    InstanceDataSet,
    RecordedProblem,
    StepOutputPayload,
)
from dmw.threads.knowledge_recording.facts import (
    AgentOutput,
    DataOutput,
    HumanOutput,
    agent_facts,
    data_output_at,
    human_facts,
    instance_data_facts,
    recorded_entry_of,
    recorded_placement,
    reviewed_output_of,
)
from dmw.threads.knowledge_recording.run_facts import run_facts
from dmw.threads.ports import ResultDecisions
from dmw.threads.services.thread_log.log import EntryDraft

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data import (
        ExtractionFacts,
        ExtractionRecord,
        InstanceDataFacts,
        RecordedExtraction,
        RecordedPlacement,
        RunFacts,
    )
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.events import ThreadEntryAppended
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_reads.reads import ThreadReads
    from dmw.threads.services.turns.runner_parts import LoadedThread

PROBLEM_KEY_PREFIX: Final = "knowledge-data:"
_CANDIDATE_PREFIX: Final = "knowledge_data:"
"""What a failed recording's problem concerns: `knowledge_data:<output entry>`."""
_COMPLETING_KINDS: Final = frozenset({EntryKind.TURN_FINISHED, EntryKind.HUMAN_INPUT})
"""Entries that can complete an output that is data (K-1)."""


class KnowledgeDataIntake(ResultDecisions, Protocol):
    """Module D's extraction results (`KnowledgeData.extractions`): recorded from Thread
    outputs, and decided in their acceptance step (ADR-0026 slice 3a)."""

    async def record(self, facts: ExtractionFacts) -> RecordedExtraction: ...


@final
class KnowledgeHandoff:
    __slots__ = ("_context", "_intake", "_reads")

    def __init__(
        self, context: ServiceContext, reads: ThreadReads, intake: KnowledgeDataIntake
    ) -> None:
        self._context = context
        self._reads = reads
        self._intake = intake

    async def on_entry_appended(self, event: ThreadEntryAppended) -> None:
        """Record the output an entry completes; a failure becomes a `problem` entry. An
        imported example's output is not data of this project."""
        if event.imported_example:
            return
        stored = await self._context.storage.entries.find(event.thread_id, event.number)
        if stored is None or stored.entry().kind not in _COMPLETING_KINDS:
            return
        try:
            facts = await self.facts_at(event.thread_id, event.number)
            if facts is not None:
                await self._intake.record(facts)
        except DmwError as error:
            await self._append_problem(event.thread_id, event.number, error)

    async def facts_at(self, thread_id: ThreadId, number: int) -> ExtractionFacts | None:
        """The facts of the output that is data at entry `number` on the Thread's path, or
        `None` if that entry completes none."""
        loaded = await self._context.runner.load(thread_id)
        output = data_output_at(loaded.path, number)
        if output is None:
            return None
        label_list = (
            await self._context.content.process_items.open_label_list(
                VersionRef.parse(output.annotations.label_list)
            )
            if isinstance(output.annotations, AnnotationSet)
            else None
        )
        project_id = str(loaded.thread.project_id)
        if isinstance(output, AgentOutput):
            provenance = await self._reads.turn_provenance(TurnId.parse(str(output.turn_id)))
            return agent_facts(output, provenance, project_id=project_id, label_list=label_list)
        return human_facts(
            output,
            loaded.path,
            project_id=project_id,
            label_list=label_list,
            entity_root=await self._entity_root(output, loaded),
        )

    async def _entity_root(self, output: HumanOutput, loaded: LoadedThread) -> str | None:
        """Whose individuals a reviewed ABox keeps (Q-118 (b)): those of the lineage's first
        result. Edits of a recorded result follow it back; of an unrecorded one, start there.
        The reviewed result, of either kind, and the root are the Run's project's, or this
        refuses."""
        reviewed = reviewed_output_of(output, loaded.path)
        if reviewed is None:
            return None
        key, project_id = ResultKey.parse(reviewed), loaded.thread.project_id
        base = await self._of_project(key, project_id)
        if not isinstance(output.annotations, InstanceDataSet):
            return None
        instance = base.facts.instance_data if base is not None else None
        # A root names an output entry, never a carried revision of it.
        root = ResultKey(key.thread_id, key.entry_number)
        if instance is not None and instance.entity_root is not None:
            root = ResultKey.parse(instance.entity_root)
        if root != key:
            await self._of_project(root, project_id)
        return str(root)

    async def _of_project(self, key: ResultKey, project_id: ProjectId) -> ExtractionRecord | None:
        """The result, if the project recorded it; `None` where module D has no record but the
        log holds its entry as the project's (its recording failed, say), never for a carried
        revision. Anything else is refused as missing, another project's result too."""
        record = None
        owner = None
        try:
            record = await self._intake.view(key)
            owner = ProjectId.parse(record.facts.project_id)
        except DmwError as error:
            if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                raise
            stored = await self._context.storage.entries.find(key.thread_id, key.entry_number)
            if stored is not None and not key.revision:
                owner = ProjectId(stored.project_id)
        if owner != project_id:
            raise result_not_found(key)
        return record

    async def instance_data_at(self, thread_id: ThreadId, number: int) -> InstanceDataFacts:
        """The instance data entry `number` on the Thread's path holds, recorded or not: a
        step's submission or a person's reviewed set, as D reads a Run's draft output (M4).
        Its individuals are named under the entry itself, from what the entry holds alone, so
        the same entry always reads the same: a later recording elsewhere changes nothing."""
        entry = await self._context.log.entry_on_path(await self._reads.record(thread_id), number)
        data = None if entry is None else held_instance_data(entry.payload)
        if data is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This entry holds no instance data.",
                details={"resource_kind": "instance_data", "thread_id": str(thread_id)},
            )
        return instance_data_facts(data, entity_root=None)

    async def run_facts(self, thread_id: ThreadId) -> RunFacts:
        """The Thread's path as a run, for module D's run provenance."""
        loaded = await self._context.runner.load(thread_id)
        return run_facts(loaded.path, str(thread_id), await self._tool_placements(loaded.path))

    async def _tool_placements(self, path: Sequence[ThreadEntry]) -> dict[str, RecordedPlacement]:
        """Where each tool step run's step is placed, by its request (`<thread>#<entry>`): a
        tool turn's request records none, so it is read from the flattened plan of the exact
        Workflow version and content version the request names, as the run's outline has it."""
        placements: dict[str, RecordedPlacement] = {}
        for entry in path:
            payload = entry.payload
            if not isinstance(payload, ToolTurnRequestedPayload) or payload.step_key is None:
                continue
            versions = payload.versions_used
            outline = await self._context.outlines.outline(
                versions.workflow, versions.content_version
            )
            step = outline.step(payload.step_key) if outline is not None else None
            placement = recorded_placement(step.placement) if step is not None else None
            if placement is not None:
                placements[f"{entry.thread_id}#{entry.number}"] = placement
        return placements

    async def require_facts_at(self, thread_id: ThreadId, number: int) -> ExtractionFacts:
        facts = await self.facts_at(thread_id, number)
        if facts is None:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "This entry completes no output that is data: a completed annotation step, "
                "its final submission, or a reviewed annotation set.",
                details={"thread_id": str(thread_id), "entry": number},
            )
        return facts

    async def _append_problem(self, thread_id: ThreadId, number: int, error: DmwError) -> None:
        thread = await self._context.storage.threads.find(thread_id)
        if thread is None:
            return
        await self._context.log.append(
            thread,
            EntryDraft(
                author=SYSTEM_AUTHOR,
                payload=ProblemPayload(
                    kind="problem",
                    problem=RecordedProblem.of(error),
                    concerns=ProblemConcern(
                        candidate=f"{_CANDIDATE_PREFIX}{number}", step_key=None, thread_id=None
                    ),
                ),
                idempotency_key=f"{PROBLEM_KEY_PREFIX}{thread_id}#{number}",
            ),
            expected_last=None,
        )

    async def unrecorded(self, thread_id: ThreadId) -> list[UnrecordedOutput]:
        """The Run's outputs that are data whose recording failed and of which module D still
        has no record, by their problem entries, oldest first (K-2). The problem entries are
        found by their own idempotency key, through the log's index, not by reading the log;
        only if one is found is the Run loaded, once, to name each output's result. Naming it
        needs the log alone: what recording reads beside it (a label list, a turn's provenance)
        may fail now without making a recorded output look unrecorded."""
        stored = await self._context.storage.entries.with_key_prefix(
            thread_id, f"{PROBLEM_KEY_PREFIX}{thread_id}#"
        )
        failed = [
            (found.number, named)
            for found in stored
            if (named := failed_recording_of(found.entry().payload)) is not None
        ]
        if not failed:
            return []
        path = (await self._context.runner.load(thread_id)).path
        unrecorded: list[UnrecordedOutput] = []
        for problem_entry, output_entry in failed:
            output = data_output_at(path, output_entry)
            if output is not None and not await self._recorded(output):
                unrecorded.append(UnrecordedOutput(problem_entry, output_entry))
        return unrecorded

    async def _recorded(self, output: DataOutput) -> bool:
        """Whether D holds the output's result, by the key it records it under."""
        entry = recorded_entry_of(output)
        try:
            await self._intake.view(ResultKey(ThreadId.parse(entry.thread_id), entry.number))
        except DmwError as error:
            if error.code is ErrorCode.RESOURCE_NOT_FOUND:
                return False
            raise
        return True


@dataclass(frozen=True, slots=True)
class UnrecordedOutput:
    """An output whose recording failed: its problem entry and the entry that completes it,
    the one `POST /threads/{t}/entries/{n}/knowledge-data` records again."""

    problem_entry: int
    output_entry: int


def failed_recording_of(payload: object) -> int | None:
    """The output entry a problem entry of `_append_problem` names; `None` for any other
    entry. The one reader of the format `_append_problem` writes."""
    if not isinstance(payload, ProblemPayload) or payload.concerns.candidate is None:
        return None
    number = payload.concerns.candidate.removeprefix(_CANDIDATE_PREFIX)
    if number == payload.concerns.candidate or not number.isdecimal():
        return None
    return int(number)


def held_instance_data(payload: object) -> InstanceDataSet | None:
    """The instance data an entry holds, as D reads a Run's draft output (M4): a step's
    submission, a person's reviewed set, or the published result a correction fork reviews,
    frozen in its first entry (F-1)."""
    match payload:
        case (
            StepOutputPayload(output=InstanceDataSet() as data)
            | HumanInputPayload(result=InstanceDataSet() as data)
            | ForkOriginPayload(correction_base=CorrectionBase(output=data))
        ):
            return data
        case _:
            return None
