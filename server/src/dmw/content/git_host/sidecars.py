"""The one writer of the JSON state files beside a hosted repository (CP-17): the host
settings (`dmw-host.json`), the source connections (`dmw-connections.json`) and the
workspace mounts (`dmw-workspace.json`).

The document goes to `<stem>.<16 hex>.tmp` beside the file, which is then renamed over the
file in one step. A reader sees the old file or the new one at every instant, never part
of one. A failed write removes its temporary file and raises its own error. A server that
dies between the two steps leaves only its temporary file, which the next write of that
file removes.
"""

from __future__ import annotations

import contextlib
import re
import secrets
import threading
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import readable_json_bytes

if TYPE_CHECKING:
    from pathlib import Path

_WRITING: Final = threading.Lock()
"""One write at a time in the server's one process, for milliseconds: a temporary file
that exists while none runs is a dead writer's. The host settings are also written
outside the source's write lock (`configure_mirror`), so that lock can't serve here."""


def write_sidecar(path: Path, document: object) -> None:
    """Replace `path` whole with `document` as readable JSON, the bytes it always had."""
    with _WRITING:
        _remove_strays(path)
        temporary = path.with_name(f"{path.stem}.{secrets.token_hex(8)}.tmp")
        try:
            temporary.write_bytes(readable_json_bytes(document))
            temporary.replace(path)
        except BaseException:
            # The write's own error is the one to raise; a temporary file that can't go stays.
            with contextlib.suppress(OSError):
                temporary.unlink(missing_ok=True)
            raise


def _remove_strays(path: Path) -> None:
    """Only this file's temporary files of exactly that shape, in this folder."""
    shape = re.compile(rf"{re.escape(path.stem)}\.[0-9a-f]{{16}}\.tmp")
    for candidate in path.parent.iterdir():
        if shape.fullmatch(candidate.name) is not None:
            candidate.unlink(missing_ok=True)
