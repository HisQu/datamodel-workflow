"""Runs `builtin:propose_upstream_change@1` (M6, the ontology loop; built provisionally
2026-12-03, awaiting Johannes): the change set a curator asked to merge in the review step,
proposed to its pinned modules' upstream repository as a draft pull request.

It acts as that curator (`reviewed_merge`, as the merge step does), after module A answers
afresh that they hold `make_release` (reused, built provisionally, awaiting Johannes's
acceptance). Module B prepares the files at the reviewed head; module A's GitHub App opens
the pull request, which finds the same one again by its content, so after a stop the server
runs the step again. The text output, recorded on the Run, names the pull request.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.public.process import ValueKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from dmw.threads.ports import DraftFile, DraftPullRequest
from dmw.threads.preparation.step_catalogue.upstream_proposal_catalogue import (
    ALREADY_OPEN_MARK,
    BASE_REWRITTEN_MARK,
    MOVED_MARK,
    NOTHING_UPSTREAM,
    PROPOSE_UPSTREAM_CHANGE,
    PROPOSED_CHANGE_SET_INPUT,
    PULL_REQUEST_OUTPUT,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.authorizing_answers import require_tool_permission
from dmw.threads.services.tool_turns.change_set_merges import reviewed_merge

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import PreparedUpstreamChange
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import DraftPullRequests, OpenedDraftPullRequest, RunPermissions
    from dmw.threads.services.thread_log.log import ThreadLog


@final
class UpstreamProposalEffects:
    __slots__ = ("_content", "_log", "_permission", "_pull_requests", "_storage")

    def __init__(
        self,
        storage: ThreadsStorage,
        log: ThreadLog,
        content: ContentModule,
        permission: RunPermissions | None,
        pull_requests: DraftPullRequests | None,
    ) -> None:
        self._storage = storage
        self._log = log
        self._content = content
        self._permission = permission
        self._pull_requests = pull_requests

    async def run(
        self, turn: TurnRecord, request: ToolTurnRequestedPayload
    ) -> dict[str, ToolValue]:
        reviewed = await reviewed_merge(
            self._content,
            self._storage,
            self._log,
            turn,
            request,
            input_name=PROPOSED_CHANGE_SET_INPUT,
        )
        actor = UserId.parse(reviewed.author.user_id)
        await require_tool_permission(self._permission, turn, PROPOSE_UPSTREAM_CHANGE, actor)
        prepared = await self._content.upstream_proposals.prepare(
            project_id=turn.project_id,
            change_set_id=reviewed.change_set_id,
            reviewed_head=reviewed.change_set.head,
            thread_id=str(turn.thread_id),
            person=actor,
        )
        if prepared is None:
            text = (
                f"{NOTHING_UPSTREAM}: the change set changes no pinned module's file, or "
                "upstream holds its change already."
            )
        else:
            if self._pull_requests is None:
                raise DmwError(
                    ErrorCode.DEPENDENCY_UNAVAILABLE,
                    "Proposing upstream needs the GitHub connection, which is not configured.",
                    details={"provider": "github"},
                )
            opened = await self._pull_requests.open_draft_pull_request(
                DraftPullRequest(
                    repository=prepared.repository,
                    base_branch=prepared.base_branch,
                    branch=prepared.branch,
                    files=tuple(DraftFile(file.path, file.content) for file in prepared.files),
                    commit_message=(
                        f"{prepared.title}\n\nMade by DMW, Thread {turn.thread_id}, "
                        f"change set {reviewed.change_set_id}."
                    ),
                    title=prepared.title,
                    body=prepared.body,
                    base_commit=prepared.base_commit,
                )
            )
            text = proposed_text(prepared, opened)
        return {
            PULL_REQUEST_OUTPUT: ToolValue(
                kind=ValueKind.TEXT, value=text, digest=tool_value_digest(text)
            )
        }


def proposed_text(prepared: PreparedUpstreamChange, opened: OpenedDraftPullRequest) -> str:
    """The Run's record of the pull request; a rewritten base, then a moved file, comes first,
    so the review sees it."""
    if opened.base_rewritten:
        lead = (
            f"{BASE_REWRITTEN_MARK}: `{prepared.base_branch}` no longer holds "
            f"`{prepared.base_commit[:12]}` and the draft says so; import the module again and "
            "propose the change again."
        )
    elif prepared.moved_paths:
        lead = (
            f"{MOVED_MARK}: `{prepared.base_branch}` changed "
            f"{', '.join(f'`{path}`' for path in prepared.moved_paths)} since the import; the "
            "pull request shows any conflict."
        )
    elif opened.already_open:
        lead = f"{ALREADY_OPEN_MARK} an earlier run opened this draft pull request."
    else:
        lead = "Draft pull request opened."
    return (
        f"{lead}\n\n#{opened.number}: {opened.url}\n\n"
        f"{len(prepared.files)} files on the branch `{opened.branch}` (commit "
        f"`{opened.commit[:12]}`) of `{prepared.repository}`, cut from "
        f"`{prepared.base_commit[:12]}`."
    )
