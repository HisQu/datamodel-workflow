"""Git smart HTTP for DMW's host: clone, fetch and push over `git http-backend`.

Module A has already authenticated the caller and decided whether they may read and push;
this module applies B's push policy and keeps B the only writer of refs:

- **Fetch** streams Git's answer. Internal refs (`refs/namespaces`, `refs/dmw`) are hidden.
  Partial clone filters are allowed, so a client can fetch only what it works on.
- **Push** is checked before Git receives a byte: the list of ref commands is read first,
  the push policy decides each ref and the store must be able to hold it. If any ref is
  refused, nothing is received and the client gets Git's own `ng` report with the reason.
  Otherwise Git receives the pack into an intake namespace, and
  `GitRepositoryHost.accept_push` moves the pushed refs Git applied there (or the proposal
  refs) through the same compare-and-swap merges use. If the host refuses one, the client
  gets `ng` for it instead of Git's `ok`. One push per repository at a time. Below the data
  volume's floor a push is refused (`storage_low`) before Git receives a byte: by its length
  where the client sends one, else as soon as it starts, as an upload is.

Built provisionally, awaiting acceptance (ADR-0022).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.git_host.cgi_backend import BackendRequest, run_http_backend
from dmw.content.git_host.intake import INTAKE_NAMESPACE
from dmw.content.git_host.model import PushVerdict, RefUpdateRequest, TransferRecord
from dmw.content.git_host.pkt_line import (
    PushCommand,
    PushCommands,
    parse_push_commands,
    push_report,
)
from dmw.content.git_host.push_policy import decide_push
from dmw.content.versioning.ports import ReferenceName, UnreadableReferencesError
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import GitObjectId
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable, Sequence

    from dmw.content.domain.collections import CollectionRecord
    from dmw.content.git_host.host import GitRepositoryHost
    from dmw.content.git_host.model import Pusher
    from dmw.content.git_host.upload_admission import DiskHeadroom
    from dmw.kernel.config import HostingSettings
    from dmw.kernel.ids import CollectionId

UPLOAD_PACK: Final = "git-upload-pack"
RECEIVE_PACK: Final = "git-receive-pack"
RECEIVE_RESULT_TYPE: Final = "application/x-git-receive-pack-result"
_HIDDEN_REFS: Final = ("refs/namespaces", "refs/dmw")

_logger: Final = logging.getLogger(__name__)


@dataclass(slots=True)
class GitHttpAnswer:
    status: int
    headers: list[tuple[str, str]]
    body: AsyncIterator[bytes]


@dataclass(frozen=True, slots=True)
class GitHttpRequest:
    service_path: str
    """After `/git/<id>.git/`: `info/refs`, `git-upload-pack` or `git-receive-pack`."""
    method: str
    query_string: str
    content_type: str | None
    content_encoding: str | None
    content_length: int | None
    user: str
    """The DMW user's ID, passed to Git as `REMOTE_USER`."""
    may_push: bool


async def _bytes(*chunks: bytes) -> AsyncIterator[bytes]:
    for chunk in chunks:
        yield chunk


