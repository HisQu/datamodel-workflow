"""The sandbox's walk driver as a walk stages it (scripts/sandbox_runner/job_body.py): this tool's
driver goes over an app's files at another commit, so every file of its own the driver imports
goes with it."""

from __future__ import annotations

import importlib
import posixpath
import re
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from types import ModuleType

job_body: ModuleType = importlib.import_module("sandbox_runner.job_body")
FRONTEND: Final = Path(__file__).resolve().parents[3] / "frontend"
RELATIVE_IMPORT: Final = re.compile(r"""\bfrom\s+["'](\.\.?/[^"']+)["']""")


# Spec: Sol r1 on the visible-ids namespace (R1, 1 Nov 2026): `just sandbox walk --commit <older
# app>` overlays the driver on an app without frontend/scripts/networkChange.mjs, and Node can't
# load it. Every file the driver reaches by a relative import is staged with it.
def test_a_walk_stages_every_file_the_driver_imports() -> None:
    reached: set[str] = set()
    todo = [job_body.DRIVER]
    while todo:
        name = todo.pop()
        for imported in RELATIVE_IMPORT.findall((FRONTEND / name).read_text(encoding="utf-8")):
            target = posixpath.normpath(posixpath.join(posixpath.dirname(name), imported))
            if target not in reached:
                reached.add(target)
                todo.append(target)

    assert "scripts/networkChange.mjs" in reached
    assert sorted(reached - set(job_body.DRIVER_FILES)) == []
