"""`just tool-wheels`: builds the first-party packages DMW tools pin into the connector's
`find_links` folder (scripts/tool_wheels.toml; security review H-2).

Tool environments install from binary wheels only and get no SSH agent or Git credentials,
so a package that lives in a private Git repository cannot be installed for a tool. This
script builds it once instead, as the user, with the user's SSH and outside every sandbox:
for each package in the manifest it fetches the pinned commit, builds the wheel with
`uv build`, checks that the wheel has the pinned version, and replaces older wheels of the
package. A wheel already built from the same commit is kept (`--rebuild` builds again).
`built-from.json` in the folder records which commit each wheel came from.

A package of this repository (`path`) is built from the checkout, and its wheel must have the
digest the manifest pins: the reviewed wheel, byte for byte (uv's builds are reproducible for
one uv version, versions.toml's, and canonical source permissions). Every build runs that uv:
the one on PATH if it is that version, else that version fetched and run by it (`uv_command`),
so any uv the README installs builds the reviewed wheels. Checkout packages are
built from a temporary copy with non-executable regular files, so WSL's NTFS permission
view cannot change their wheel bytes. A connector release carries these wheels
(`--release --out <folder>`, run by connector/scripts/package-sea.mjs), so an installed
connector needs no wheel folder (plan CI-4.6). With `--wheels <folder>` it also carries each
Git package that names its reviewed wheel's sha256, from that folder and only as those bytes
(`carry_reviewed_wheels`): a release job can't reach the other repository, and those builds
aren't reproducible, so the wheel is built once here and passed in (docs/connector-release.md RE-2).

Standard library only; Git and uv do the work.
"""

from __future__ import annotations

import argparse
import hashlib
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
from pinned_versions import load as load_pinned_versions

MANIFEST_FILE: Final = REPOSITORY_ROOT / "scripts" / "tool_wheels.toml"
RECORD_FILE_NAME: Final = "built-from.json"
_COMMIT: Final = re.compile(r"^[0-9a-f]{40}$")
_VERSION: Final = re.compile(r"^[A-Za-z0-9.+!_-]+$")
_GIT_SOURCE: Final = re.compile(r"^(ssh://|git@|https://)")
_SHA256: Final = re.compile(r"^[0-9a-f]{64}$")
_CHECKOUT_PATH: Final = re.compile(r"^tools/[a-z0-9][a-z0-9-]*$")
PINNED_UV: Final = load_pinned_versions().tools["uv"]
"""The uv the reviewed wheels were built with (versions.toml), which every build here runs."""


@dataclass(frozen=True, slots=True)
class GitPackage:
    """A package tools pin as `name==version`, built from one commit of its repository."""

    name: str
    version: str
    git: str
    commit: str
    sha256: str = ""
    """The reviewed wheel's digest, which a release carries (`carry_reviewed_wheels`); empty: a
    release doesn't carry it. Its builds needn't be reproducible, so local builds don't check it."""

    @property
    def wheel_prefix(self) -> str:
        """The start of its wheel's file name (PEP 427: `-` and `.` in the name become `_`)."""
        return f"{re.sub(r'[-_.]+', '_', self.name).lower()}-"


@dataclass(frozen=True, slots=True)
class CheckoutPackage:
    """A package of this repository tools pin as `name==version`, pinned to its reviewed wheel."""

    name: str
    version: str
    path: str
    """Its folder, relative to the repository root, such as `tools/text-corpus`."""
    sha256: str
    """The reviewed wheel's digest: a build with any other is refused."""

    @property
    def wheel_prefix(self) -> str:
        return f"{re.sub(r'[-_.]+', '_', self.name).lower()}-"


Package = GitPackage | CheckoutPackage


def read_manifest(text: str) -> list[Package]:
    """The packages of scripts/tool_wheels.toml; `ValueError` for anything not pinned."""
    packages: list[Package] = []
    for entry in tomllib.loads(text).get("packages", []):
        name = str(entry.get("name", ""))
        version = str(entry.get("version", ""))
        if not name or _VERSION.fullmatch(version) is None:
            message = f"A package in {MANIFEST_FILE.name} names no name or version: {entry}"
            raise ValueError(message)
        package: Package
        if "path" in entry:
            package = CheckoutPackage(
                name=name, version=version, path=str(entry["path"]), sha256=str(entry.get("sha256", ""))
            )
            if _CHECKOUT_PATH.fullmatch(package.path) is None or _SHA256.fullmatch(package.sha256) is None:
                message = f"{name}: give its folder under tools/ and its reviewed wheel's sha256."
                raise ValueError(message)
        else:
            package = GitPackage(
                name=name,
                version=version,
                git=str(entry.get("git", "")),
                commit=str(entry.get("commit", "")),
                sha256=str(entry.get("sha256", "")),
            )
            if _GIT_SOURCE.match(package.git) is None or _COMMIT.fullmatch(package.commit) is None:
                message = f"{name}: give the Git repository and a full 40-character commit."
                raise ValueError(message)
            if package.sha256 and _SHA256.fullmatch(package.sha256) is None:
                message = f"{name}: its reviewed wheel's sha256 is 64 hexadecimal characters."
                raise ValueError(message)
        packages.append(package)
    return packages


