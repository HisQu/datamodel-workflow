"""Ports module C needs from outside, filled in at composition (threads.md, Required
interfaces). Module C never imports module A; the composition root adapts A to these."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta  # noqa: TC003 - used in runtime dataclass annotations
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal, Protocol

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.public.project import ItemLocation
    from dmw.content.public.reviews import ReviewDecisionKind
    from dmw.data import (
        AcceptanceSubject,
        AcceptedInstanceData,
        BulkMark,
        CurationDecisionKind,
        DecidedExtraction,
        ExtractionRecord,
        ResultReference,
        RunResults,
    )
    from dmw.kernel.action_decisions import AccessRemedy
    from dmw.kernel.checks import ReasoningProfile
    from dmw.kernel.config import ChangeKind
    from dmw.kernel.ids import (
        AgentSessionKey,
        ChangeSetId,
        ConnectorId,
        ItemId,
        ProjectId,
        ThreadId,
        TurnId,
        UserId,
    )
    from dmw.kernel.refs import VersionRef


type PersonalMemoryPolicyName = Literal["keep", "confirm", "off"]
"""A person's own setting for the memories their agents save for them, by its value
(memory.md MEM-2's agent memory policy)."""

type ToolApprovalName = Literal["automatic", "ask_in_app"]
"""A PC owner's tool approval setting in the web app, by its value (`ToolRunStart.approval`)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class MemoryRights:
    """What one person may do with memories in one project now, as module A answers it
    (memory.md MEM-2; ADR-0031 D5, built provisionally, awaiting acceptance)."""

    read: bool
    """`read_project`: keep their own memories, and have their agent save and read them.
    Every memory is its owner's alone (J-01 (a)); no project right reaches another's."""
    administer: bool
    """`manage_members`: run the cleanup."""


class MemoryPermissions(Protocol):
    """Module A's answers for memories: a person's rights in a project, asked afresh for
    each operation, and their own personal memory setting (their profile's)."""

    async def rights(self, project_id: ProjectId, user: UserId) -> MemoryRights: ...

    async def personal_policy(self, user: UserId) -> PersonalMemoryPolicyName:
        """What becomes of a memory the person's agent saves for them."""
        ...


@dataclass(frozen=True, slots=True)
class PreferredReasoningLevels:
    """Module A's preferred levels, by agent ID: the person's, then the installation's."""

    personal: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    installation: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))


NO_PREFERRED_LEVELS = PreferredReasoningLevels()


class ReasoningLevelPreferences(Protocol):
    """Module A's preferred reasoning levels for one person, by agent: their own, and the
    installation's (Johannes, 3 Nov 16:51). Module C decides which applies."""

    async def preferred_levels(self, user: UserId) -> PreferredReasoningLevels: ...


class RunPermission(StrEnum):
    """A project permission a built-in tool's effect runs under, for the person who confirmed
    it; module A decides who holds it. A Run whose Workflow has such a step needs it of whoever
    starts the Run or answers its person steps, so nobody finds out at its end (Johannes, 17 Nov
    09:07, IM-DATA-MODEL; built provisionally, awaiting acceptance)."""

    MAKE_RELEASE = "make_release"
    """F17: make and publish a release."""


class RunPermissions(Protocol):
    """Module A's decision on a `RunPermission` for one person: asked when a Run starts, is
    forked or switched, when its person steps are answered and afresh when the built-in step
    runs under it (F17)."""

    async def refusal(
        self, project_id: ProjectId, actor: UserId, needs: Collection[RunPermission]
    ) -> Mapping[str, JsonValue] | None:
        """None when the active `actor` holds every one of `needs`; otherwise module A's refusal
        of the first they lack: the action, the refusal, its concern and its remedy."""
        ...

    async def proposal_refusal(
        self, project_id: ProjectId, actor: UserId
    ) -> Mapping[str, JsonValue] | None:
        """As `refusal`, for PROPOSE_CHANGE, the right to open a fork (`fork_refusal`)."""
        ...


@dataclass(frozen=True, slots=True)
class DraftFile:
    path: str
    content: bytes


@dataclass(frozen=True, slots=True)
class DraftPullRequest:
    """What a built-in step asks module A's GitHub App to propose: files on a new branch."""

    repository: str
    """`owner/name`, or a Git address, on the App's GitHub host; module A resolves it."""
    base_branch: str
    branch: str
    files: tuple[DraftFile, ...]
    commit_message: str
    title: str
    body: str
    base_commit: str | None = None
    """The commit the branch is cut from; `None`: the base branch's head."""


