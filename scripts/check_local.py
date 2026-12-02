"""Warn about local resources. Metadata only: this command never removes anything."""

# CLI warnings are the requested output.
# ruff: noqa: T201
from __future__ import annotations

import datetime as dt
import json
import subprocess
import tempfile
import tomllib
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from docker_command import DockerUnanswered, run_docker

UTC = dt.UTC


@dataclass
class Finding:
    name: str
    size: int | None
    age_days: float
    reason: str


def folder_size(path: Path) -> int:
    """Count file bytes without opening contents or following links/junctions."""
    if path.name == "agent-profiles" or path.is_symlink() or path.is_junction():
        return 0
    if path.is_file():
        return path.stat().st_size
    size = 0
    for child in path.iterdir():
        with suppress(OSError):
            size += folder_size(child)
    return size


def date_value(value: object) -> dt.date:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str):
        return dt.date.fromisoformat(value)
    message = "expected an ISO date"
    raise ValueError(message)


def ownership_warning(folder: Path, today: dt.date) -> str:
    owner_file = folder / ".owner.toml"
    if not owner_file.is_file():
        return "missing .owner.toml"
    if owner_file.is_symlink():
        return "invalid .owner.toml: ownership file must not be a link"
    try:
        with owner_file.open("rb") as source:
            owner = tomllib.load(source)
        return validate_owner(owner, today)
    except (OSError, ValueError) as error:
        return f"invalid .owner.toml: {error}"


def validate_owner(owner: dict[str, object], today: dt.date) -> str:
    for key in ("owner", "purpose"):
        value = owner.get(key)
        if not isinstance(value, str) or not value.strip():
            message = f"{key} must be a nonempty string"
            raise ValueError(message)
    if type(owner.get("keep")) is not bool:
        message = "keep must be a boolean"
        raise ValueError(message)
    date_value(owner.get("created"))
    return "expired .owner.toml" if date_value(owner.get("expires")) < today else ""


def folder_findings(locals_: list[Path], temp: Path, now: dt.datetime) -> list[Finding]:
    findings = []
    for local in locals_:
        if not local.is_dir():
            continue
        for folder in sorted(local.iterdir()):
            if not folder.is_dir() or folder.is_symlink() or folder.is_junction():
                continue
            reason = ownership_warning(folder, now.date())
            if reason:
                findings.append(
                    Finding(
                        str(folder),
                        folder_size(folder),
                        max(0, (now.timestamp() - folder.stat().st_mtime) / 86400),
                        reason,
                    )
                )
    if temp.is_dir():
        for entry in sorted(temp.glob("dmw-*")):
            age = (now.timestamp() - entry.stat().st_mtime) / 86400
            if age > 2:
                findings.append(
                    Finding(str(entry), folder_size(entry), age, "temp entry older than 2 days")
                )
    return findings


def docker(*arguments: str) -> str:
    """A read-only query's output within 10 s; any failure ends the Docker part of the check."""
    answer = run_docker(["docker", *arguments], seconds=10)
    answer.check_returncode()
    return answer.stdout


def docker_findings(now: dt.datetime) -> list[Finding]:
    findings = []
    # Formats deliberately exclude environment variables and other container configuration.
    containers = docker(
        "ps", "-a", "--size", "--filter", "label=dmw.owner", "--format", "{{json .}}"
    )
    for line in containers.splitlines():
        container = json.loads(line)
        if container["State"] not in ("exited", "dead", "created"):
            continue
        created = docker("inspect", "--format", "{{.Created}}", container["ID"]).strip()
        age = (now - dt.datetime.fromisoformat(created)).total_seconds() / 86400
        findings.append(
            Finding(
                container["Names"],
                None,
                max(0, age),
                f"stopped labelled container; size={container['Size']}",
            )
        )
    volumes = docker(
        "volume",
        "ls",
        "--filter",
        "dangling=true",
        "--filter",
        "label=dmw.owner",
        "--format",
        "{{.Name}}",
    )
    for name in volumes.splitlines():
        created = docker("volume", "inspect", "--format", "{{.CreatedAt}}", name).strip()
        age = (now - dt.datetime.fromisoformat(created)).total_seconds() / 86400
        findings.append(Finding(name, None, max(0, age), "dangling labelled volume"))
    return findings


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    now = dt.datetime.now(UTC)
    findings: list[Finding] = []
    # Both the v2 runtime and the shared checkout's scratch folders live here.
    for local in (root / ".local", root.parent / ".local"):
        try:
            findings.extend(folder_findings([local], Path("/nonexistent"), now))
        except OSError as error:
            print(f"Warning: cannot inspect {local}: {error}")
    try:
        findings.extend(folder_findings([], Path(tempfile.gettempdir()), now))
    except OSError as error:
        print(f"Warning: cannot inspect temp: {error}")
    try:
        findings.extend(docker_findings(now))
    except (OSError, subprocess.SubprocessError, DockerUnanswered, ValueError, KeyError) as error:
        print(f"Warning: Docker inspection unavailable ({type(error).__name__}).")
    for item in findings:
        size = "unavailable" if item.size is None else f"{item.size:,} bytes"
        print(f"Warning: {item.name} | size={size} | age={item.age_days:.1f} days | {item.reason}")
    print(f"check-local: {len(findings)} warning(s); read-only, nothing deleted.")
    return 0


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # noqa: BLE001 - this warning-only CLI must always exit zero.
        # Local hygiene must never become a failing code gate.
        print(f"Warning: local inspection incomplete ({type(error).__name__}).")
    raise SystemExit(0)
