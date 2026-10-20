"""`just tool-wheels`: builds the first-party packages DMW tools pin into the connector's
`find_links` folder (scripts/tool_wheels.toml; security review H-2).

Tool environments install from binary wheels only and get no SSH agent or Git credentials,
so a package that lives in a private Git repository cannot be installed for a tool. This
script builds it once instead, as the user, with the user's SSH and outside every sandbox:
for each package in the manifest it fetches the pinned commit, builds the wheel with
`uv build`, checks that the wheel has the pinned version, and replaces older wheels of the
package. A wheel already built from the same commit is kept (`--rebuild` builds again).
`built-from.json` in the folder records which commit each wheel came from.

Standard library only; Git and uv do the work.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from local_setup import REPOSITORY_ROOT, WHEELS_DIRECTORY

MANIFEST_FILE: Final = REPOSITORY_ROOT / "scripts" / "tool_wheels.toml"
RECORD_FILE_NAME: Final = "built-from.json"
_COMMIT: Final = re.compile(r"^[0-9a-f]{40}$")
_VERSION: Final = re.compile(r"^[A-Za-z0-9.+!_-]+$")
_GIT_SOURCE: Final = re.compile(r"^(ssh://|git@|https://)")


@dataclass(frozen=True, slots=True)
class GitPackage:
    """A package tools pin as `name==version`, built from one commit of its repository."""

    name: str
    version: str
    git: str
    commit: str

    @property
    def wheel_prefix(self) -> str:
        """The start of its wheel's file name (PEP 427: `-` and `.` in the name become `_`)."""
        return f"{re.sub(r'[-_.]+', '_', self.name).lower()}-"


def read_manifest(text: str) -> list[GitPackage]:
    """The packages of scripts/tool_wheels.toml; `ValueError` for anything not pinned."""
    packages: list[GitPackage] = []
    for entry in tomllib.loads(text).get("packages", []):
        package = GitPackage(
            name=str(entry.get("name", "")),
            version=str(entry.get("version", "")),
            git=str(entry.get("git", "")),
            commit=str(entry.get("commit", "")),
        )
        if not package.name or _VERSION.fullmatch(package.version) is None:
            message = f"A package in {MANIFEST_FILE.name} names no name or version: {entry}"
            raise ValueError(message)
        if _GIT_SOURCE.match(package.git) is None or _COMMIT.fullmatch(package.commit) is None:
            message = f"{package.name}: give the Git repository and a full 40-character commit."
            raise ValueError(message)
        packages.append(package)
    return packages


def wheel_version(package: GitPackage, wheel: Path) -> str:
    """The version a built wheel's file name carries."""
    if not wheel.name.lower().startswith(package.wheel_prefix):
        message = f"{wheel.name} is not a wheel of {package.name}."
        raise ValueError(message)
    return wheel.name[len(package.wheel_prefix) :].split("-", 1)[0]


def build(package: GitPackage, wheels_directory: Path, *, rebuild: bool) -> tuple[Path, bool]:
    """The package's wheel in `wheels_directory`, and whether it was built now."""
    record = _read_record(wheels_directory)
    existing = _wheels_of(package, wheels_directory)
    if not rebuild and len(existing) == 1 and record.get(existing[0].name) == package.commit:
        return existing[0], False
    with tempfile.TemporaryDirectory(prefix="dmw-tool-wheel-") as scratch:
        checkout = Path(scratch) / "source"
        built = Path(scratch) / "wheel"
        git = ["git", "-C", str(checkout)]
        _run(["git", "init", "--quiet", str(checkout)])
        _run([*git, "fetch", "--quiet", "--depth", "1", package.git, package.commit])
        _run([*git, "checkout", "--quiet", "FETCH_HEAD"])
        _run([_uv(), "build", "--wheel", "--quiet", "--out-dir", str(built), str(checkout)])
        wheels = sorted(built.glob("*.whl"))
        if len(wheels) != 1:
            message = f"{package.name}: expected one wheel, uv built {len(wheels)}."
            raise RuntimeError(message)
        version = wheel_version(package, wheels[0])
        if version != package.version:
            message = (
                f"{package.name} at {package.commit[:12]} builds version {version}, but tools pin "
                f"{package.version}. Correct the manifest ({MANIFEST_FILE.name})."
            )
            raise RuntimeError(message)
        wheels_directory.mkdir(parents=True, exist_ok=True)
        for old in existing:
            old.unlink()
            record.pop(old.name, None)
        target = wheels_directory / wheels[0].name
        shutil.copy2(wheels[0], target)
    record[target.name] = package.commit
    (wheels_directory / RECORD_FILE_NAME).write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return target, True


def _wheels_of(package: GitPackage, wheels_directory: Path) -> list[Path]:
    if not wheels_directory.is_dir():
        return []
    return sorted(
        wheel
        for wheel in wheels_directory.glob("*.whl")
        if wheel.name.lower().startswith(package.wheel_prefix)
    )


def _read_record(wheels_directory: Path) -> dict[str, str]:
    try:
        record = json.loads((wheels_directory / RECORD_FILE_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(record, dict):
        return {}
    return {str(name): str(commit) for name, commit in record.items()}


def _run(command: list[str]) -> None:
    subprocess.run(command, check=True)  # noqa: S603 - fixed commands, pinned sources


def _uv() -> str:
    uv = shutil.which("uv")
    if uv is None:
        message = "uv is not on PATH; see README.md, step A1."
        raise RuntimeError(message)
    return uv


def say(text: str) -> None:
    sys.stdout.write(f"{text}\n")
    sys.stdout.flush()


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the wheels DMW tools pin from Git.")
    parser.add_argument("--rebuild", action="store_true", help="build again even if current")
    arguments = parser.parse_args()
    packages = read_manifest(MANIFEST_FILE.read_text(encoding="utf-8"))
    for package in packages:
        say(f"{package.name}=={package.version} from {package.commit[:12]}...")
        try:
            wheel, built = build(package, WHEELS_DIRECTORY, rebuild=arguments.rebuild)
        except (subprocess.CalledProcessError, RuntimeError) as error:
            say(f"    failed: {error}")
            say("    Git needs SSH access to the repository (`git ls-remote <repository>`).")
            return 1
        say(f"    {'built' if built else 'current'}: {wheel.name}")
    say(f"\nThe wheels are in {WHEELS_DIRECTORY}, the connector's find_links folder.")
    say("Restart `just connector-run` if it runs, so tool environments see them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
