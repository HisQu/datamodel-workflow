"""Adopting an Agent Skills folder from an upstream repository as a pinned skill (M6, built
provisionally 2026-12-07, awaiting Johannes; the pins are `upstream_modules.py`'s).

Adopting a folder at one commit makes one skill item from `SKILL.md` (`skill_from_file`)
and one Markdown artifact per file under `references/`, which the skill bundles under that
path by item ID: the Run's content version fixes their versions, the pins the commit. Every
file gets a pin, so the import that follows the project's other pins proposes the next
upstream change to any of them. A folder with anything else is refused by name, so nothing
the skill relies on is dropped unseen. Pure: reading and storing are the callers'.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, NoReturn

from dmw.content.domain.item_values import fitted_name
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.skills import MAXIMUM_SKILL_FILES, SkillContent
from dmw.content.term_alignment.upstream_imports import pins_of, source_text
from dmw.content.term_alignment.upstream_items import skill_from_file
from dmw.content.term_alignment.upstream_modules import (
    MAXIMUM_UPSTREAM_MODULES,
    UpstreamModule,
    UpstreamModules,
    is_commit,
    require_admissible_pins,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms import jcs_text
from dmw.kernel.remote_addresses import remote_identity, shown_remote

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from pydantic import JsonValue

    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.term_alignment.upstream_imports import RequestedVersion

SKILL_FILE: Final = "SKILL.md"
REFERENCES: Final = "references/"
_FOLDER: Final = re.compile(r"[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+){0,9}")


@dataclass(frozen=True, slots=True)
class AdoptedSkill:
    skill_id: str
    skill: SkillContent
    references: tuple[tuple[str, ArtifactContent], ...]
    """Each reference's new item ID and artifact, in path order."""
    pins: UpstreamModules
    """The project's pins and one more for every adopted file."""


def skill_folder(text: str) -> str:
    """The folder a person names, without outer `/`; empty for the repository's top."""
    folder = text.strip().strip("/")
    if folder and (_FOLDER.fullmatch(folder) is None or ".." in folder.split("/")):
        _refuse("A skill folder is a plain path in the repository, such as skills/my-skill.")
    return folder


def adoption_key(version: RequestedVersion, folder: str, commit: str) -> str:
    """One change set per repository, folder and commit, for whoever asks."""
    identity: JsonValue = {"repository": remote_identity(version.repository), "folder": folder}
    digest = hashlib.sha256(jcs_text(identity).encode()).hexdigest()
    return f"upstream-skill:{digest}:{commit}"


def adopted_skill(  # noqa: PLR0913 - one adoption, by keyword
    pins: UpstreamModules,
    *,
    version: RequestedVersion,
    folder: str,
    commit: str,
    files: Mapping[str, bytes],
    new_item_id: Callable[[], str],
    item_sha256: Callable[[str, AnyItemContent], str],
) -> AdoptedSkill:
    """The skill, its references and the pins after reading `files`, every file under
    `folder` at `commit` by repository path; `item_sha256` hashes a new item's stored file.
    `INVALID_VALUE` naming the cause (`_problem`)."""
    prefix = f"{folder}/" if folder else ""
    relative = {path.removeprefix("/").removeprefix(prefix): raw for path, raw in files.items()}
    follows = None if is_commit(version.ref) else version.ref
    problem = _problem(pins, version, prefix=prefix, commit=commit, paths=relative, follows=follows)
    if problem is not None:
        _refuse(problem)
    texts = {path: source_text(raw, f"{prefix}{path}") for path, raw in relative.items()}
    others = sorted(path for path in texts if path != SKILL_FILE)
    ids = {path: new_item_id() for path in (SKILL_FILE, *others)}
    bundled: list[JsonValue] = [{"path": path, "artifact": {"item": ids[path]}} for path in others]
    kept: dict[str, JsonValue] = {"kind": "skill", "files": bundled}
    skill = skill_from_file(ids[SKILL_FILE], kept, texts[SKILL_FILE])
    source = shown_remote(version.repository)
    references = tuple(
        (
            ids[path],
            ArtifactContent.model_validate(
                {
                    "kind": "artifact",
                    "name": fitted_name(f"{skill.name}: {path.removeprefix(REFERENCES)}"),
                    "description": f"{path} of the skill {skill.name}, from {source}.",
                    "media_type": "text/markdown",
                    "schema": "markdown",
                    "derived_from": [],
                    "content": texts[path],
                }
            ),
        )
        for path in others
    )
    contents: dict[str, AnyItemContent] = {ids[SKILL_FILE]: skill, **dict(references)}
    added = tuple(
        UpstreamModule(
            module=ids[path],
            repository=version.repository,
            commit=commit,
            path=f"{prefix}{path}",
            sha256=hashlib.sha256(texts[path].encode()).hexdigest(),
            item_sha256=item_sha256(ids[path], contents[ids[path]]),
            ref=follows,
        )
        for path in ids
    )
    adopted = pins.model_copy(update={"modules": (*pins.modules, *added)})
    require_admissible_pins(adopted)
    return AdoptedSkill(skill_id=ids[SKILL_FILE], skill=skill, references=references, pins=adopted)


def _problem(  # noqa: PLR0913 - one adoption's facts
    pins: UpstreamModules,
    version: RequestedVersion,
    *,
    prefix: str,
    commit: str,
    paths: Mapping[str, bytes],
    follows: str | None,
) -> str | None:
    """Why the folder can't be adopted, the first cause in this order: no `SKILL.md`, a file
    DMW does not take, too many files, a file the repository's pins follow already, or a
    branch or tag beside the one they follow (the next import would not know which to read)."""
    source = shown_remote(version.repository)
    others = [path for path in sorted(paths) if path != SKILL_FILE]
    refused = [path for path in others if not path.startswith(REFERENCES) or path[-3:] != ".md"]
    held = pins_of(pins, version.repository)
    followed = sorted({pin.path for pin in held} & {f"{prefix}{path}" for path in paths})
    refs = {pin.ref for pin in held if pin.ref}
    causes = (
        (SKILL_FILE not in paths, f"{source} holds no {prefix}{SKILL_FILE} at {commit[:8]}."),
        (
            bool(refused),
            f"DMW takes only {SKILL_FILE} and Markdown files under {REFERENCES} from a skill "
            f"folder; {prefix} also holds {', '.join(refused[:5])}.",
        ),
        (
            len(others) > MAXIMUM_SKILL_FILES
            or len(pins.modules) + len(paths) > MAXIMUM_UPSTREAM_MODULES,
            f"A skill bundles at most {MAXIMUM_SKILL_FILES} files and the pins hold at most "
            f"{MAXIMUM_UPSTREAM_MODULES}; {prefix} holds more.",
        ),
        (
            bool(followed),
            f"The pins follow {', '.join(followed[:5])} already: import a newer version of "
            "them instead.",
        ),
        (
            follows is not None and bool(refs) and refs != {follows},
            f"The pins of {source} follow {', '.join(sorted(refs))}: adopt the skill from that "
            "branch or tag, or from a commit.",
        ),
    )
    return next((message for failed, message in causes if failed), None)


def _refuse(message: str) -> NoReturn:
    raise DmwError(ErrorCode.INVALID_VALUE, message, details={"field": "folder"})
