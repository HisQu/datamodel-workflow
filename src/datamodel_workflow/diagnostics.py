"""Bounded operator diagnostics without exception text or runtime values."""

import json
from collections import deque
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


def _frames(traceback: TracebackType | None) -> tuple[list[_Frame], int]:
    # Keep raising frames when a deep stack exceeds the bounded log size.
    frames: deque[_Frame] = deque(maxlen=_MAX_FRAMES)
    count = 0
    while traceback is not None:
        code = traceback.tb_frame.f_code
        frames.append({
            "file": code.co_filename[-512:],
            "line": traceback.tb_lineno,
            "function": code.co_name[:128],
        })
        count += 1
        traceback = traceback.tb_next
    return list(frames), max(0, count - _MAX_FRAMES)


def exception_diagnostic(error: BaseException, *, cause: BaseException | None = None) -> str:
    """Return JSON containing only frame coordinates and chained exception types.

    A classifier may supply the original cause before its wrapper is raised.
    Suppressed context remains useful internally because no message is emitted.
    Never format exceptions or inspect source lines, locals, or exception data.
    """
    chain: list[_Exception] = []
    seen: set[int] = set()
    current: BaseException | None = error
    relation = "error"
    while current is not None and id(current) not in seen and len(chain) < _MAX_CHAIN:
        seen.add(id(current))
        frames, omitted = _frames(current.__traceback__)
        chain.append({
            "type": type(current).__name__[:128], "relation": relation,
            "frames": frames, "frames_omitted": omitted,
        })
        explicit_cause = cause if current is error and cause is not None else current.__cause__
        current = explicit_cause if explicit_cause is not None else current.__context__
        relation = "cause" if explicit_cause is not None else "context"
    return json.dumps({
        "exceptions": chain,
        "cycle": current is not None and id(current) in seen,
        "chain_truncated": current is not None and id(current) not in seen,
    }, separators=(",", ":"))