class GitSmartHttp:
    __slots__ = ("_disk", "_host", "_settings")

    def __init__(
        self, host: GitRepositoryHost, settings: HostingSettings, disk: DiskHeadroom
    ) -> None:
        self._host = host
        self._settings = settings
        self._disk = disk

    async def handle(
        self,
        record: CollectionRecord,
        pusher: Pusher,
        request: GitHttpRequest,
        body: AsyncIterator[bytes],
    ) -> GitHttpAnswer:
        service = _service_of(request)
        count = _Count()
        body = count.requests(body)
        if (
            request.content_length is not None
            and request.content_length > self._settings.maximum_push_bytes
        ):
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                "The request is larger than this host accepts.",
                details={"limit_bytes": self._settings.maximum_push_bytes},
            )
        if service == RECEIVE_PACK:
            if not request.may_push:
                raise DmwError(ErrorCode.PERMISSION_DENIED, "You may not push to this project.")
            if request.method == "POST":
                self._disk.require_room(request.content_length or 0)
            await self._host.writable(record.collection_id)
            answer = await self._receive(record, pusher, request, body)
        else:
            answer = await self._upload(record, request, body)
        answer.body = count.responses(
            answer.body,
            lambda: self._host.transfers.append(
                TransferRecord(
                    record.collection_id, request.service_path, count.received, count.sent
                )
            ),
        )
        return answer

    async def _upload(
        self, record: CollectionRecord, request: GitHttpRequest, body: AsyncIterator[bytes]
    ) -> GitHttpAnswer:
        settings = [("uploadpack.hideRefs", name) for name in _HIDDEN_REFS]
        settings += [
            ("uploadpack.allowFilter", "true"),
            ("uploadpack.allowAnySHA1InWant", "true"),
        ]
        backend = await run_http_backend(
            self._backend_request(record, request, namespace=None, settings=settings),
            b"",
            body if request.method == "POST" else None,
        )
        return GitHttpAnswer(backend.status, backend.headers, backend.body)

    async def _receive(
        self,
        record: CollectionRecord,
        pusher: Pusher,
        request: GitHttpRequest,
        body: AsyncIterator[bytes],
    ) -> GitHttpAnswer:
        repository_id = record.collection_id
        async with self._host.write_lock(repository_id):
            if request.method == "GET":  # the ref advertisement
                await asyncio.to_thread(self._host.reset_intake, repository_id)
                return await self._collected(record, request, b"", None, settings=[])
            prefix, commands = await self._read_commands(body)
            updates = {
                command.ref: update
                for command in commands.commands
                if (update := _update_of(command)) is not None
            }
            rules = {
                ref: decide_push(record.kind, self._host.main_branch_name, pusher, update)
                for ref, update in updates.items()
            }
            reasons = {
                c.ref: "This reference name is not supported."
                for c in commands.commands
                if c.ref not in updates
            }
            reasons |= {
                ref: rule.reason or "Refused."
                for ref, rule in rules.items()
                if rule.verdict is PushVerdict.REFUSED
            }
            if not reasons:
                reasons = await asyncio.to_thread(
                    self._host.unstorable_references,
                    repository_id,
                    {
                        updates[ref].ref: rule.published_ref
                        for ref, rule in rules.items()
                        if rule.published_ref is not None
                    },
                )
            if reasons or not commands.commands:
                await _drain(body, self._settings.maximum_push_bytes)
                others = "another ref in this push was refused"
                return _report(
                    commands, {c.ref: reasons.get(c.ref, others) for c in commands.commands}
                )
            await asyncio.to_thread(self._host.reset_intake, repository_id)
            try:
                settings = [("receive.fsckObjects", "true")]
                if any(rule.require_fast_forward for rule in rules.values()):
                    settings.append(("receive.denyNonFastForwards", "true"))
                answer = await self._collected(record, request, prefix, body, settings=settings)
                refused = await self._publish(repository_id, pusher, list(updates.values()))
            finally:
                await self._clear_intake_after_push(repository_id)
            # Git has said "ok" for the refs it received; the client hears what was published.
            return _report(commands, refused) if refused else answer

    async def _clear_intake_after_push(self, repository_id: CollectionId) -> None:
        """Clear the intake without hiding the push's outcome. If the store cannot list the
        intake, what was published stands; the next push's `reset_intake` refuses."""
        try:
            await asyncio.to_thread(self._host.clear_intake, repository_id)
        except UnreadableReferencesError as error:
            _logger.warning(
                "The push intake could not be cleared",
                extra=log_fields(
                    repository=str(repository_id), unreadable_references=list(error.references)
                ),
            )

    async def _publish(
        self, repository_id: CollectionId, pusher: Pusher, pushed: list[RefUpdateRequest]
    ) -> dict[str, str]:
        """Publish the pushed refs Git received. Returns why each pushed ref was not
        published if the host refused one Git received; empty when Git's report holds."""
        received = await asyncio.to_thread(self._host.received_updates, repository_id, pushed)
        if not received:
            return {}
        result = await self._host.accept_push(repository_id, pusher, received)
        if not result.refused:
            return {}
        for outcome in result.refused:
            _logger.warning(
                "A received push could not be published",
                extra=log_fields(ref=str(outcome.request.ref), reason=outcome.reason),
            )
        received_refs = {request.ref for request in received}
        reasons = {
            str(u.ref): "Git did not receive this ref."
            for u in pushed
            if u.ref not in received_refs
        }
        return reasons | {str(o.request.ref): o.reason or "Refused." for o in result.refused}

    async def _read_commands(self, body: AsyncIterator[bytes]) -> tuple[bytes, PushCommands]:
        buffered = b""
        async for chunk in body:
            buffered += chunk
            parsed = parse_push_commands(buffered)
            if parsed is not None:
                return buffered, parsed
            if len(buffered) > self._settings.maximum_command_bytes:
                break
        raise DmwError(
            ErrorCode.MALFORMED_REQUEST, "The push's command list is missing or too long."
        )

    async def _collected(
        self,
        record: CollectionRecord,
        request: GitHttpRequest,
        prefix: bytes,
        body: AsyncIterator[bytes] | None,
        *,
        settings: Sequence[tuple[str, str]],
    ) -> GitHttpAnswer:
        backend = await run_http_backend(
            self._backend_request(record, request, namespace=INTAKE_NAMESPACE, settings=settings),
            prefix,
            body,
        )
        content = b"".join([chunk async for chunk in backend.body])
        return GitHttpAnswer(backend.status, backend.headers, _bytes(content))

    def _backend_request(
        self,
        record: CollectionRecord,
        request: GitHttpRequest,
        *,
        namespace: str | None,
        settings: Sequence[tuple[str, str]],
    ) -> BackendRequest:
        return BackendRequest(
            git_executable=self._settings.git_executable,
            projects_root=self._host.directory_of(record.collection_id).parent,
            path_info=f"/{record.collection_id}.git/{request.service_path}",
            method=request.method,
            query_string=request.query_string,
            content_type=request.content_type,
            content_encoding=request.content_encoding,
            remote_user=request.user,
            git_namespace=namespace,
            git_settings=[
                ("receive.maxInputSize", str(self._settings.maximum_push_bytes)),
                ("core.longpaths", "true"),
                *settings,
            ],
            maximum_body_bytes=self._settings.maximum_push_bytes,
            timeout_seconds=float(self._settings.request_timeout_seconds),
        )


