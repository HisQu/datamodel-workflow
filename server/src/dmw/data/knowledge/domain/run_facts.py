"""The recorded facts a run's and a merge's provenance graph are built from (K-3, extended:
built provisionally, awaiting acceptance).

As for an extraction result (`facts.py`), module C folds its log into `RunFacts` and module
B's change set record, check runs and approvals become `MergeFacts`; D builds the graphs from these
values alone and never reads the log or the content repository. Every field is a fact the
server recorded. Neither is stored: the graphs are rebuilt from the facts on each read, so
no stored digest depends on them.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Annotated, Literal, Self

from pydantic import Field, StringConstraints

from dmw.content.public.process import BuiltinToolRef, FlatStepKey
from dmw.content.public.reviews import ReviewDecisionId
from dmw.content.public.versioning import ChangeSetEvent
from dmw.data.knowledge.domain.facts import (
    RecordedAgent,
    RecordedPlacement,
    RecordedRoute,
)
from dmw.data.knowledge.domain.values import KeyName, KnowledgeModel, ShortText
from dmw.kernel.checks import CheckKind, CheckStatus
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.reference_texts import (
    CollectionIdText,
    CollectionVersionRefText,
    ConnectorIdText,
    ProjectIdText,
    ThreadEntryRefText,
    ThreadIdText,
    UserIdText,
    VersionRefText,
    parsed_by,
)
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.public.project import CheckRun
    from dmw.content.public.reviews import ReviewDecision
    from dmw.content.public.versioning import ChangeSetRecord
    from dmw.kernel.ids import ItemId, ProjectId
    from dmw.kernel.refs import VersionRef

Sha256Hex = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class RecordedFile(KnowledgeModel):
    """A `workspace_file` value: a file in the host's workspace, which stays on the host's
    PC. Its path, the digest the connector read when a tool run read it, and the key-value
    metadata stated with the value (`WorkspaceFileValue.metadata`)."""

    path: Annotated[str, StringConstraints(min_length=1, max_length=1000)]
    sha256: Sha256Hex | None = None
    size_bytes: Annotated[int, Field(ge=0)] | None = None
    metadata: dict[str, str] = Field(default_factory=dict)


class UsedValue(KnowledgeModel):
    """One input a step run used."""

    input: KeyName
    """The step's input slot or tool input it filled."""
    entry: ThreadEntryRefText | None
    """The entry that holds the value, when an earlier output was bound to the input; `None`
    for a value the run's start, a selector or the request itself gave."""
    references_read: tuple[str, ...] = ()
    """Every version reference the value was read from, sorted."""
    source: Literal["selector", "input"] | None = None
    """For a value no entry holds: a binding's selector computed it, or the run gave it to
    the input (its start value, a picked item read in its place, or nothing for an optional
    input left empty)."""
    file: RecordedFile | None = None


class GeneratedValue(KnowledgeModel):
    """One output a step run generated: the entry that records it."""

    entry: ThreadEntryRefText
    part: KeyName
    """The output's name; `result` for an agent's submission or a person's answer."""
    file: RecordedFile | None = None
    extraction_result: bool = False
    """Whether this output is recorded as an extraction result (`data_output_at`), so the run
    graph types its extraction IRI as `dmwp:ExtractedStatements` and derives it from this output."""


class RecordedToolCall(KnowledgeModel):
    """One DMW tool call an agent made during a step run: names and IDs only (no arguments,
    no result text, no document contents)."""

    entry: ThreadEntryRefText
    tool: KeyName
    outcome: ShortText
    """`ok`, or the problem code."""
    started_at: datetime
    """When the server received the call (server clock)."""
    references_read: tuple[str, ...] = ()
    """Every version reference the call read, sorted and distinct."""


