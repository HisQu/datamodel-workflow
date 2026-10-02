"""Deployment singleton lock for the ordinary recipe worker entry point."""

import sys
from pathlib import Path
from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def singleton_lock(path: Path) -> Iterator[None]:
    """OS-owned lock on shared worker storage; crash releases it without a lease."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as stream:
        stream.seek(0, 2)
        if not stream.tell():
            stream.write(b"\0")
            stream.flush()
        stream.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError("Another worker holds this deployment's lock") from error
        yield
