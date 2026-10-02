"""Which DMW build is running, observed once per process for provenance."""

from __future__ import annotations

import functools
import importlib.metadata
import json
import os
import re
import subprocess
from pathlib import Path

from datamodel_workflow.pipeline.models import SoftwareRevision

DISTRIBUTION = "datamodel-workflow"
REVISION_ENV = "DMW_REVISION"
_COMMIT = re.compile(r"[0-9a-f]{40}")


def _version() -> str | None:
    try:
        return importlib.metadata.version(DISTRIBUTION)
    except importlib.metadata.PackageNotFoundError:
        return None


def _installed_commit() -> str | None:
    """The commit pip recorded when DMW was installed from a Git URL."""
    try:
        raw = importlib.metadata.distribution(DISTRIBUTION).read_text("direct_url.json")
    except importlib.metadata.PackageNotFoundError:
        return None
    source = json.loads(raw) if raw else None
    vcs = source.get("vcs_info") if isinstance(source, dict) else None
    commit = vcs.get("commit_id") if isinstance(vcs, dict) else None
    return commit if isinstance(commit, str) and _COMMIT.fullmatch(commit) else None


def _checkout_state() -> tuple[str | None, bool | None]:
    """Commit and uncommitted-change flag when DMW runs from a Git checkout."""
    root = Path(__file__).resolve().parents[3]
    if not (root / ".git").exists():
        return None, None

    def git(*arguments: str) -> str | None:
        try:
            done = subprocess.run(
                ("git", "-C", str(root), *arguments),
                capture_output=True,
                text=True,
                timeout=10,
                check=True,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        return done.stdout.strip()

    commit = git("rev-parse", "HEAD")
    if commit is None or not _COMMIT.fullmatch(commit):
        return None, None
    status = git("status", "--porcelain", "--untracked-files=no")
    return commit, None if status is None else bool(status)


@functools.cache
def observed_software_revision() -> SoftwareRevision:
    """Deployment override first, then the installed commit, then the checkout.

    A value that cannot be observed stays None; nothing is guessed.
    """
    configured = os.environ.get(REVISION_ENV, "").strip().lower()
    if _COMMIT.fullmatch(configured):
        return SoftwareRevision(version=_version(), revision=configured)
    installed = _installed_commit()
    if installed is not None:
        return SoftwareRevision(version=_version(), revision=installed, modified=False)
    commit, modified = _checkout_state()
    return SoftwareRevision(version=_version(), revision=commit, modified=modified)