class StepRunFacts(KnowledgeModel):
    """One run of one step: an agent turn, a tool turn, or a person's answer to a request."""

    kind: Literal["agent", "tool", "person"]
    step_key: FlatStepKey
    request: ThreadEntryRefText
    """The entry that requested the run (`InstanceIris.step_run`)."""
    result: ThreadEntryRefText | None
    """The entry that records its end: the turn's result or the person's answer; `None`
    while it runs or waits."""
    outcome: ShortText | None
    """How it ended, as recorded (`completed`, `failed`, …); a person's answer is
    `answered`."""
    placement: RecordedPlacement | None
    step: VersionRefText | None
    """The step definition version it ran; `None` for an ad hoc agent turn."""
    versions_used: tuple[str, ...]
    """Every other exact version reference its request names (Workflow, prompt, tool, skills,
    instructions) and its tool calls read, sorted and distinct."""
    builtin_tool: Annotated[str, parsed_by(BuiltinToolRef.parse)] | None = None
    """The built-in tool (`builtin:<name>@<version>`) a tool step ran, if not an item tool."""
    content_version: CollectionVersionRefText | None = None
    """The project content version its request names; `None` for a person's step."""
    corpus_version: CollectionVersionRefText | None = None
    source_version: CollectionVersionRefText | None = None
    """A hosted source's commit a tool input read."""
    subject: str | None = None
    """The document version or segment the Thread works on, as its request names it."""
    used: tuple[UsedValue, ...]
    generated: tuple[GeneratedValue, ...]
    tool_calls: tuple[RecordedToolCall, ...] = ()
    """The DMW tool calls an agent made during the step run, in path order."""
    server_version: ShortText | None = None
    """The DMW server version that recorded the request; `None` for a person's step."""
    route: RecordedRoute | None = None
    """An agent turn's route."""
    ran: RecordedAgent | None = None
    """What actually ran an agent turn, as the connector reported it."""
    connector_id: ConnectorIdText | None = None
    performed_by: UserIdText | None = None
    """The person who answered a request."""
    requested_by: UserIdText | None = None
    host: UserIdText
    """The host when the run was requested: on whose behalf it ran."""
    requested_at: datetime
    """When the server recorded the request entry (server clock)."""
    ended_at: datetime | None = None
    """When the server recorded the finish or answer entry (server clock)."""


class RunFacts(KnowledgeModel):
    """A Thread as a run: who hosts it, the Workflow version it follows, and each of its own
    step runs, in order (a fork's run starts at its fork)."""

    project_id: ProjectIdText
    thread_id: ThreadIdText
    host: UserIdText
    """The host at the run's start (a fork's: whoever forked); each step run names its own."""
    started_by: UserIdText
    started_at: datetime
    workflow: VersionRefText | None
    """`None` for a Thread without a Workflow."""
    collections: tuple[CollectionIdText, ...] = ()
    """The IDs of every collection whose version the run bound or its requests named, sorted,
    so a reference read during a step whose request named no corpus still resolves as a
    collection version rather than an item version."""
    step_runs: tuple[StepRunFacts, ...]


class RecordedCheckResult(KnowledgeModel):
    """One check's result in a check run, in the run's order (the model's first)."""

    check_id: ShortText
    kind: CheckKind
    status: CheckStatus
    title: str | None = None


class RecordedCheckRun(KnowledgeModel):
    check_run_id: ShortText
    checked: CollectionVersionRefText
    """The change set head the run checked."""
    ran_at: datetime
    status: CheckStatus
    results: tuple[RecordedCheckResult, ...]


class RecordedApproval(KnowledgeModel):
    """A curator's approval of the head that was merged, made before the merge, by its
    review decision; a curator's second one too (`head_approvals`)."""

    approval_id: Annotated[str, parsed_by(ReviewDecisionId.parse)]
    curator: UserIdText
    approved_at: datetime
    covered: tuple[VersionRefText, ...] = ()
    """The versions at that head of the changed items the decision recorded covering (the
    items its curator curated), sorted; what of it counted is the project's rules' (R-2)."""