def wheel_version(package: Package, wheel: Path) -> str:
    """The version a built wheel's file name carries."""
    if not wheel.name.lower().startswith(package.wheel_prefix):
        message = f"{wheel.name} is not a wheel of {package.name}."
        raise ValueError(message)
    return wheel.name[len(package.wheel_prefix) :].split("-", 1)[0]


def build(package: Package, wheels_directory: Path, *, rebuild: bool) -> tuple[Path, bool]:
    """The package's wheel in `wheels_directory`, and whether it was built now."""
    if isinstance(package, CheckoutPackage):
        return _build_checkout(package, wheels_directory, rebuild=rebuild)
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
        _run([*_uv(), "build", "--wheel", "--quiet", "--out-dir", str(built), str(checkout)])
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


def checkout_wheel(name: str, wheels_directory: Path) -> Path:
    """The reviewed wheel of this repository's package `name`, built into `wheels_directory`."""
    packages = read_manifest(MANIFEST_FILE.read_text(encoding="utf-8"))
    package = next((p for p in packages if isinstance(p, CheckoutPackage) and p.name == name), None)
    if package is None:
        message = f"{MANIFEST_FILE.name} names no package {name} of this repository."
        raise ValueError(message)
    return _build_checkout(package, wheels_directory, rebuild=False)[0]


def carry_reviewed_wheels(packages: list[Package], given: Path, out: Path) -> list[Path]:
    """Each Git package's reviewed wheel, copied from `given` into `out` for a release.

    A release job can't reach another Git repository and these builds aren't reproducible,
    so the wheel built once, with the user's SSH, is passed in (docs/connector-release.md
    RE-2). It is carried only as the bytes the manifest pins: exactly one regular file in
    `given` with the package's name and version, and its sha256. Anything else stops the
    release before anything is copied."""
    chosen: list[tuple[Path, str]] = []
    for package in packages:
        if not isinstance(package, GitPackage):
            continue
        if not package.sha256:
            message = f"{package.name} has no reviewed sha256 in {MANIFEST_FILE.name} to carry."
            raise RuntimeError(message)
        candidates = [
            file
            for file in _wheels_of(package, given)
            # Exactly `.whl`: packaging carries only that (package-sea.mjs), and a glob on
            # Windows also matches `.WHL`, which would otherwise be dropped without a word.
            if file.name.endswith(".whl")
            and file.is_file()
            and not file.is_symlink()
            and wheel_version(package, file) == package.version
        ]
        if len(candidates) != 1:
            found = "no wheel" if not candidates else f"{len(candidates)} wheels"
            pinned = f"{package.name}=={package.version}"
            message = f"{given} holds {found} of {pinned}; a release carries exactly one."
            raise RuntimeError(message)
        digest = sha256_of(candidates[0])
        if digest != package.sha256:
            message = (
                f"{candidates[0].name} has sha256 {digest}, but {MANIFEST_FILE.name} pins the "
                f"reviewed {package.sha256}: a release carries only those bytes."
            )
            raise RuntimeError(message)
        chosen.append((candidates[0], digest))
    out.mkdir(parents=True, exist_ok=True)
    carried = []
    for wheel, digest in chosen:
        target = out / wheel.name
        shutil.copyfile(wheel, target)
        if sha256_of(target) != digest:
            message = f"{target} changed while it was copied."
            raise RuntimeError(message)
        carried.append(target)
    return carried


