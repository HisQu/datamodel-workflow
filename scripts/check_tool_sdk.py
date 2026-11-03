# ruff: noqa: S603, S607, T201
# Fixed git commands and CLI output; standard library only, like every quick check.
"""`just check-tool-sdk`: a tool SDK version names exactly one set of bytes.

The server sends the tool SDK with every tool run (server/src/dmw/threads/tool_runs/). Its lock,
`tool-sdk.lock.toml`, records the current version and, for each version, every file's
`sha256:`. This check fails when:

- a file's bytes differ from its entry under the current version ("changed without a new
  version": `dmw-tool-sdk/1` had functions added while its name stayed, 2 Nov 2026);
- the folder's files and the current version's files differ;
- a file does not declare the current version (`sdk_version` / `sdkVersion`), once;
- a version recorded in the lock at the merge base with the integration branch is changed or
  removed. This half needs git and the integration ref; a snapshot without them runs the rest.

`--record` writes the lock for the version the files declare; it refuses to rewrite a version
the integration branch recorded, so only a version still being built is recorded again. The
baseline of today's violations is empty: the version whose bytes
changed silently, `dmw-tool-sdk/1`, never had a lock and leaves with the connector's copy.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Final

REPOSITORY: Final = Path(__file__).resolve().parents[1]
SDK_RELATIVE: Final = "server/src/dmw/threads/tool_runs/sdk"
LOCK_NAME: Final = "tool-sdk.lock.toml"
INTEGRATION_REF: Final = "origin/v2"
SDK_SUFFIXES: Final = (".py", ".mjs")
DECLARATION: Final = re.compile(
    r'^(?:sdk_version: Final = |export const sdkVersion = )"(?P<version>[^"]+)";?$', re.MULTILINE
)
LOCK_HEADER: Final = """\
# The tool SDK's versions: each names exactly one set of bytes. The server sends the current
# version's files with every tool run (dmw.threads.tool_runs.sdk_files); a run records the
# version and the digest that ran. `just check-tool-sdk` fails when a file's bytes differ from
# its version's entry here, or when a version recorded on the integration branch is changed or
# removed: a changed SDK is a new version (`python scripts/check_tool_sdk.py --record`).
"""

type Versions = dict[str, dict[str, str]]


def digest(data: bytes) -> str:
    return f"sha256:{hashlib.sha256(data).hexdigest()}"


def sdk_files(folder: Path) -> dict[str, bytes]:
    """The SDK's files by name: every `.py` and `.mjs` in its folder but the folder's own
    `__init__.py`, which states its purpose and is never sent."""
    return {
        path.name: path.read_bytes()
        for path in sorted(folder.iterdir())
        if path.is_file() and path.suffix in SDK_SUFFIXES and path.name != "__init__.py"
    }


def parse_lock(text: str) -> tuple[str, Versions]:
    """The lock's current version and its versions; `ValueError` for any other shape."""
    raw = tomllib.loads(text)
    current, versions = raw.get("current"), raw.get("versions")
    if not isinstance(current, str) or not isinstance(versions, dict):
        message = f"{LOCK_NAME} needs `current` and a `versions` table."
        raise ValueError(message)
    checked: Versions = {}
    for version, files in versions.items():
        if not isinstance(files, dict) or not all(
            isinstance(value, str) for value in files.values()
        ):
            message = f"{LOCK_NAME}: version {version} is not a table of file digests."
            raise ValueError(message)
        checked[version] = dict(files)
    return current, checked


def declared_versions(files: dict[str, bytes]) -> dict[str, list[str]]:
    """Each file's declared SDK versions; a file declares exactly one."""
    return {name: DECLARATION.findall(data.decode("utf-8")) for name, data in files.items()}


