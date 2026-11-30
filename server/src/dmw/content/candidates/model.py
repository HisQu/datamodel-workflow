"""Candidate proposals and their resolutions (curation-ui.md CU-6).

A proposal says that a term the change set adds may duplicate a term at the diff base. Its
status moves only along `CANDIDATE_STATE_MACHINE`. A resolution is an edit of the change
set, made as one commit; what it did is kept with the proposal.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.ids import TypedIdentifier
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import ChangeSetId, ItemId, UserId
    from dmw.kernel.refs import GitObjectId, ThreadEntryRef


@final
class CandidateId(TypedIdentifier):
    __slots__ = ()


class CandidateState(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"
    SUPERSEDED = "superseded"
    """The new term is gone at a later head."""
    DISMISSED = "dismissed"
    """The target is gone, or a person said it is no duplicate."""


class CandidateEvent(StrEnum):
    RESOLVE = "resolve"
    SUPERSEDE = "supersede"
    DISMISS = "dismiss"


CANDIDATE_STATE_MACHINE: Final = StateMachine(
    name="term_candidate",
    transitions=[
        Transition(CandidateState.OPEN, CandidateEvent.RESOLVE, CandidateState.RESOLVED),
        Transition(CandidateState.OPEN, CandidateEvent.SUPERSEDE, CandidateState.SUPERSEDED),
        Transition(CandidateState.OPEN, CandidateEvent.DISMISS, CandidateState.DISMISSED),
    ],
)


class CandidateSourceKind(StrEnum):
    BUILTIN_LEXICAL = "builtin_lexical"
    TOOL_RUN = "tool_run"
    """A `match_equivalent_terms` result, through `propose_term_candidates`."""
    AGENT_TURN = "agent_turn"
    PERSON = "person"


@dataclass(frozen=True, slots=True)
class CandidateSource:
    kind: CandidateSourceKind
    thread_entry: ThreadEntryRef | None = None
    """For `tool_run` and `agent_turn`: the Thread entry the proposal came from."""
    person: UserId | None = None
    """For `person`: who proposed it."""


class EvidenceKind(StrEnum):
    LEXICAL = "lexical"
    SEMANTIC = "semantic"
    STRUCTURAL = "structural"
    USAGE = "usage"
    RATIONALE = "rationale"


@dataclass(frozen=True, slots=True)
class Evidence:
    kind: EvidenceKind
    text: str


@dataclass(frozen=True, slots=True)
class CandidateScores:
    """Between 0 and 1. v1 sent the breakdown but showed only the total (CU-6)."""

    total: float
    lexical: float | None = None
    semantic: float | None = None
    structural: float | None = None


class ResolutionKind(StrEnum):
    KEEP_NEW = "keep_new"
    MERGE_INTO = "merge_into"
    DROP_NEW = "drop_new"


class FieldAction(StrEnum):
    """v1's add, replace and reject per predicate (CU-6, field choices)."""

    ADD = "add"
    """Put the new term's values on the target; new labels become `skos:altLabel`."""
    REPLACE = "replace"
    """Remove the target's values in the same languages, then add the new term's."""
    SKIP = "skip"
    """Leave the target's values; the new term's are dropped."""


@dataclass(frozen=True, slots=True)
class FieldChoice:
    predicate: str
    action: FieldAction


@dataclass(frozen=True, slots=True)
class ResolutionRequest:
    """What the curator chose for one proposal."""

    kind: ResolutionKind
    field_choices: tuple[FieldChoice, ...] = ()
    """For `merge_into`; predicates not listed take the configured defaults."""
    narrower: bool = False
    """For `keep_new`: the new term becomes a narrower term of the target."""
    module: ItemId | None = None
    """For `keep_new`: the ontology module the new term moves into; `None` leaves it."""
    reason: str = ""


@dataclass(frozen=True, slots=True)
class RewrittenItem:
    """An item the resolution changed, and how often the term's IRI was rewritten in it."""

    item_id: ItemId
    kind: str
    name: str
    rewritten_uses: int
    removed_triples: int
    added_triples: int


@dataclass(frozen=True, slots=True)
class ResolutionReport:
    """What one resolution did: the items it edited and the triples it dropped (CU-6)."""

    items: tuple[RewrittenItem, ...]
    dropped_triples: tuple[str, ...]
    """N-Triples lines removed without a replacement, at most the listing limit."""
    dropped_triple_count: int
    field_outcomes: tuple[FieldChoice, ...]
    """The action applied per predicate of the new term, after the defaults."""


@dataclass(frozen=True, slots=True)
class Resolution:
    request: ResolutionRequest
    target: str
    """The target the curator merged into or kept apart from."""
    resolved_head: GitObjectId
    """The head the resolution was made on."""
    result_head: GitObjectId | None
    """The head its commit made; `None` if it changed nothing (keep new as it is)."""
    report: ResolutionReport
    actor: UserId
    at: datetime


@dataclass(frozen=True, slots=True)
class StateChange:
    state: CandidateState
    actor: UserId | None
    """`None` for the server's own changes (superseded, target gone)."""
    at: datetime
    reason: str


@dataclass(frozen=True, slots=True)
class TermCandidate:
    """`content_term_candidates`: one proposal that `term` may duplicate `target`."""

    candidate_id: CandidateId
    change_set_id: ChangeSetId
    found_at_head: GitObjectId
    term: str
    target: str
    scores: CandidateScores
    evidence: tuple[Evidence, ...]
    sources: tuple[CandidateSource, ...]
    """Proposals of the same term and target merge their evidence and sources."""
    state: CandidateState
    resolution: Resolution | None
    history: tuple[StateChange, ...]
    revision: int

    def with_state(
        self, event: CandidateEvent, *, actor: UserId | None, at: datetime, reason: str
    ) -> TermCandidate:
        """The proposal after `event`; `illegal_state_transition` along no transition."""
        state = CANDIDATE_STATE_MACHINE.apply(self.state, event)
        return replace(
            self,
            state=state,
            history=(*self.history, StateChange(state=state, actor=actor, at=at, reason=reason)),
            revision=self.revision + 1,
        )

    def needs_resolution(self, review_threshold: float) -> bool:
        """Whether the review must decide this proposal before a merge (CU-6): open, and
        scored at or above the review threshold."""
        return self.state is CandidateState.OPEN and self.scores.total >= review_threshold
