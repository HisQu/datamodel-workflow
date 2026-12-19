"""Bounded report reuse and single-flight admission for immutable check inputs.

No parsed graphs, engine working sets or request bodies survive a completed call.
The key is the engine's identity and the whole request: source bytes/names, checks,
inference, expected answers and context graphs. The engine reads nothing else, so a report
is reused for every version, base or caller whose request is equal: the data model's of a
merge of a checked head, a base another change set was compared with, a version the Data
model page showed (#281, F2). No commit, base or pin is part of the key; a request that
names its version, as a process graph's change context does, is equal only for that
version.
Failed checks are reusable; incomplete reports (a requested check unanswered,
`CheckRequest.requested_check_ids`), cannot-run ones and exceptions are retried. A report
whose checks could not run only for the run's time limit is kept too, but only a passive
view (`view`: a page showing what a head or version gives) reads it instead of running the
same input into the same limit again. Every other call runs it again: a write, a person's or
an agent's check, a retried submission, a gate or a base comparison (#281, F5).
Each caller still persists its own CheckRun and provenance in check_runs.py.
"""

from __future__ import annotations

import asyncio
import hashlib
import sys
from collections import OrderedDict
from dataclasses import fields, is_dataclass
from typing import TYPE_CHECKING

from dmw.kernel.checks import CannotRunReason, CheckStatus

if TYPE_CHECKING:
    from _hashlib import HASH

    from dmw.kernel.checks import CheckEngine, CheckReport, CheckRequest


class CheckResultCache:
    """Owned by one content module and event loop, with at most 8 MiB of reports."""

    def __init__(
        self,
        *,
        maximum_reports: int = 32,
        maximum_bytes: int = 8 * 1024 * 1024,
        maximum_pending: int = 64,
    ) -> None:
        self._maximum_reports = maximum_reports
        self._maximum_bytes = maximum_bytes
        self._maximum_pending = maximum_pending
        self._reports: OrderedDict[bytes, tuple[CheckReport, int]] = OrderedDict()
        self._pending: dict[bytes, asyncio.Task[CheckReport]] = {}
        self._bytes = 0
        self._engine: CheckEngine | None = None

    async def run(
        self, engine: CheckEngine, request: CheckRequest, *, view: bool = False
    ) -> CheckReport:
        """The report for `request`, kept or run once for all callers. A kept report that met
        the time limit answers only a `view`; any other call runs it again."""
        if self._engine is not engine:
            self._reports.clear()
            self._bytes = 0
            self._engine = engine
        identity = getattr(engine, "cache_identity", None)
        if not isinstance(identity, str):
            identity = f"{type(engine).__module__}.{type(engine).__qualname__}:{id(engine)}"
        digest = hashlib.sha256()
        try:
            _hash_value(digest, ("dmw-check-result/2", str(id(engine)), identity, request))
        except _UnhashableInputError:
            return await engine.run_checks(request)  # a new input type: correct, uncached
        key = digest.digest()
        if not view and key in self._reports and _timed_out(self._reports[key][0]):
            self._forget(key)
        if key in self._reports:
            self._reports.move_to_end(key)
            return self._reports[key][0]
        pending = self._pending.get(key)
        if pending is None:
            if len(self._pending) >= self._maximum_pending:
                return await engine.run_checks(request)
            pending = asyncio.create_task(engine.run_checks(request))
            self._pending[key] = pending
            requested = frozenset(request.requested_check_ids())
            pending.add_done_callback(lambda task: self._finished(key, requested, task))
        # One cancelled HTTP request must not cancel another user's accepted check.
        return await asyncio.shield(pending)

    def _finished(
        self, key: bytes, requested: frozenset[str], task: asyncio.Task[CheckReport]
    ) -> None:
        self._pending.pop(key, None)
        if task.cancelled() or task.exception() is not None:
            return
        report = task.result()
        if any(
            result.status is CheckStatus.CANNOT_RUN
            and result.cannot_run_reason is not CannotRunReason.TIME_LIMIT_EXCEEDED
            for result in report.results
        ):
            return
        if not requested <= {result.check_id for result in report.results}:
            return
        size = _retained_size(report, set()) + sys.getsizeof(key)
        if size > self._maximum_bytes or self._maximum_reports < 1:
            return
        self._reports[key] = (report, size)
        self._reports.move_to_end(key)
        self._bytes += size
        while len(self._reports) > self._maximum_reports or self._bytes > self._maximum_bytes:
            self._forget(next(iter(self._reports)))

    def _forget(self, key: bytes) -> None:
        _, size = self._reports.pop(key)
        self._bytes -= size


def _timed_out(report: CheckReport) -> bool:
    return any(
        result.cannot_run_reason is CannotRunReason.TIME_LIMIT_EXCEEDED for result in report.results
    )


class _UnhashableInputError(TypeError):
    """A request field of a type the key does not cover yet."""


def _hash_value(digest: HASH, value: object) -> None:
    """Length/type framed, streaming hashing without copying the graphs via asdict/JSON."""
    if is_dataclass(value) and not isinstance(value, type):
        _hash_value(digest, type(value).__qualname__)
        for field in fields(value):
            _hash_value(digest, getattr(value, field.name))
    elif isinstance(value, tuple):
        digest.update(f"t{len(value)}:".encode())
        for part in value:
            _hash_value(digest, part)
    elif isinstance(value, bytes):
        digest.update(f"b{len(value)}:".encode())
        digest.update(value)
    elif isinstance(value, str):
        encoded = value.encode("utf-8")
        digest.update(f"s{len(encoded)}:".encode())
        digest.update(encoded)
    elif value is None or isinstance(value, bool | int):
        _hash_value(digest, f"{type(value).__name__}:{value}")
    else:
        raise _UnhashableInputError(type(value).__name__)


def _retained_size(value: object, visited: set[int]) -> int:
    if id(value) in visited:
        return 0
    visited.add(id(value))
    size = sys.getsizeof(value)
    if is_dataclass(value) and not isinstance(value, type):
        size += sum(_retained_size(getattr(value, field.name), visited) for field in fields(value))
    elif isinstance(value, tuple):
        size += sum(_retained_size(part, visited) for part in value)
    return size
