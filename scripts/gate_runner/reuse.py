"""Reuse a static check that passed on the same inputs (REUSE-01).

A phase named in `REUSABLE_INPUTS` that passes leaves a record under the host's gate cache,
filed by its key. The key is a digest of everything the check's result can depend on: every
tracked file under its inputs in the snapshot of HEAD (path, content, and on POSIX the executable
bit), its recipe as just reads it with the justfile's settings and variables, the versions of
the tools it runs, the platform, and the environment variables that steer those tools. A later
gate whose key matches reuses the pass: its phase log and summary line name the run and commit
it stands on. A miss, a damaged record, or anything the key cannot see runs the check, and
`--fresh` runs every check (to audit the cache) and records it again.

Never reused, and why:
- The server tests. They run in full before every push, against a live MongoDB, MongoDB
  Search and the exchange stack: their outcome depends on running services, not only on files.
- `check-server-static`. Its inputs reach into scripts and tools; mypy and ruff keep caches of
  their own, which the snapshot does not keep yet (follow-up REUSE-03).
- `check-generated`. It compares fresh generator output with the committed files; a pass on
  old committed bytes says nothing about new ones.
- The repository-wide guards and the code map (core boundary, AGENTS size, Python size, one
  owner, JSON layout, distribution). They read files across the repository and its tracked
  list, so their input is the whole tree; a narrower key would hide a violation.
- A check that failed, was interrupted, or ran in part: only a pass is recorded.
- Any run whose environment holds a DMW_ setting other than `KNOWN_DMW_SETTINGS`: the
  connector's tests read several, so the key cannot vouch for them.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import platform
import shutil
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from .common import TRACKED_FILES, capture

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

CACHE_FOLDER: Final = "gate-reuse"
"""Beside the snapshot slots, so it outlives each snapshot's refresh."""
RECORD_FORMAT: Final = "dmw-gate-reuse/1"
KEPT_RECORDS: Final = 8
"""Records kept per phase; older ones go when a new one is written."""
SHARED_INPUTS: Final = ("versions.toml",)
REUSABLE_INPUTS: Final[Mapping[str, tuple[str, ...]]] = {
    # The clients read the generated schemas and the shared ESLint layer rule from outside their
    # folder; their dependencies come from their own lock files, inside it.
    "check-web": ("frontend/", "schema/", "scripts/eslint-layer-order.mjs"),
    # The GTA pin is in the connector's configuration defaults, inside its folder. A test checks
    # that its readable-JSON writer is the web app's file.
    "check-connector": (
        "connector/",
        "schema/",
        "scripts/eslint-layer-order.mjs",
        "frontend/src/shared/formatting/readableJson.ts",
    ),
    "check-tool-researchspace-config": (
        "tools/researchspace-config/",
        "compose.researchspace.yml",
    ),
    # These run in the server's environment or import it: all of server/ is their input.
    "check-tool-rg": ("tools/rg/", "server/"),
    "check-tool-annual-reports": ("tools/annual-reports/", "server/"),
    "check-tool-text-corpus": ("tools/text-corpus/", "server/"),
    "check-tool-nrese-check-ab": ("tools/nrese-check-ab/", "server/"),
}
TOOL_VERSIONS: Final = (
    ("just", "--version"),
    ("node", "--version"),
    ("npm", "--version"),
    ("git", "--version"),
    ("uv", "--version"),
    # The interpreters uv may pick for a tool or a connector test.
    ("uv", "python", "list", "--only-installed"),
)
STEERING_PREFIXES: Final = ("NODE_", "NPM_CONFIG_", "UV_", "PYTHON", "VITE", "GIT_", "LC_")
STEERING_NAMES: Final = frozenset({"LANG", "TZ"})
UNSTEERING_NAMES: Final = frozenset({"GIT_SSH_COMMAND"})
"""Set by a fleet job to fetch the pinned GTA commit (gta_input.py): how, not what."""
KNOWN_DMW_SETTINGS: Final = frozenset({"DMW_WORKERS"})
"""DMW_ settings a check's result does not depend on: the worker budget sets how many
processes share the work, not what passes."""