@dataclass(frozen=True, slots=True)
class OpenedDraftPullRequest:
    number: int
    url: str
    branch: str
    commit: str
    already_open: bool
    """True: an earlier run of the same step opened it."""
    base_rewritten: bool = False
    """True: the base branch no longer holds the base commit; the draft says so."""


class DraftPullRequests(Protocol):
    """Module A's GitHub App, writing what a person confirmed as the installation (ADR-0037
    D8; built provisionally, awaiting acceptance): a new branch with the files and a draft pull
    request from it, never a merge. An ontology release and a change proposed upstream (M6)
    both write through it."""

    async def open_draft_pull_request(self, draft: DraftPullRequest) -> OpenedDraftPullRequest: ...


@dataclass(frozen=True, slots=True)
class CuratorStanding:
    """Module A's answers for one curator's decision on a change set (reviews.md R-1, R-2;
    ADR-0026-D7), as the review routes get them."""

    covered_items: frozenset[ItemLocation]
    grants: tuple[str, ...]
    """The curator assignments that cover them now, for the decision to keep (Q-67)."""
    second_reviewer_required: Callable[[UserId, ChangeKind, ItemLocation], bool]
    """Whether an author's own coverage of an item whose change is of a class needs a second
    reviewer (R-2; ADR-0028-D1, D3): module A's answer per author and item (accounts.md
    ST-2)."""


class ChangeSetCuration(Protocol):
    """Module A's curation answers for a Thread's review step, asked afresh when a curator
    answers and again when the merge they asked for runs."""

    async def standing(
        self,
        project_id: ProjectId,
        actor: UserId,
        touched: Sequence[ItemLocation],
        decision: ReviewDecisionKind,
        *,
        change_set_id: ChangeSetId | None,
    ) -> CuratorStanding:
        """For an active `actor`; `PERMISSION_DENIED` if they cover none of `touched`: by
        curating it, or as an author of `change_set_id` whose routine work it is (F-A)."""
        ...

    async def merges_corpus_change(self, actor: UserId, change_set_id: ChangeSetId) -> bool:
        """Whether an active `actor` may merge the corpus change set alone, as the Reviews
        page's merge asks: they curate its corpus, or it is their own import."""
        ...


class RunResultErasure(Protocol):
    """Module D's results a set of Runs recorded, for their erasure (F158 part 3)."""

    async def results_of_runs(
        self, project_id: ProjectId, thread_ids: Sequence[ThreadId]
    ) -> RunResults:
        """Their results, and what keeps them: a release that holds one, or a result of
        another Run in their lineages."""
        ...

    async def erase(self, project_id: ProjectId, results: Sequence[str]) -> int:
        """Exactly these results, with their graphs; how many went."""
        ...


class ResultDecisions(Protocol):
    """Module D's results as an acceptance step decides them (ADR-0026 slice 3a)."""

    async def view(self, source: ResultReference) -> ExtractionRecord: ...

    async def lineage(self, source: ResultReference) -> list[ExtractionRecord]:
        """Every record of the result's lineage, as accepting it reads them (K-9)."""
        ...

    async def claim_acceptance(
        self, source: ResultReference, *, thread_id: ThreadId, step_key: str
    ) -> AcceptanceSubject:
        """The step that decides the result: this one, unless another claimed it first."""
        ...

    async def require_checks_pass(
        self,
        sources: Sequence[ResultReference],
        *,
        answer_key: str | None = None,
        reasoning_profile: ReasoningProfile | None = None,
    ) -> None:
        """Before accepting: `acceptance_blocked_by_checks` unless the results' instance data
        passes its checks together, reasoning first in `reasoning_profile` (the engine's own
        when `None`), then the shapes, and states no interpretive claim (E3, R6, R8). One
        result, or every part of one vita. `answer_key` as `decide` takes it: an answer that
        decided them all already is not checked again."""
        ...

    async def decide(  # noqa: PLR0913 - keyword-only facts of one decision
        self,
        source: ResultReference,
        *,
        kind: CurationDecisionKind,
        comment: str,
        curator: UserId,
        answer_key: str | None = None,
        bulk: BulkMark | None = None,
    ) -> DecidedExtraction:
        """Decide once per answer key, after the caller checked who curates the result;
        `bulk`: as one of several results decided together (#100), only while module D's
        `bulk_refusal` lets it go with others."""
        ...


