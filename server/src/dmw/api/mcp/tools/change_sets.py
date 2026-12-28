"""`read_change_set` and `resubmit_change_set` (mcp-endpoint.md, Change sets): an agent
reads a change set of its project compactly, and resubmits one its Thread opened once it
has answered the review with new commits (`propose_change_set` with `change_set_id`)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, Final, override

from pydantic import Field

from dmw.accounts import Action
from dmw.api.discussion_reading import subjects_read_by
from dmw.api.mcp.tool_framework import CallLine, McpToolSchema, ToolResult, ToolTitle, TypedTool
from dmw.api.mcp.tools.change_set_digest import (
    ChangeSetDigest,
    ChangeSetReads,
    DigestPage,
    change_set_digest,
)
from dmw.api.merge_rules import second_reviewer_required
from dmw.api.routes.content.change_sets.change_set_bodies import CheckRunBody
from dmw.content.public.services import review_subjects
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.content.public.project import ChangeSetView
    from dmw.kernel.refs import GitObjectId

DEFAULT_TOKEN_BUDGET: Final = 2000
MAXIMUM_TOKEN_BUDGET: Final = 8000
MAXIMUM_UNITS_PER_PAGE: Final = 100
MAXIMUM_TRIPLES_PER_UNIT: Final = 20


async def _project_change_set(context: ToolContext, change_set_id: str) -> ChangeSetView:
    """The change set, if it belongs to the Thread's project; else not found, as if it did
    not exist (security review M-3)."""
    view = await context.content.project_change_sets.change_set_view(
        ChangeSetId.parse(change_set_id)
    )
    if view.project_id != context.loaded.thread.project_id:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "This project has no change set with this ID.",
            details={"resource_kind": "change_set"},
        )
    return view


def _version(view: ChangeSetView, commit: GitObjectId) -> str:
    return str(CollectionVersionRef(collection_id=view.record.collection_id, commit=commit))


class ReadChangeSetInput(McpToolSchema):
    change_set_id: str
    offset: Annotated[int, Field(ge=0)] = 0
    """The first review unit of the page."""
    limit: Annotated[int, Field(ge=1, le=MAXIMUM_UNITS_PER_PAGE)] = 20
    triples_per_unit: Annotated[int, Field(ge=0, le=MAXIMUM_TRIPLES_PER_UNIT)] = 3
    """Added and removed N-Triples shown per unit; the counts are always complete."""
    token_budget: Annotated[int, Field(ge=200, le=MAXIMUM_TOKEN_BUDGET)] = DEFAULT_TOKEN_BUDGET
    """At most this many tokens (estimated) of units after the header; the first unit
    always comes."""


class ReadChangeSet(TypedTool[ReadChangeSetInput]):
    name: ClassVar[str] = "read_change_set"
    title: ClassVar[ToolTitle] = ToolTitle("Read a change set", "Änderungssatz lesen")
    description: ClassVar[str] = (
        "Read a change set of this project compactly: title, description, state, base and "
        "head, changed items, checks, conflicts, decisions, candidate duplicates, the "
        "discussion, and a page of review units with their diff excerpts and marks."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en=(
            "Read change set {change_set_id} → {state:status}, "
            "{units} of {total_units:review unit|review units}"
        ),
        de=(
            "Änderungssatz {change_set_id} gelesen → {state:status}, {units} von "
            "{total_units:Prüfeinheit|Prüfeinheiten}"
        ),
    )

    @property
    @override
    def input_model(self) -> type[ReadChangeSetInput]:
        return ReadChangeSetInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ChangeSetDigest

    @override
    async def run(self, context: ToolContext, arguments: ReadChangeSetInput) -> ToolResult:
        view = await _project_change_set(context, arguments.change_set_id)
        change_set_id = view.record.change_set_id
        content = context.content
        reads = ChangeSetReads(
            review=await content.reviews.review_view(
                change_set_id,
                caller_covered=frozenset(),
                second_reviewer_required=await second_reviewer_required(
                    context.merge_rules, view.project_id
                ),
            ),
            units=await content.review_marks.units_and_marks(change_set_id),
            candidates=await content.candidates.list_candidates(change_set_id),
            discussion=await content.discussions.discussion_of(
                view.project_id,
                review_subjects(view),
                reads=subjects_read_by(context.threads, context.principal.user_id),
            ),
            opened_here=await context.threads.tool_support.change_set_opened_here(
                context.loaded.thread.thread_id, str(change_set_id)
            ),
        )
        characters_per_token = context.threads.settings.preparation.estimated_characters_per_token
        digest = change_set_digest(
            reads,
            DigestPage(
                offset=arguments.offset,
                limit=arguments.limit,
                triples_per_unit=arguments.triples_per_unit,
                maximum_characters=min(
                    arguments.token_budget * characters_per_token,
                    context.settings.maximum_tool_result_characters,
                ),
            ),
        )
        return ToolResult(
            output=digest,
            recorded_arguments={
                "change_set_id": arguments.change_set_id,
                "offset": arguments.offset,
                "limit": arguments.limit,
                "triples_per_unit": arguments.triples_per_unit,
                "token_budget": arguments.token_budget,
            },
            result_summary={
                "state": digest.state,
                "head": digest.head,
                "units": len(digest.units),
                "total_units": digest.total_units,
            },
            references_read=(
                _version(view, reads.units.head),
                _version(view, reads.review.change_set.diff.base),
            ),
        )


class ResubmitInput(McpToolSchema):
    change_set_id: str
    reason: Annotated[str, Field(min_length=1, max_length=2000)]
    """What changed since it was sent back; the curators read it in the history."""


class ResubmitOutput(McpToolSchema):
    change_set_id: str
    state: str
    head: str
    checks: CheckRunBody | None


class ResubmitChangeSet(TypedTool[ResubmitInput]):
    name: ClassVar[str] = "resubmit_change_set"
    title: ClassVar[ToolTitle] = ToolTitle(
        "Resubmit a change set", "Änderungssatz erneut einreichen"
    )
    description: ClassVar[str] = (
        "Resubmit a sent-back change set this Thread opened, after adding the commits that "
        "answer the review with propose_change_set; its checks run again."
    )
    action: ClassVar[Action | None] = Action.PROPOSE_CHANGE
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Resubmitted change set {change_set_id} → {state:status}",
        de="Änderungssatz {change_set_id} erneut eingereicht → {state:status}",
    )

    @property
    @override
    def input_model(self) -> type[ResubmitInput]:
        return ResubmitInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ResubmitOutput

    @override
    async def run(self, context: ToolContext, arguments: ResubmitInput) -> ToolResult:
        view = await _project_change_set(context, arguments.change_set_id)
        opened = await context.threads.tool_support.change_set_opened_here(
            context.loaded.thread.thread_id, arguments.change_set_id
        )
        if not opened:
            raise DmwError(
                ErrorCode.TOOL_NOT_ALLOWED,
                "Resubmit only a change set this Thread opened.",
                details={"change_set_id": arguments.change_set_id},
            )
        resubmitted = await context.content.project_change_sets.resubmit_change_set(
            view.record.change_set_id, actor=context.principal.user_id, reason=arguments.reason
        )
        output = ResubmitOutput(
            change_set_id=arguments.change_set_id,
            state=resubmitted.record.state.value,
            head=str(resubmitted.diff.head),
            checks=(
                CheckRunBody.of(resubmitted.check_run)
                if resubmitted.check_run is not None
                else None
            ),
        )
        return ToolResult(
            output=output,
            recorded_arguments={
                "change_set_id": arguments.change_set_id,
                "reason": arguments.reason,
            },
            result_summary={"state": output.state, "head": output.head},
            references_read=(_version(view, resubmitted.diff.head),),
        )
