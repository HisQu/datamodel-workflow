"""`builtin:release_dataset@1` and `builtin:export_release@1`: the release a person confirmed
in the review step of "Release the knowledge data", and its publication (ADR-0026-D1, D2, D5;
slice 3b).

Both read the confirmed request from the review step's answer, the input `request`, and act as
the person who wrote that answer. Module A answers afresh whether they may make releases
(`make_release`), so authority is checked when each effect starts. Module D does the work
with its own rules and keys: a release asked for again returns the version it made then
(dataset, expected latest version and members), and a release ResearchSpace already shows
returns that publication. So after a stop, the server runs either tool again.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.content.public.process import ReleaseRequestValue, ReleaseValue, ValueKind
from dmw.data import DatasetId, DatasetMetadata, PublicationState, ResultKey, VersionRequest
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from dmw.kernel.refs import GitObjectId
from dmw.threads.domain.turn_entries import ToolValueOutput
from dmw.threads.preparation.step_catalogue.release_catalogue import (
    CONFIRMED_REQUEST_INPUT,
    EXPORT_RELEASE,
    MADE_RELEASE_INPUT,
    NOT_ASKED_TO_PUBLISH,
    PUBLICATION_OUTPUT,
    RELEASE_DATASET,
    RELEASE_OUTPUT,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.authorizing_answers import authorizing_answer

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.public.process import BuiltinToolRef
    from dmw.data import DatasetVersion, Publication
    from dmw.kernel.ids import ProjectId
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import ReleasePermission
    from dmw.threads.services.thread_log.log import ThreadLog

REVIEW_RESPONSE: Final = "review_output"

_NOT_CONFIRMED: Final = (
    "The release step's input is no confirmed release request: bind it to the review step's result."
)


class KnowledgeReleases(Protocol):
    """Module D's releases and their publication (knowledge-data.md K-12, K-13)."""

    async def release_dataset(
        self, project_id: ProjectId, *, metadata: DatasetMetadata, request: VersionRequest
    ) -> DatasetVersion: ...

    async def version(self, dataset_id: DatasetId, number: int) -> DatasetVersion: ...

    async def require_publishing(self, project_id: ProjectId) -> None:
        """`researchspace_not_configured` or `researchspace_not_enabled` unless the project's
        releases may go to ResearchSpace."""
        ...

    async def export_release(self, version: DatasetVersion, actor: UserId) -> Publication: ...


@final
class ReleaseEffects:
    __slots__ = ("_knowledge", "_log", "_permission", "_storage")

    def __init__(
        self,
        storage: ThreadsStorage,
        log: ThreadLog,
        knowledge: KnowledgeReleases | None,
        permission: ReleasePermission | None,
    ) -> None:
        self._storage = storage
        self._log = log
        self._knowledge = knowledge
        self._permission = permission

    async def run(
        self, tool: BuiltinToolRef, turn: TurnRecord, request: ToolTurnRequestedPayload
    ) -> dict[str, ToolValue]:
        confirmed, actor = await self._confirmed_request(turn, request)
        knowledge = self._knowledge
        if knowledge is None:
            raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "Releases are not connected.")
        if tool == RELEASE_DATASET:
            made = (await _release(knowledge, turn, confirmed, actor)).model_dump(mode="json")
            return {RELEASE_OUTPUT: _value(ValueKind.RELEASE, made)}
        if tool == EXPORT_RELEASE:
            text = await _export(knowledge, turn, confirmed, _made_release(request), actor)
            return {PUBLICATION_OUTPUT: _value(ValueKind.TEXT, text)}
        raise DmwError(ErrorCode.TOOL_RUNTIME_UNAVAILABLE, "This server has no such built-in tool.")

    async def _confirmed_request(
        self, turn: TurnRecord, request: ToolTurnRequestedPayload
    ) -> tuple[ReleaseRequestValue, UserId]:
        """The request as the review step's answer confirmed it, and who confirmed it, if they
        may still make releases."""
        found = await authorizing_answer(
            self._storage, self._log, turn, request, CONFIRMED_REQUEST_INPUT
        )
        result = found.answer.result if found is not None else None
        if (
            found is None
            or found.request.response.get("kind") != REVIEW_RESPONSE
            or not isinstance(result, ToolValueOutput)
            or result.value_kind is not ValueKind.RELEASE_REQUEST
        ):
            raise DmwError(
                ErrorCode.OUTPUT_INVALID, _NOT_CONFIRMED, details={"input": CONFIRMED_REQUEST_INPUT}
            )
        confirmed = ReleaseRequestValue.model_validate(result.value)
        if confirmed.metadata is None or confirmed.publish_to_researchspace is None:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "The confirmed release request is missing its metadata or where it goes.",
                details={"input": CONFIRMED_REQUEST_INPUT},
            )
        actor = UserId.parse(found.author.user_id)
        if self._permission is None or not await self._permission.may_make_release(
            turn.project_id, actor
        ):
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "The person who confirmed this release may no longer make releases in the project.",
                details={"action": "make_release"},
            )
        return confirmed, actor