class AcceptedInstanceDataReads(Protocol):
    """Module D's accepted instance data (`KnowledgeData.accepted_data`), statement by statement
    (K-9): what a tool's `accepted_instance_data` input is frozen as, and each statement's
    body again when the running tool's connector reads it."""

    async def accepted_instance_data(
        self, project_id: ProjectId, document: VersionRef | None = None
    ) -> AcceptedInstanceData: ...

    async def accepted_statement(self, reference: str, document: VersionRef | None) -> str:
        """One statement's canonical N-Triples, as `accepted_instance_data` gave it."""
        ...


class ResultCuration(Protocol):
    """Module A's answer for a result's acceptance step (ADR-0026 slice 3a): whether a
    person curates the result, asked afresh at each answer."""

    async def curates(self, actor: UserId, record: ExtractionRecord) -> bool: ...


@dataclass(frozen=True, slots=True)
class AutoSettlePolicy:
    """One person whose inactive Threads settle themselves in their own list (F69)."""

    user_id: UserId
    inactive_for: timedelta
    project_ids: tuple[ProjectId, ...]
    """The projects whose Threads they list."""


class AutoSettlePolicies(Protocol):
    """Module A's answer to who chose auto-settle, after how long, and in which projects."""

    async def auto_settling(self) -> Sequence[AutoSettlePolicy]: ...


class PeoplePermissions(Protocol):
    """Module A's facts about people in a project's Runs: who may answer a person step (F44:
    only their snoozes wake), and what each follower's viewer section offers (W-22). Module C
    applies its own rules around them: the Thread's writer rule, and a memory review's own
    owner."""

    async def may_comment(
        self, project_id: ProjectId, people: Collection[UserId]
    ) -> frozenset[UserId]:
        """The active ones among `people` who may comment in the project."""
        ...

    async def may_propose(
        self, project_id: ProjectId, people: Collection[UserId]
    ) -> frozenset[UserId]:
        """The active ones among `people` who may propose changes in the project."""
        ...

    async def may_remove(
        self, project_id: ProjectId, people: Collection[UserId]
    ) -> frozenset[UserId]:
        """The active ones among `people` who may erase the project's Runs with everything
        they wrote, as the erasure route admits them (F158 part 3)."""
        ...

    async def see_others_runs(
        self, project_id: ProjectId, people: Collection[UserId]
    ) -> frozenset[UserId]:
        """The active ones among `people` who see every Run in the project, not only those
        they take part in (`RunVisibility`)."""
        ...

    async def lacking_run(
        self, project_id: ProjectId, people: Collection[UserId], needs: Collection[RunPermission]
    ) -> Mapping[UserId, AccessRemedy | None]:
        """Those among `people` who lack one of `needs`, what a Run's Workflow needs of whoever
        answers it, each with what would open the first they lack, as module A names it."""
        ...

    async def missing_remedies(
        self,
        project_id: ProjectId,
        *,
        lacking_comment: Collection[UserId],
        lacking_propose: Collection[UserId],
    ) -> tuple[Mapping[UserId, AccessRemedy], Mapping[UserId, AccessRemedy]]:
        """What would open COMMENT for each of `lacking_comment`, and PROPOSE_CHANGE for each
        of `lacking_propose`, as module A names it to them (GS-8)."""
        ...

    async def curating(
        self, project_id: ProjectId, people: Collection[UserId], items: Sequence[ItemLocation]
    ) -> frozenset[UserId]:
        """The active ones among `people` who curate one of `items` (a change set review's)."""
        ...


class LibraryPinPermission(Protocol):
    """Module A's admission of library pins (JD-2) for the acting user, as for a person:
    they read each library, and its list of pinning projects admits the project."""

    async def require_pinnable(
        self, project_id: ProjectId, actor: UserId, libraries: Collection[ProjectId]
    ) -> None:
        """Return if permitted; otherwise raise `PERMISSION_DENIED`."""
        ...


class RemovedProjects(Protocol):
    """Module A's lifecycle of projects (F121): a deleted project grants nobody anything, so
    the work nobody asked for in it now, a batch's next round or a source update's Thread,
    waits until an administrator restores it."""

    async def is_removed(self, project_id: ProjectId) -> bool:
        """True while the project is deleted, being purged or purged."""
        ...


