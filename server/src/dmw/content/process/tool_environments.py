"""The environment a Python tool declares: its PEP 723 `script` block (processes.md P-2).

    # /// script
    # requires-python = "==3.13.*"
    # dependencies = ["dmw-annual-reports==1.1.0"]
    #
    # [tool.uv]
    # exclude-newer = "2026-10-15T00:00:00Z"
    # ///

The block is part of the tool's code, stored byte for byte; the server only reads it, so
a reviewer sees in one file what the tool runs on. The connector installs exactly this
environment with uv (connector.md, Python runtime). For runs to be reproducible, every
dependency is pinned to one version (`==`), and `exclude-newer` fixes the resolution of
what those pins pull in: the same block resolves to the same versions on every PC.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from datetime import datetime
from typing import Final

SCRIPT_BLOCK_START: Final = "# /// script"
SCRIPT_BLOCK_END: Final = "# ///"
MAXIMUM_DEPENDENCIES: Final = 50
_PINNED_REQUIREMENT: Final = re.compile(
    r"^(?P<name>[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)"
    r"(?:\[[A-Za-z0-9._,-]+\])?==(?P<version>[A-Za-z0-9.+!_-]+)$"
)
"""`name==version`, optionally with extras; no markers, URLs or ranges."""


@dataclass(frozen=True, slots=True)
class PythonEnvironment:
    """What a Python tool runs on, as its script block declares it."""

    requires_python: str
    dependencies: tuple[str, ...]
    """Each `name==version`."""
    exclude_newer: str
    """An RFC 3339 time: no distribution uploaded later is considered."""


def python_environment_problems(code: str) -> tuple[PythonEnvironment | None, list[str]]:
    """The declared environment, or the reasons the script block is missing or unfit."""
    block = _script_block(code)
    if block is None:
        return None, [
            f"A Python tool declares its environment in a '{SCRIPT_BLOCK_START}' block "
            "(PEP 723) after its header."
        ]
    try:
        metadata = tomllib.loads(block)
    except tomllib.TOMLDecodeError as error:
        return None, [f"The script block is not TOML: {error}"]
    problems: list[str] = []
    requires_python = metadata.get("requires-python")
    if not isinstance(requires_python, str) or not requires_python.strip():
        problems.append("The script block names no requires-python.")
    dependencies = metadata.get("dependencies", [])
    if not isinstance(dependencies, list) or not all(isinstance(d, str) for d in dependencies):
        problems.append("The script block's dependencies are not a list of strings.")
        dependencies = []
    if len(dependencies) > MAXIMUM_DEPENDENCIES:
        problems.append(f"The script block lists more than {MAXIMUM_DEPENDENCIES} dependencies.")
    problems.extend(
        f"Dependency '{dependency}' is not pinned to one version as 'name==version'."
        for dependency in dependencies
        if _PINNED_REQUIREMENT.fullmatch(dependency.replace(" ", "")) is None
    )
    exclude_newer = _exclude_newer(metadata)
    if exclude_newer is None:
        problems.append(
            "The script block's [tool.uv] table names no exclude-newer time (RFC 3339), so the "
            "versions the pins pull in would differ from PC to PC."
        )
    if problems or not isinstance(requires_python, str) or exclude_newer is None:
        return None, problems
    return (
        PythonEnvironment(
            requires_python=requires_python.strip(),
            dependencies=tuple(dependency.replace(" ", "") for dependency in dependencies),
            exclude_newer=exclude_newer,
        ),
        [],
    )


def _script_block(code: str) -> str | None:
    """The TOML of the first `# /// script` block, comment prefixes removed (PEP 723)."""
    lines = code.split("\n")
    try:
        start = lines.index(SCRIPT_BLOCK_START)
    except ValueError:
        return None
    content: list[str] = []
    for line in lines[start + 1 :]:
        if line == SCRIPT_BLOCK_END:
            return "\n".join(content)
        if line == "#":
            content.append("")
        elif line.startswith("# "):
            content.append(line[2:])
        else:
            return None
    return None


def _exclude_newer(metadata: dict[str, object]) -> str | None:
    tool = metadata.get("tool")
    uv = tool.get("uv") if isinstance(tool, dict) else None
    value = uv.get("exclude-newer") if isinstance(uv, dict) else None
    if isinstance(value, datetime):
        return value.isoformat().replace("+00:00", "Z")
    if not isinstance(value, str):
        return None
    try:
        datetime.fromisoformat(value)
    except ValueError:
        return None
    return value
