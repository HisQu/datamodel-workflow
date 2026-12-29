"""`propose_term_candidates` (curation-ui.md CU-6): an agent, or the `match_equivalent_terms`
sub-workflow through it, says which new terms of a change set may duplicate existing ones.

The proposals become the same records as the built-in matcher's, with the Thread entry
they came from: the turn's own (`agent_turn`), or the tool result it names (`tool_run`).
Embeddings stay on the PC (C-3); only scores and evidence arrive here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, Literal, override

from pydantic import Field

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import CallLine, McpToolSchema, ToolResult, ToolTitle, TypedTool
from dmw.content.public.reviews import (
    CandidateScores,
    CandidateSource,
    CandidateSourceKind,
    Evidence,
    EvidenceKind,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.refs import GitObjectId, ThreadEntryRef

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext

MAXIMUM_CANDIDATES_PER_CALL = 200


class CandidateEvidenceInput(McpToolSchema):
    kind: Literal["lexical", "semantic", "structural", "usage", "rationale"]
    text: Annotated[str, Field(min_length=1, max_length=2000)]


class CandidateInput(McpToolSchema):
    term: Annotated[str, Field(min_length=1, description="IRI of a term the change set adds.")]
    target: Annotated[str, Field(min_length=1, description="IRI of an existing term.")]
    total: Annotated[float, Field(ge=0, le=1)]
    lexical: Annotated[float | None, Field(ge=0, le=1)] = None
    semantic: Annotated[float | None, Field(ge=0, le=1)] = None
    structural: Annotated[float | None, Field(ge=0, le=1)] = None
    evidence: Annotated[list[CandidateEvidenceInput], Field(default_factory=list)]
    rationale: Annotated[str, Field(max_length=2000)] = ""


class ProposeTermCandidatesInput(McpToolSchema):
    change_set_id: str
    head: str
    """The head the candidates were computed on; a newer head refuses the call."""
    candidates: Annotated[list[CandidateInput], Field(min_length=1, max_length=200)]
    tool_run_entry: Annotated[int | None, Field(ge=1)] = None
    """The entry number of this Thread's `match_equivalent_terms` result, if they came from
    it; otherwise they are this turn's own."""


class ProposedCandidate(McpToolSchema):
    candidate_id: str
    term: str
    target: str
    total: float
    state: str


class ProposeTermCandidatesOutput(McpToolSchema):
    proposed: list[ProposedCandidate]


class ProposeTermCandidates(TypedTool[ProposeTermCandidatesInput]):
    name: ClassVar[str] = "propose_term_candidates"
    title: ClassVar[ToolTitle] = ToolTitle(
        "Propose possible duplicate terms", "Mögliche doppelte Begriffe vorschlagen"
    )
    description: ClassVar[str] = (
        "Propose that terms a change set adds may duplicate existing terms, with scores "
        "(0 to 1) and evidence. Curators then keep, merge or drop each new term in review."
    )
    action: ClassVar[Action | None] = Action.PROPOSE_CHANGE
    call_line: ClassVar[CallLine | None] = CallLine(
        en=(
            "Proposed term candidates for change set {change_set_id} → "
            "{proposed:candidate|candidates}"
        ),
        de=(
            "Begriffskandidaten für Änderungssatz {change_set_id} vorgeschlagen → "
            "{proposed:Kandidat|Kandidaten}"
        ),
    )

    @property
    @override
    def input_model(self) -> type[ProposeTermCandidatesInput]:
        return ProposeTermCandidatesInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ProposeTermCandidatesOutput

    @override
    async def run(self, context: ToolContext, arguments: ProposeTermCandidatesInput) -> ToolResult:
        if context.active.request.expected_output.kind.value != "change_set":
            raise DmwError(
                ErrorCode.TOOL_NOT_ALLOWED,
                "Only a step whose output is a change set may propose candidates.",
                details={"tool": self.name},
            )
        thread_id = context.loaded.thread.thread_id
        if arguments.tool_run_entry is not None:
            source = CandidateSource(
                kind=CandidateSourceKind.TOOL_RUN,
                thread_entry=ThreadEntryRef(thread_id, arguments.tool_run_entry),
            )
        else:
            source = CandidateSource(
                kind=CandidateSourceKind.AGENT_TURN,
                thread_entry=ThreadEntryRef(thread_id, context.active.turn.request_entry),
            )
        change_set = ChangeSetId.parse(arguments.change_set_id)
        _, collection = await context.content.project_change_sets.project_change_set(change_set)
        if collection.project_id != context.loaded.thread.project_id:
            raise DmwError(
                ErrorCode.TOOL_NOT_ALLOWED,
                "The change set belongs to another project.",
                details={"change_set_id": arguments.change_set_id},
            )
        proposed = []
        for candidate in arguments.candidates:
            evidence = [Evidence(EvidenceKind(e.kind), e.text) for e in candidate.evidence]
            if candidate.rationale.strip():
                evidence.append(Evidence(EvidenceKind.RATIONALE, candidate.rationale.strip()))
            record = await context.content.candidates.propose(
                change_set,
                head=GitObjectId.parse(arguments.head),
                term=candidate.term,
                target=candidate.target,
                scores=CandidateScores(
                    total=candidate.total,
                    lexical=candidate.lexical,
                    semantic=candidate.semantic,
                    structural=candidate.structural,
                ),
                evidence=evidence,
                source=source,
                actor=context.principal.user_id,
            )
            proposed.append(
                ProposedCandidate(
                    candidate_id=str(record.candidate_id),
                    term=record.term,
                    target=record.target,
                    total=record.scores.total,
                    state=record.state.value,
                )
            )
        return ToolResult(
            output=ProposeTermCandidatesOutput(proposed=proposed),
            recorded_arguments={
                "change_set_id": arguments.change_set_id,
                "head": arguments.head,
                "candidates": len(arguments.candidates),
                "tool_run_entry": arguments.tool_run_entry,
            },
            result_summary={"proposed": len(proposed)},
            references_read=(),
        )
