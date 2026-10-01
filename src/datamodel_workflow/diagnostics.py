"""Bounded operator diagnostics without exception text or runtime values."""

import json
from collections import deque
from dataclasses import dataclass
from types import TracebackType
from typing import TypedDict


class _Frame(TypedDict):
    file: str
    line: int
    function: str


class _Exception(TypedDict):
    type: str
    relation: str
    frames: list[_Frame]
    frames_omitted: int


_MAX_CHAIN = 8
_MAX_FRAMES = 16


@dataclass(frozen=True)
class CapturedDiagnostic:
    """Typed frame coordinates captured before crossing a worker boundary."""

    exceptions: tuple[_Exception, ...]
    cycle: bool
    chain_truncated: bool


class DiagnosticCarrier:
    """Internal worker error wrappers that own an already sanitized diagnostic."""

    diagnostic: CapturedDiagnostic


def _frames(traceback: TracebackType | None) -> tuple[list[_Frame], int]:
    # Keep raising frames when a deep stack exceeds the bounded log size.
    frames: deque[_Frame] = deque(maxlen=_MAX_FRAMES)
    count = 0
    while traceback is not None:
        code = traceback.tb_frame.f_code
        frames.append(
            {
                "file": code.co_filename[-512:],
                "line": traceback.tb_lineno,
                "function": code.co_name[:128],
            }
        )
        count += 1
        traceback = traceback.tb_next
    return list(frames), max(0, count - _MAX_FRAMES)


def capture_exception_diagnostic(
    error: BaseException, *, cause: BaseException | None = None
) -> CapturedDiagnostic:
    """Capture bounded frame coordinates and chained exception types.

    A classifier may supply the original cause before its wrapper is raised.
    Suppressed context remains useful internally because no message is emitted.
    Never format exceptions or inspect source lines, locals, or exception data.
    """
    chain: list[_Exception] = []
    seen: set[int] = set()
    current: BaseException | None = error
    relation = "error"
    worker_diagnostics: list[CapturedDiagnostic] = []
    while current is not None and id(current) not in seen and len(chain) < _MAX_CHAIN:
        seen.add(id(current))
        frames, omitted = _frames(current.__traceback__)
        chain.append(
            {
                "type": type(current).__name__[:128],
                "relation": relation,
                "frames": frames,
                "frames_omitted": omitted,
            }
        )
        if isinstance(current, DiagnosticCarrier) and isinstance(
            current.diagnostic, CapturedDiagnostic
        ):
            worker_diagnostics.append(current.diagnostic)
        explicit_cause = (
            cause if current is error and cause is not None else current.__cause__
        )
        current = explicit_cause if explicit_cause is not None else current.__context__
        relation = "cause" if explicit_cause is not None else "context"
    cycle = current is not None and id(current) in seen
    truncated = current is not None and id(current) not in seen
    for worker in worker_diagnostics:
        remaining = _MAX_CHAIN - len(chain)
        for index, item in enumerate(worker.exceptions[:remaining]):
            chain.append(
                {
                    "type": item["type"],
                    "relation": "worker" if index == 0 else item["relation"],
                    "frames": item["frames"],
                    "frames_omitted": item["frames_omitted"],
                }
            )
        cycle |= worker.cycle
        truncated |= worker.chain_truncated or len(worker.exceptions) > remaining
    return CapturedDiagnostic(tuple(chain), cycle, truncated)


def exception_diagnostic(
    error: BaseException, *, cause: BaseException | None = None
) -> str:
    """Render only sanitized local and worker frames, never messages or values."""
    diagnostic = capture_exception_diagnostic(error, cause=cause)
    return json.dumps(
        {
            "exceptions": diagnostic.exceptions,
            "cycle": diagnostic.cycle,
            "chain_truncated": diagnostic.chain_truncated,
        },
        separators=(",", ":"),
    )