def _build_checkout(
    package: CheckoutPackage, wheels_directory: Path, *, rebuild: bool
) -> tuple[Path, bool]:
    """The reviewed wheel of a package of this checkout; a build of another digest is refused."""
    existing = _wheels_of(package, wheels_directory)
    if not rebuild and len(existing) == 1 and sha256_of(existing[0]) == package.sha256:
        return existing[0], False
    # On Linux, TMPDIR can itself be an NTFS mount whose chmod cannot clear execute bits.
    # Keep the canonical source on the system's native temporary filesystem instead.
    temporary_root = "/tmp" if sys.platform == "linux" else None  # noqa: S108 - disposable build inputs
    with tempfile.TemporaryDirectory(prefix="dmw-tool-wheel-", dir=temporary_root) as scratch:
        built = Path(scratch) / "wheel"
        source = Path(scratch) / "source"
        # These Python packages contain code and data, not executable files. uv records
        # executable bits in wheels; WSL reports every NTFS file as executable. Build a
        # canonical copy instead of changing the checkout or accepting another digest.
        shutil.copytree(
            REPOSITORY_ROOT / package.path, source, ignore=shutil.ignore_patterns(".venv")
        )
        for file in source.rglob("*"):
            if file.is_file():
                file.chmod(0o644)
        _run([*_uv(), "build", "--wheel", "--quiet", "--out-dir", str(built), str(source)])
        wheels = sorted(built.glob("*.whl"))
        if len(wheels) != 1:
            message = f"{package.name}: expected one wheel, uv built {len(wheels)}."
            raise RuntimeError(message)
        version = wheel_version(package, wheels[0])
        if version != package.version:
            message = f"{package.path} builds version {version}, but tools pin {package.version}."
            raise RuntimeError(message)
        digest = sha256_of(wheels[0])
        if digest != package.sha256:
            message = (
                f"{package.path} builds a wheel with sha256 {digest}, not the reviewed "
                f"{package.sha256} that {MANIFEST_FILE.name} pins, so it is not used. If you "
                f"changed nothing there, `git status {package.path}` shows which files differ "
                "from your checkout's commit; restore them. A change to the package gets its "
                "new digest only in a reviewed commit."
            )
            raise RuntimeError(message)
        wheels_directory.mkdir(parents=True, exist_ok=True)
        for old in existing:
            old.unlink()
        target = wheels_directory / wheels[0].name
        shutil.copy2(wheels[0], target)
    return target, True


def sha256_of(file: Path) -> str:
    return hashlib.sha256(file.read_bytes()).hexdigest()


def _wheels_of(package: Package, wheels_directory: Path) -> list[Path]:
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


def _uv() -> list[str]:
    """The command that runs `PINNED_UV` here."""
    uv = shutil.which("uv")
    if uv is None:
        message = "uv is not on PATH; see README.md, step A1."
        raise RuntimeError(message)
    installed = subprocess.run(  # noqa: S603 - the uv on PATH, a fixed argument
        [uv, "--version"], check=True, capture_output=True, text=True
    ).stdout
    command = uv_command(uv, installed, PINNED_UV)
    if len(command) > 1:
        say(f"    building with uv {PINNED_UV}, the reviewed wheels' version (uv fetches it once)")
    return command


def uv_command(uv: str, installed: str, pinned: str) -> list[str]:
    """`uv` itself if `uv --version` printed `installed` at the `pinned` version; else `uv`
    running the pinned version, which it fetches once into its cache."""
    words = installed.split()
    if len(words) > 1 and words[0] == "uv" and words[1] == pinned:
        return [uv]
    return [uv, "tool", "run", f"uv@{pinned}"]


def say(text: str) -> None:
    sys.stdout.write(f"{text}\n")
    sys.stdout.flush()


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the wheels DMW tools pin.")
    parser.add_argument("--rebuild", action="store_true", help="build again even if current")
    parser.add_argument(
        "--release", action="store_true", help="only this repository's packages, as a release carries them"
    )
    parser.add_argument("--out", type=Path, default=WHEELS_DIRECTORY, help="the wheel folder")
    parser.add_argument(
        "--wheels",
        type=Path,
        help="with --release: a folder of the Git packages' reviewed wheels, carried too",
    )
    arguments = parser.parse_args()
    if arguments.wheels is not None and not arguments.release:
        parser.error("--wheels goes with --release")
    packages = read_manifest(MANIFEST_FILE.read_text(encoding="utf-8"))
    for package in packages:
        if arguments.release and not isinstance(package, CheckoutPackage):
            continue
        source = package.path if isinstance(package, CheckoutPackage) else package.commit[:12]
        say(f"{package.name}=={package.version} from {source}...")
        try:
            wheel, built = build(package, arguments.out, rebuild=arguments.rebuild)
        except (subprocess.CalledProcessError, RuntimeError) as error:
            say(f"    failed: {error}")
            if isinstance(package, GitPackage):
                say("    Git needs SSH access to the repository (`git ls-remote <repository>`).")
            return 1
        say(f"    {'built' if built else 'current'}: {wheel.name}")
    if arguments.release and arguments.wheels is not None:
        try:
            for wheel in carry_reviewed_wheels(packages, arguments.wheels, arguments.out):
                say(f"    carried, reviewed sha256: {wheel.name}")
        except (OSError, RuntimeError, ValueError) as error:
            say(f"    failed: {error}")
            return 1
    if arguments.release:
        return 0
    say(f"\nThe wheels are in {arguments.out}, the connector's find_links folder.")
    say("Restart `just connector-run` if it runs, so tool environments see them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
