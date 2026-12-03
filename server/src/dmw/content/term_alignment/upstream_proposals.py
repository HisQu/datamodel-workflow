"""A reviewed change to pinned modules, proposed back to their upstream repository as a draft
pull request (M6, the ontology loop; Johannes, 3 Dec: "Draft PR now"; built provisionally
2026-12-03, awaiting Johannes). Pure: what the proposal holds and its text.

The proposal is cut from the one commit the modules were imported from, so it carries only
the reviewed change; a target file that changed on the followed branch since then is named
as moved, and Git shows the conflict in the pull request, never an overwrite.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final
from urllib.parse import urlsplit

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.remote_addresses import GITHUB_HOST, github_repository, shown_remote

if TYPE_CHECKING:
    from collections.abc import Sequence

BRANCH_PREFIX: Final = "dmw/change-set-"


@dataclass(frozen=True, slots=True)
class ProposedFile:
    path: str
    content: bytes
    rewritten: bool
    """True: the whole file is rewritten in canonical Turtle (`PatchedSource.rewritten`)."""
    moved: bool
    """True: the followed branch changed this file since the imported commit."""


@dataclass(frozen=True, slots=True)
class ProposedQuestion:
    """A competency question the reviewed change set holds, as written."""

    identifier: str
    """The upstream ID it was imported with (CQ Manager), else its DMW item ID."""
    question: str


@dataclass(frozen=True, slots=True)
class ProposalRecord:
    """What a reader needs to find the proposal's Run and change set in DMW."""

    thread_id: str
    change_set_id: str
    change_set_title: str


@dataclass(frozen=True, slots=True)
class PreparedUpstreamChange:
    repository: str
    """As the pins name it."""
    base_branch: str
    base_commit: str
    """The commit the modules were imported from: the branch is cut from it."""
    branch: str
    files: tuple[ProposedFile, ...]
    title: str
    body: str

    @property
    def moved_paths(self) -> tuple[str, ...]:
        return tuple(file.path for file in self.files if file.moved)


def github_name(repository: str) -> str:
    """`owner/name` of a GitHub repository address, for module A's GitHub App;
    `INVALID_VALUE` for any other address: DMW opens pull requests on GitHub only."""
    parts = urlsplit(repository)
    named = github_repository(parts.path) if parts.hostname == GITHUB_HOST else None
    if named is None:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"{shown_remote(repository)} is not a GitHub repository; DMW opens pull requests on "
            "GitHub only.",
            details={"rule": "github_repository"},
        )
    return "/".join(named)


def proposal_branch(change_set_id: str) -> str:
    return f"{BRANCH_PREFIX}{change_set_id}"


def proposal_text(
    record: ProposalRecord,
    *,
    base_branch: str,
    base_commit: str,
    files: Sequence[ProposedFile],
    questions: Sequence[ProposedQuestion],
) -> tuple[str, str]:
    """The pull request's title and description."""
    rows = [
        f"| `{file.path}` | "
        + ("whole file rewritten in canonical Turtle" if file.rewritten else "changed statements")
        + (" | **moved since import**" if file.moved else " | ")
        + " |"
        for file in files
    ]
    asked = [f"- **{q.identifier}**: {q.question}" for q in questions] or [
        "- The change set holds no competency question."
    ]
    moved = [file.path for file in files if file.moved]
    lines = [
        f"A change reviewed in DMW: change set {record.change_set_title!r} "
        f"(`{record.change_set_id}`), made in DMW's Thread `{record.thread_id}`.",
        "",
        f"It is cut from `{base_commit[:12]}`, the commit of `{base_branch}` the modules were "
        "imported from, so this pull request shows only the reviewed change.",
        "",
        "## Competency questions",
        "",
        *asked,
        "",
        "## Files",
        "",
        "| Path | Change | Base |",
        "| --- | --- | --- |",
        *rows,
    ]
    if any(file.rewritten for file in files):
        lines += [
            "",
            "A file marked as rewritten could not keep its own layout: DMW could not place the "
            "change in its statements, so the file holds the whole module in canonical Turtle.",
        ]
    if moved:
        lines += [
            "",
            f"`{base_branch}` changed {', '.join(f'`{path}`' for path in moved)} since the "
            "import: resolve any conflict here, or import the new version in DMW and propose "
            "the change again.",
        ]
    lines += ["", "Opened as a draft by DMW's GitHub App. Nothing is merged by DMW."]
    return f"DMW: {record.change_set_title}", "\n".join(lines) + "\n"