async def _release(
    knowledge: KnowledgeReleases,
    turn: TurnRecord,
    confirmed: ReleaseRequestValue,
    actor: UserId,
) -> ReleaseValue:
    metadata = confirmed.metadata
    if metadata is None:
        raise DmwError(ErrorCode.OUTPUT_INVALID, "The release request has no metadata.")
    try:
        parsed = DatasetMetadata(
            title=metadata.title,
            licence=metadata.licence,
            description=metadata.description,
            keywords=metadata.keywords,
        )
    except ValueError as error:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The licence is an SPDX identifier or an http(s) IRI; keywords have 1 to 100 "
            "characters.",
            details={"field": "metadata"},
        ) from error
    version = await knowledge.release_dataset(
        turn.project_id,
        metadata=parsed,
        request=VersionRequest(
            members=[ResultKey.parse(member) for member in confirmed.members],
            expected_latest_version=confirmed.expected_latest_version,
            actor=actor,
            model_version=GitObjectId.parse(confirmed.model_version),
        ),
    )
    release = version.release
    return ReleaseValue(dataset_id=release.dataset_id, version=release.number, title=parsed.title)


async def _export(
    knowledge: KnowledgeReleases,
    turn: TurnRecord,
    confirmed: ReleaseRequestValue,
    made: ReleaseValue,
    actor: UserId,
) -> str:
    if not confirmed.publish_to_researchspace:
        return f"Release {made.version} stays in DMW: it was {NOT_ASKED_TO_PUBLISH}."
    version = await knowledge.version(DatasetId.parse(made.dataset_id), made.version)
    if version.release.project_id != str(turn.project_id):
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "The release to publish belongs to another project.",
            details={"input": MADE_RELEASE_INPUT},
        )
    publication = await knowledge.export_release(version, actor)
    if publication.state is not PublicationState.PUBLISHED:
        problem = publication.problem
        raise DmwError(
            ErrorCode.EXPORT_TARGET_FAILED,
            problem.detail if problem is not None else "ResearchSpace did not take the release.",
            details={
                "publication_id": publication.publication_id,
                "state": publication.state.value,
            },
        )
    return f"Published release {made.version} to ResearchSpace."


def _made_release(request: ToolTurnRequestedPayload) -> ReleaseValue:
    made = request.run.inputs.get(MADE_RELEASE_INPUT)
    if made is None or made.kind is not ValueKind.RELEASE:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "Publishing needs the release the release step made.",
            details={"input": MADE_RELEASE_INPUT},
        )
    return ReleaseValue.model_validate(made.value)


def _value(kind: ValueKind, value: JsonValue) -> ToolValue:
    return ToolValue(kind=kind, value=value, digest=tool_value_digest(value))