class MergeFacts(KnowledgeModel):
    """A merged change set: what it replaced, what it made, who merged it, who approved the
    head that was merged and which changed item versions each approval and the merge itself
    covered, and that head's checks."""

    project_id: ProjectIdText
    change_set_id: Annotated[str, parsed_by(ChangeSetId.parse)]
    base: CollectionVersionRefText
    """The content version the change set started from."""
    head: CollectionVersionRefText
    """The change set head that was reviewed and merged."""
    merged: CollectionVersionRefText
    """The new content version the merge made."""
    curator: UserIdText
    merged_at: datetime
    approvals: tuple[RecordedApproval, ...]
    """In the order they were made."""
    changed: tuple[VersionRefText, ...] = ()
    """The version at the merged head of each item the change set changed, sorted: the
    version the merged content version selects, since a merge refuses an item both sides
    changed. An item the head removed has none."""
    merge_covered: tuple[VersionRefText, ...] = ()
    """The versions at the head of the changed items the merge decision itself covered,
    sorted: merging is the merging person's approval of them (R-2), as a curator, as their own
    routine work (F-A) or by the installation's standing, which the decision does not tell
    apart. Empty without a recorded merge decision on that head. An item the head removed
    has no version there, so its removal's coverage is not among them."""
    check_runs: tuple[RecordedCheckRun, ...]

    @classmethod
    def of(  # noqa: PLR0913 - the record and what was decided and checked on its head
        cls,
        record: ChangeSetRecord,
        project_id: ProjectId,
        check_run: CheckRun | None,
        approvals: Sequence[ReviewDecision],
        *,
        merge: ReviewDecision | None,
        at_head: Mapping[ItemId, VersionRef],
    ) -> Self:
        """The facts of a merged change set as module B records it, in the project
        `project_id`, with `check_run`, each of `approvals` and the `merge` decision only if
        it is of the head that was merged, and `at_head`, the version at that head of each
        item it changed; `illegal_state_transition` for a change set that is not merged."""
        merged = next(
            (entry for entry in reversed(record.history) if entry.event is ChangeSetEvent.MERGE),
            None,
        )
        if record.merge is None or merged is None:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "This change set is not merged, so it has no merge to describe.",
                details={"change_set_id": str(record.change_set_id), "state": str(record.state)},
            )
        collection = record.collection_id
        head = record.merge.change_set_head
        return cls(
            project_id=str(project_id),
            change_set_id=str(record.change_set_id),
            base=str(CollectionVersionRef(collection, record.base_commit)),
            head=str(CollectionVersionRef(collection, head)),
            merged=str(CollectionVersionRef(collection, record.merge.merge_commit)),
            curator=str(merged.actor),
            merged_at=merged.at,
            changed=tuple(sorted({str(version) for version in at_head.values()})),
            approvals=tuple(
                RecordedApproval(
                    approval_id=str(approval.decision_id),
                    curator=str(approval.reviewer),
                    approved_at=approval.at,
                    covered=_covered(approval, at_head),
                )
                for approval in approvals
                if approval.reviewed_head == head
            ),
            merge_covered=(
                _covered(merge, at_head)
                if merge is not None and merge.reviewed_head == head
                else ()
            ),
            check_runs=(
                (_check_run(check_run),)
                if check_run is not None and check_run.version.commit == head
                else ()
            ),
        )


def _covered(decision: ReviewDecision, at_head: Mapping[ItemId, VersionRef]) -> tuple[str, ...]:
    versions = (at_head.get(item.item_id) for item in decision.covered_items)
    return tuple(sorted({str(version) for version in versions if version is not None}))


def _check_run(run: CheckRun) -> RecordedCheckRun:
    return RecordedCheckRun(
        check_run_id=str(run.check_run_id),
        checked=str(run.version),
        ran_at=run.ran_at,
        status=run.status,
        results=tuple(
            RecordedCheckResult(
                check_id=result.check_id, kind=result.kind, status=result.status, title=result.title
            )
            for result in run.results
        ),
    )