def _service_of(request: GitHttpRequest) -> str:
    """Which Git service the request is for; only smart HTTP is served."""
    if request.service_path == "info/refs" and request.method == "GET":
        for part in request.query_string.split("&"):
            name, _, value = part.partition("=")
            if name == "service" and value in {UPLOAD_PACK, RECEIVE_PACK}:
                return value
    elif request.method == "POST" and request.service_path in {UPLOAD_PACK, RECEIVE_PACK}:
        return request.service_path
    raise DmwError(
        ErrorCode.ROUTE_NOT_FOUND,
        "DMW's Git host serves smart HTTP only: info/refs?service=..., git-upload-pack, "
        "git-receive-pack.",
    )


def _report(commands: PushCommands, reasons: dict[str, str]) -> GitHttpAnswer:
    """DMW's own `git-receive-pack` result: `ng` with the reason for the refs in `reasons`."""
    return GitHttpAnswer(
        200,
        [("Content-Type", RECEIVE_RESULT_TYPE), ("Cache-Control", "no-cache")],
        _bytes(push_report(commands.commands, reasons, commands.capabilities)),
    )


def _update_of(command: PushCommand) -> RefUpdateRequest | None:
    try:
        return RefUpdateRequest(
            ReferenceName(command.ref),
            GitObjectId(command.old) if command.old else None,
            GitObjectId(command.new) if command.new else None,
        )
    except DmwError:
        return None


class _Count:
    """Counts the bytes of one request and of its response."""

    def __init__(self) -> None:
        self.received = 0
        self.sent = 0

    async def requests(self, body: AsyncIterator[bytes]) -> AsyncIterator[bytes]:
        async for chunk in body:
            self.received += len(chunk)
            yield chunk

    async def responses(
        self, body: AsyncIterator[bytes], done: Callable[[], None]
    ) -> AsyncIterator[bytes]:
        try:
            async for chunk in body:
                self.sent += len(chunk)
                yield chunk
        finally:
            done()


async def _drain(body: AsyncIterator[bytes], limit: int) -> None:
    """Read and drop the rest of a refused push, up to `limit` bytes."""
    seen = 0
    async for chunk in body:
        seen += len(chunk)
        if seen > limit:
            break
