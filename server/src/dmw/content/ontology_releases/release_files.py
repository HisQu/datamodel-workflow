"""The files of an ontology release and where they go (V14). Pure.

The artefacts follow the OBO Foundry's release conventions as the Ontology Development Kit
builds them (`docs/components/ontology-releases.md`): **base**, the module's own axioms, byte
for byte the module (the file the server ships for DMW's own ontologies); **full**, base with
the OWL 2 RL closure of the checks written in as ordinary axioms; the **main** artefact is the
full one, as ODK's default `primary_release: full`, also in JSON-LD and RDF/XML so one IRI
can serve each syntax a client asks for. Beside them: the release's shapes, its competency
questions with their results, the gate's report, and the documentation pages.

Where each goes is the project's publication target, an artifact bound by the role
`publication_target` (`dmw-ontology-publication/1`): a repository, a base branch, the branch
the release is written to, and per artefact the paths, with `{version}` for the release's
version. Nothing about a target is in code.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Final

from pydantic import AfterValidator, Field, StringConstraints

from dmw.content.process.definition_values import DefinitionModel
from dmw.kernel.digests import sha256_hex

if TYPE_CHECKING:
    from collections.abc import Mapping

PUBLICATION_TARGET_SCHEMA: Final = "dmw-ontology-publication/1"
PUBLICATION_TARGET_ROLE: Final = "publication_target"
VERSION_PLACEHOLDER: Final = "{version}"

_PATH_PATTERN: Final = re.compile(r"^[A-Za-z0-9_.{}-]+(/[A-Za-z0-9_.{}-]+)*$")


def _repository_path(text: str) -> str:
    if not _PATH_PATTERN.match(text) or any(part in {".", ".."} for part in text.split("/")):
        message = "a path is relative, with '/' between its parts and no '.' or '..' part"
        raise ValueError(message)
    return text


RepositoryPath = Annotated[str, AfterValidator(_repository_path)]
"""A file's path in the target repository, with `{version}` where the version goes."""


class ReleaseArtefact(StrEnum):
    MAIN = "main"
    """The full artefact under the ontology's own name (ODK `primary_release: full`)."""
    MAIN_JSONLD = "main_jsonld"
    """The main artefact's graph in JSON-LD, for content negotiation."""
    MAIN_RDFXML = "main_rdfxml"
    """The main artefact's graph in RDF/XML, for content negotiation."""
    BASE = "base"
    FULL = "full"
    SHAPES = "shapes"
    QUESTIONS = "questions"
    QUESTION_PAGE = "question_page"
    REPORT = "report"
    DOCUMENTATION = "documentation"


class PublicationTarget(DefinitionModel):
    """The content of a `dmw-ontology-publication/1` artifact."""

    repository: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")]
    """`owner/name` on GitHub."""
    base_branch: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    branch: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    """The new branch the release is written to; `{version}` is replaced."""
    dry_run: bool
    """True: the publish step prepares the files and the pull request's text as its output
    and writes nothing."""
    files: dict[ReleaseArtefact, tuple[RepositoryPath, ...]] = Field(min_length=1)


@dataclass(frozen=True, slots=True)
class ReleaseFile:
    path: str
    artefact: ReleaseArtefact
    content: bytes

    @property
    def sha256(self) -> str:
        return sha256_hex(self.content)


def release_files(
    target: PublicationTarget, version: str, artefacts: Mapping[ReleaseArtefact, bytes]
) -> tuple[ReleaseFile, ...]:
    """Every path the target names, with its artefact's bytes, in path order. A target that
    names an artefact the release does not have, or one path twice, is refused."""
    files: dict[str, ReleaseFile] = {}
    for artefact, paths in target.files.items():
        content = artefacts.get(artefact)
        if content is None:
            message = f"The release has no {artefact.value} artefact for the target to publish."
            raise ValueError(message)
        for template in paths:
            path = template.replace(VERSION_PLACEHOLDER, version)
            if "{" in path or "}" in path or path in files:
                message = f"The target's path {template!r} is not one distinct file name."
                raise ValueError(message)
            files[path] = ReleaseFile(path=path, artefact=artefact, content=content)
    return tuple(files[path] for path in sorted(files))


def release_branch(target: PublicationTarget, version: str) -> str:
    branch = target.branch.replace(VERSION_PLACEHOLDER, version)
    if not re.fullmatch(r"[A-Za-z0-9._/-]+", branch) or ".." in branch:
        message = f"The target's branch {target.branch!r} is no valid branch name."
        raise ValueError(message)
    return branch