@dataclass(frozen=True, slots=True)
class ReuseCache:
    """The host's records of passed checks, for one gate's snapshot."""

    folder: Path
    snapshot: Path
    environment: str
    """The digest of the tools, platform and steering environment."""
    refused: str | None
    """Why no earlier pass may be read in this run, if none may: --fresh, or a DMW_ setting
    the key cannot vouch for. Passes are recorded all the same."""

    @classmethod
    def open(cls, snapshot: Path, *, fresh: bool) -> ReuseCache:
        unknown = sorted(
            name
            for name in os.environ
            if name.upper().startswith("DMW_") and name.upper() not in KNOWN_DMW_SETTINGS
        )
        refused = None
        if fresh:
            refused = "--fresh runs every check"
        elif unknown:
            refused = "the environment sets " + ", ".join(unknown)
        return cls(
            folder=snapshot.parent / CACHE_FOLDER,
            snapshot=snapshot,
            environment=_environment_digest(),
            refused=refused,
        )

    def key(self, phase: str, recipe: str) -> str | None:
        """The phase's key, given its recipe as just reads it; None for a phase never reused."""
        inputs = REUSABLE_INPUTS.get(phase)
        if inputs is None:
            return None
        parts = [RECORD_FORMAT, phase, self.environment, recipe]
        for relative in self._tracked((*inputs, *SHARED_INPUTS)):
            path = self.snapshot / relative
            content = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""
            mode = "x" if sys.platform != "win32" and os.access(path, os.X_OK) else "-"
            parts.append(f"{relative} {content} {mode}")
        return digest(parts)

    def earlier(self, phase: str, key: str) -> dict[str, str] | None:
        """The pass recorded for this key, if the cache may be read and holds a sound one."""
        if self.refused is not None:
            return None
        try:
            record = json.loads((self.folder / phase / f"{key}.json").read_bytes())
        except (OSError, ValueError):
            return None
        expected = {"format": RECORD_FORMAT, "phase": phase, "key": key, "outcome": "passed"}
        if not isinstance(record, dict) or any(record.get(k) != v for k, v in expected.items()):
            return None
        return {name: str(record.get(name)) for name in ("run_id", "commit", "key", "passed_at")}

    def record(self, phase: str, key: str, run_id: str, commit: str, passed_at: str) -> None:
        """Record a pass, whole or not at all, and keep only the newest few per phase."""
        folder = self.folder / phase
        folder.mkdir(parents=True, exist_ok=True)
        record = {
            "format": RECORD_FORMAT,
            "phase": phase,
            "key": key,
            "outcome": "passed",
            "run_id": run_id,
            "commit": commit,
            "passed_at": passed_at,
            "host": platform.node(),
        }
        temporary = folder / f".{key}.{run_id}.tmp"
        # The gate runs on bare Python, without the server's dmw.kernel.json_forms (Q-133).
        temporary.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")  # noqa: TID251
        temporary.replace(folder / f"{key}.json")
        records = sorted(folder.glob("*.json"), key=lambda path: path.stat().st_mtime)
        for stale in records[:-KEPT_RECORDS]:
            with contextlib.suppress(OSError):
                stale.unlink()

    def _tracked(self, inputs: tuple[str, ...]) -> list[str]:
        listing = (self.snapshot / TRACKED_FILES).read_bytes().decode("utf-8").split("\0")
        return sorted(
            name
            for name in listing
            if name
            and any(
                name == entry or (entry.endswith("/") and name.startswith(entry))
                for entry in inputs
            )
        )


def digest(parts: list[str]) -> str:
    """Each part with its length first, so no two lists of parts digest alike."""
    hashed = hashlib.sha256()
    for part in parts:
        encoded = part.encode()
        hashed.update(len(encoded).to_bytes(8, "big") + encoded)
    return hashed.hexdigest()


def _environment_digest() -> str:
    parts = [f"{platform.system()} {platform.release()} {platform.machine()}"]
    for argv in TOOL_VERSIONS:
        found = shutil.which(argv[0])
        answer = "absent" if found is None else capture([found, *argv[1:]]).stdout.strip()
        parts.append(f"{' '.join(argv)}: {answer}")
    for name in sorted(os.environ):
        upper = name.upper()
        steering = upper in STEERING_NAMES or upper.startswith(STEERING_PREFIXES)
        if steering and upper not in UNSTEERING_NAMES:
            parts.append(f"{upper}={os.environ[name]}")
    return digest(parts)
