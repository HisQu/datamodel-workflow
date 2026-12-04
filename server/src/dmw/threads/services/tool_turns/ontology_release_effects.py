"""Runs `builtin:publish_ontology_release@1` (V14; ADR-0037 D8, built provisionally, awaiting
acceptance): the release of an ontology module a person confirmed in the review step of
"Release an ontology module".

It acts as the person who confirmed the documentation page, after module A answers afresh
that they may make releases in the project (`make_release`). Module B makes the release's
files at the Thread's model version and refuses a version whose checks did not pass; the page
is exactly the one the person confirmed, read back by its entry and digest. A dry run
(the target's `dry_run`) gives the files and the pull request's text as the output and writes
nothing; otherwise module A's GitHub App opens a draft pull request, which finds the same
release again by its content, so after a stop the server runs the step again.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from pydantic import ValidationError

from dmw.content.public.process import HtmlPageValue, ItemValue, ValueKind
from dmw.content.public.project import ReleaseRecord
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId, UserId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.turn_entries import ToolValueOutput
from dmw.threads.ports import DraftFile, DraftPullRequest
from dmw.threads.preparation.step_catalogue.ontology_release_catalogue import (
    CONFIRMED_DOCUMENTATION_INPUT,
    DRY_RUN_MARK,
    PUBLICATION_OUTPUT,
    PUBLICATION_TARGET_INPUT,
    PUBLISH_ONTOLOGY_RELEASE,
    RELEASED_MODULE_INPUT,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.authorizing_answers import (
    authorizing_answer,
    require_tool_permission,
)

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import PreparedRelease
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import DraftPullRequests, OpenedDraftPullRequest, RunPermissions
    from dmw.threads.services.thread_log.log import ThreadLog
    from dmw.threads.services.tool_turns.authorizing_answers import AuthorizingAnswer

REVIEW_RESPONSE: Final = "review_output"
_NOT_CONFIRMED: Final = (
    "The publish step's documentation is no confirmed page: bind it to the review step's result."
)


@final
class OntologyReleaseEffects:
    __slots__ = ("_content", "_log", "_permission", "_publisher", "_storage")

    def __init__(
        self,
        storage: ThreadsStorage,
        log: ThreadLog,
        content: ContentModule,
        permission: RunPermissions | None,
        publisher: DraftPullRequests | None,
    ) -> None:
        self._storage = storage
        self._log = log
        self._content = content
        self._permission = permission
        self._publisher = publisher

    async def run(
        self, turn: TurnRecord, request: ToolTurnRequestedPayload
    ) -> dict[str, ToolValue]:
        found = await authorizing_answer(
            self._storage, self._log, turn, request, CONFIRMED_DOCUMENTATION_INPUT
        )
        confirmed = _confirmed_page(found)
        actor = UserId.parse(found.author.user_id) if found is not None else None
        await require_tool_permission(self._permission, turn, PUBLISH_ONTOLOGY_RELEASE, actor)
        version = CollectionVersionRef.parse(request.versions_used.content_version)
        documentation = await self._documentation(turn, found, confirmed, version)
        prepared = await self._content.ontology_releases.prepare(
            version=version,
            module=_item_reference(request, RELEASED_MODULE_INPUT),
            target=_item_reference(request, PUBLICATION_TARGET_INPUT),
            documentation=documentation,
            record=ReleaseRecord(thread_id=str(turn.thread_id), model_version=str(version)),
        )
        if prepared.target.dry_run:
            text = dry_run_text(prepared)
        else:
            if self._publisher is None:
                raise DmwError(
                    ErrorCode.DEPENDENCY_UNAVAILABLE,
                    "Publishing needs the GitHub connection, which is not configured.",
                    details={"provider": "github"},
                )
            opened = await self._publisher.open_draft_pull_request(
                DraftPullRequest(
                    repository=prepared.target.repository,
                    base_branch=prepared.target.base_branch,
                    branch=prepared.branch,
                    files=tuple(DraftFile(file.path, file.content) for file in prepared.files),
                    commit_message=f"{prepared.title}\n\nMade by DMW, Thread {turn.thread_id}.",
                    title=prepared.title,
                    body=prepared.body,
                )
            )
            text = published_text(prepared, opened)
        return {
            PUBLICATION_OUTPUT: ToolValue(
                kind=ValueKind.TEXT, value=text, digest=tool_value_digest(text)
            )
        }

    async def _documentation(
        self,
        turn: TurnRecord,
        found: AuthorizingAnswer | None,
        confirmed: HtmlPageValue,
        version: CollectionVersionRef,
    ) -> bytes:
        """The page the person confirmed, kept by the Thread that rendered it (a fork reads
        its parent's), and rendered at the model version this release is made at."""
        reviewed = found.request.reviewed_input() if found is not None else None
        number = reviewed.from_entry if reviewed is not None else None
        thread = await self._storage.threads.find(turn.thread_id)
        entry = (
            await self._log.entry_on_path(thread, number)
            if thread is not None and number is not None
            else None
        )
        kept = (
            await self._storage.html_pages.find(ThreadId.parse(entry.thread_id), entry.number)
            if entry is not None
            else None
        )
        if (
            kept is None
            or kept.listing.sha256 != confirmed.page.sha256
            or kept.listing.content_version != str(version)
        ):
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "The confirmed documentation is not the page rendered at this model version; "
                "render and review it again.",
                details={"input": CONFIRMED_DOCUMENTATION_INPUT},
            )
        return kept.html.encode("utf-8")


def dry_run_text(prepared: PreparedRelease) -> str:
    target = prepared.target
    return "\n".join(
        [
            f"{DRY_RUN_MARK}: nothing was written to {target.repository}. Without `dry_run`, this "
            "step opens this draft pull request:",
            "",
            f"- Repository: `{target.repository}`, base `{target.base_branch}`, new branch "
            f"`{prepared.branch}`",
            f"- Title: {prepared.title}",
            "",
            prepared.body,
        ]
    )


def published_text(prepared: PreparedRelease, opened: OpenedDraftPullRequest) -> str:
    state = "was already open" if opened.already_open else "is open"
    return (
        f"Draft pull request #{opened.number} {state}: {opened.url}\n\n"
        f"{len(prepared.files)} files on the branch `{opened.branch}` (commit "
        f"`{opened.commit[:12]}`) of `{prepared.target.repository}`."
    )


def _confirmed_page(found: AuthorizingAnswer | None) -> HtmlPageValue:
    result = found.answer.result if found is not None else None
    if (
        found is None
        or found.request.response.get("kind") != REVIEW_RESPONSE
        or not isinstance(result, ToolValueOutput)
        or result.value_kind is not ValueKind.HTML_PAGE
    ):
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            _NOT_CONFIRMED,
            details={"input": CONFIRMED_DOCUMENTATION_INPUT},
        )
    return HtmlPageValue.model_validate(result.value)


def _item_reference(request: ToolTurnRequestedPayload, name: str) -> VersionRef:
    value = request.run.inputs.get(name)
    try:
        item = ItemValue.model_validate(value.value) if value is not None else None
    except ValidationError:
        item = None
    if item is None or item.ref is None:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            f"The publish step's input '{name}' is no item version.",
            details={"input": name},
        )
    return VersionRef.parse(item.ref)