def problems(files: dict[str, bytes], lock_text: str, base_lock_text: str | None) -> list[str]:
    """Everything that breaks "a version names one set of bytes"; empty when it holds."""
    try:
        current, versions = parse_lock(lock_text)
    except (ValueError, tomllib.TOMLDecodeError) as error:
        return [str(error)]
    found: list[str] = []
    recorded = versions.get(current)
    if recorded is None:
        return [f"{LOCK_NAME} records no files for its current version {current}."]
    for name, declared in declared_versions(files).items():
        if declared != [current]:
            found.append(
                f"{name} declares {declared or 'no version'}; the lock's current is {current}."
            )
    for name in sorted(set(files) - set(recorded)):
        found.append(f"{name} is not in version {current}: record a new version.")
    for name in sorted(set(recorded) - set(files)):
        found.append(f"{name} of version {current} is missing.")
    for name in sorted(set(files) & set(recorded)):
        if digest(files[name]) != recorded[name]:
            found.append(
                f"{name} changed without a new version: its bytes differ from {current}'s. "
                "Declare a new version in every SDK file and run "
                "`python scripts/check_tool_sdk.py --record`."
            )
    if base_lock_text is not None:
        found.extend(history_problems(versions, base_lock_text))
    return found


def history_problems(versions: Versions, base_lock_text: str) -> list[str]:
    """A version the integration branch recorded may never change or go."""
    try:
        _, base_versions = parse_lock(base_lock_text)
    except (ValueError, tomllib.TOMLDecodeError):
        return []
    return [
        f"Version {version}, recorded on {INTEGRATION_REF}, was changed or removed: a version names "
        "one set of bytes for good."
        for version, files in sorted(base_versions.items())
        if versions.get(version) != files
    ]


def base_lock(repository: Path) -> str | None:
    """The lock at the merge base with the integration branch: `""` when the lock did not exist
    there yet, `None` without git or without the ref (then the history is unknown)."""
    relative = f"{SDK_RELATIVE}/{LOCK_NAME}"
    try:
        base = subprocess.run(
            ["git", "merge-base", "HEAD", INTEGRATION_REF],
            cwd=repository,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        if base.returncode != 0:
            return None
        shown = subprocess.run(
            ["git", "show", f"{base.stdout.strip()}:{relative}"],
            cwd=repository,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return shown.stdout if shown.returncode == 0 else ""


def recorded_lock(files: dict[str, bytes], lock_text: str, base_lock_text: str | None) -> str:
    """The lock with the version every file declares as current, with their digests. A version
    the integration branch has not recorded yet may be recorded again while it is built; one it
    has, or any the lock holds when the history is unknown, is refused (`ValueError`), as are
    files that disagree on their version."""
    _, versions = parse_lock(lock_text)
    declared = {version for found in declared_versions(files).values() for version in found}
    if len(declared) != 1 or any(len(found) != 1 for found in declared_versions(files).values()):
        message = (
            f"Every SDK file must declare the same one version; they declare {sorted(declared)}."
        )
        raise ValueError(message)
    (version,) = declared
    released = parse_lock(base_lock_text)[1] if base_lock_text else {}
    if version in versions and (base_lock_text is None or version in released):
        message = f"Version {version} is recorded already; a changed SDK needs a new version."
        raise ValueError(message)
    versions[version] = {name: digest(data) for name, data in files.items()}
    lines = [LOCK_HEADER, f'current = "{version}"\n']
    for name in sorted(versions, key=_version_order):
        lines.append(f'\n[versions."{name}"]\n')
        lines.extend(f'"{file}" = "{value}"\n' for file, value in sorted(versions[name].items()))
    return "".join(lines)


def _version_order(version: str) -> tuple[int, str]:
    number = version.rpartition("/")[2]
    return (int(number), version) if number.isdigit() else (0, version)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--record", action="store_true", help="record the version the files declare"
    )
    arguments = parser.parse_args()
    folder = REPOSITORY / SDK_RELATIVE
    lock = folder / LOCK_NAME
    files = sdk_files(folder)
    base = base_lock(REPOSITORY)
    if arguments.record:
        try:
            lock.write_text(
                recorded_lock(files, lock.read_text(encoding="utf-8"), base),
                encoding="utf-8",
                newline="\n",
            )
        except ValueError as error:
            print(f"check-tool-sdk: {error}", file=sys.stderr)
            return 1
        print(f"check-tool-sdk: recorded {lock.relative_to(REPOSITORY).as_posix()}")
        return 0
    found = problems(files, lock.read_text(encoding="utf-8"), base)
    for problem in found:
        print(f"check-tool-sdk: {problem}", file=sys.stderr)
    if not found and base is None:
        print(
            f"check-tool-sdk: ok (no lock at the merge base with {INTEGRATION_REF}: history not compared)"
        )
    elif not found:
        print("check-tool-sdk: ok")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
