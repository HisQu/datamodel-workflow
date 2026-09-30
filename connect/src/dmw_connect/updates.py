"""Verify one explicitly selected release before handing it to the OS installer."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import tempfile
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import BinaryIO, Literal
from uuid import UUID

from .lifecycle import RunnerLease

_SHA256 = re.compile(r"[0-9a-fA-F]{64}")
_MSI_VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)")
_MAX_PACKAGE_BYTES = 512 * 1024 * 1024


@dataclass(frozen=True)
class ReleaseTrust:
    product_name: str
    upgrade_code: str
    publisher_sha256: tuple[str, ...]


@dataclass(frozen=True)
class SignatureEvidence:
    status: str
    publisher_sha256: str


@dataclass(frozen=True)
class InstallerIdentity:
    product_name: str
    upgrade_code: str
    version: str


@dataclass(frozen=True)
class UpdateResult:
    state: Literal["handoff_completed", "restart_required", "cancelled", "outcome_unknown"]
    requested_version: str
    package_sha256: str
    native_exit_code: int


def release_trust_from_dict(value: object) -> ReleaseTrust:
    """Only the installed release resource grants publisher/product authority."""
    if not isinstance(value, dict) or set(value) != {"product_name", "upgrade_code", "publisher_sha256"}:
        raise ValueError("No trusted signed release channel is configured in this build")
    name, code, publishers = value["product_name"], value["upgrade_code"], value["publisher_sha256"]
    if not isinstance(name, str) or not name.strip() or not isinstance(code, str):
        raise ValueError("Invalid installed release trust")
    try:
        normalized_code = str(UUID(code.strip("{}")))
    except ValueError as error:
        raise ValueError("Invalid installed release trust") from error
    if not isinstance(publishers, list) or not publishers or any(
        not isinstance(pin, str) or _SHA256.fullmatch(pin) is None for pin in publishers
    ):
        raise ValueError("No trusted signed release publisher is configured in this build")
    return ReleaseTrust(name, normalized_code, tuple(pin.lower() for pin in publishers))


def load_release_trust() -> ReleaseTrust:
    try:
        resource = files("dmw_connect").joinpath("release-policy.json")
        with resource.open("rb") as stream:
            content = stream.read(16385)
        if len(content) > 16384:
            raise ValueError("Invalid installed release trust")
        return release_trust_from_dict(json.loads(content))
    except (FileNotFoundError, json.JSONDecodeError) as error:
        raise ValueError("This build has no trusted signed release channel; use the maintainer's manual installation guidance") from error


def verify_signature(trust: ReleaseTrust, evidence: SignatureEvidence) -> None:
    if evidence.status != "Valid" or evidence.publisher_sha256.lower() not in trust.publisher_sha256:
        raise ValueError("The installer is not signed by this release channel's trusted publisher")


def verify_installer_identity(trust: ReleaseTrust, identity: InstallerIdentity, version: str) -> None:
    if identity.product_name != trust.product_name or identity.upgrade_code.strip("{}").lower() != trust.upgrade_code:
        raise ValueError("The installer belongs to a different product")
    if identity.version != version:
        raise ValueError("The installer version differs from the explicitly selected version")


def _validate_selection(package: Path, sha256: str, version: str) -> None:
    if not package.is_absolute() or package.suffix.lower() != ".msi" or _SHA256.fullmatch(sha256) is None:
        raise ValueError("Select an absolute MSI path and its exact SHA-256")
    match = _MSI_VERSION.fullmatch(version)
    if match is None or any(int(part) > limit for part, limit in zip(match.groups(), (255, 255, 65535), strict=True)):
        raise ValueError("Select an exact Windows Installer version (major.minor.build)")


def _stage_package(source: Path, destination: Path) -> None:
    total = 0
    with source.open("rb") as original, destination.open("xb") as staged:
        while chunk := original.read(1024 * 1024):
            total += len(chunk)
            if total > _MAX_PACKAGE_BYTES:
                raise ValueError("Installer exceeds the supported package size")
            staged.write(chunk)
    if total == 0:
        raise ValueError("Installer is empty")


def _package_sha256(stream: BinaryIO) -> str:
    digest = hashlib.sha256()
    while chunk := stream.read(1024 * 1024):
        digest.update(chunk)
    return digest.hexdigest()


def update_from_package(package: Path, sha256: str, version: str) -> UpdateResult:
    # Trust is checked before touching the user-selected asset or native tools.
    trust = load_release_trust()
    if sys.platform != "win32":
        raise ValueError("Verified installer handoff is supported on Windows only; use manual platform installation guidance")
    _validate_selection(package, sha256, version)
    from .windows_installer import locked_package, read_installer_identity, read_signature, run_installer

    with RunnerLease(), tempfile.TemporaryDirectory(prefix="dmw-connect-update-") as directory:
        staged = Path(directory) / "release.msi"
        _stage_package(package, staged)
        with locked_package(staged) as stream:
            observed_sha = _package_sha256(stream)
            if observed_sha != sha256.lower():
                raise ValueError("Installer SHA-256 differs from the explicitly selected artifact")
            verify_signature(trust, read_signature(staged))
            verify_installer_identity(trust, read_installer_identity(staged), version)
            exit_code = run_installer(staged)
    state: Literal["handoff_completed", "restart_required", "cancelled", "outcome_unknown"]
    if exit_code == 0:
        state = "handoff_completed"
    elif exit_code in (1641, 3010):
        state = "restart_required"
    elif exit_code == 1602:
        state = "cancelled"
    else:
        state = "outcome_unknown"
    return UpdateResult(state, version, observed_sha, exit_code)