class LargeBatchRule(Protocol):
    """Module A's project rule `large_batch_pilot_above` (accounts.md ST-1; R10)."""

    async def pilot_above(self, project_id: ProjectId) -> int | None:
        """Above how many plannable documents a batch needs its pins first; None, off."""
        ...


class ProjectReaders(Protocol):
    """Module A's `read_project` for the person a connector turn runs for, its host (Q-42),
    asked before each send and each source read. Their access ending fails the turn, where a
    deleted project (`RemovedProjects`) holds it until a restore, so that is asked first."""

    async def may_read(self, project_id: ProjectId, user: UserId) -> bool:
        """True while `user` is active and may read the project."""
        ...


class ParticipantDirectory(Protocol):
    """Display names of users, for the pending-messages block and preambles (T-6), and of
    projects, for naming a library to a PC owner (connector.md TA-2)."""

    async def display_names(self, user_ids: Collection[UserId]) -> Mapping[str, str]:
        """User ID text → display name, for the users that exist."""
        ...

    async def project_name(self, project_id: ProjectId) -> str | None:
        """The project's name; `None` if it does not exist."""
        ...


@dataclass(frozen=True, slots=True)
class AuthenticatedConnectorIdentity:
    connector_id: ConnectorId
    user_id: UserId


@dataclass(frozen=True, slots=True)
class IssuedSessionToken:
    token: str
    """Sent to the connector once in `turn.start`; never stored or logged."""
    expires_at: datetime


class ConnectorIdentity(Protocol):
    """Module A's connector devices (ADR-0009): challenges, signatures, revocation."""

    def issue_challenge(self) -> tuple[str, str]:
        """A fresh nonce and the server origin it is for."""
        ...

    async def authenticate(
        self, *, nonce: str, connector_id: ConnectorId, signature: str
    ) -> AuthenticatedConnectorIdentity:
        """`authentication_required` or `connector_revoked` if not a valid device."""
        ...

    async def is_active(self, connector_id: ConnectorId) -> bool:
        """The device is active and its user enabled."""
        ...

    async def tool_approval(self, connector_id: ConnectorId) -> ToolApprovalName:
        """Its owner's tool approval setting in the web app; `ask_in_app` for a device that is
        not active, so nothing runs unasked on its word."""
        ...

    async def switched_off_tools(self, connector_id: ConnectorId) -> frozenset[ItemId]:
        """The tools its owner switched off on it in the web app: no version of them runs
        there. None for a device that is not active, which runs nothing anyway."""
        ...


class SessionTokens(Protocol):
    """Module A's scoped tokens for the MCP endpoint (mcp-endpoint.md, Tokens)."""

    async def issue(  # noqa: PLR0913 - keyword-only facts of one session
        self,
        *,
        host: UserId,
        project_id: ProjectId,
        thread_id: ThreadId,
        session_key: AgentSessionKey,
        connector_id: ConnectorId,
        skills_as_files: bool,
    ) -> IssuedSessionToken:
        """`skills_as_files`: the connector agreed `run_boxes/1`, so the session's skills are
        files in the Run's box, fetched with this token, and never MCP skill reads (T-3c)."""
        ...

    async def revoke_session(self, session_key: AgentSessionKey) -> None: ...

    async def revoke_thread(self, thread_id: ThreadId) -> None: ...

    async def revoke_connector(self, connector_id: ConnectorId) -> None: ...


@dataclass(frozen=True, slots=True)
class ToolUploadGrant:
    """What a presented upload token is good for: one tool turn on one connector."""

    turn_id: TurnId
    connector_id: ConnectorId


class ToolUploadTokens(Protocol):
    """Module A's scoped tokens for uploading a tool turn's large outputs (processes.md
    P-7): one per turn, sent in `turn.start`, revoked once the turn's result is recorded."""

    async def issue(
        self,
        *,
        host: UserId,
        project_id: ProjectId,
        thread_id: ThreadId,
        turn_id: TurnId,
        connector_id: ConnectorId,
    ) -> IssuedSessionToken: ...

    async def authenticate(self, token: str) -> ToolUploadGrant | None:
        """The grant of a valid, unrevoked upload token; `None` for anything else."""
        ...

    async def revoke_turn(self, turn_id: TurnId) -> None: ...
