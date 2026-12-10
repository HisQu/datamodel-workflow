"""The files of an ontology release and where they go (V14). Pure.

The artefacts follow the OBO Foundry's release conventions as the Ontology Development Kit
builds them (`docs/components/ontology-releases.md`): **base**, byte for byte the module as the
project holds it (the file the server ships for DMW's own ontologies); the **main** artefact,
the same authored axioms in canonical form (ODK's `primary_release: base`; package
ontology-modules, built provisionally, awaiting acceptance), also in JSON-LD and RDF/XML so one
IRI can serve each syntax a client asks for; **full**, base with the OWL 2 RL closure of the
checks written in as ordinary axioms; and for an ontology with modules, its core and each
module (`release_modules.py`) in the same three syntaxes, at paths with `{module}` for the
part's name. Beside
them: the release's shapes, its competency questions with their results, the gate's report,
and the documentation pages. For a reuser outside DMW the release also writes a bundle
(`release_bundle.py`, F36): the process shapes the ontology's own project and its libraries
check process graphs with, each process question as a plain SPARQL file and each example
graph as Turtle, at paths with `{name}`, an XML catalogue that resolves the release's own
imports to its files, and a README that says how to validate with them.

Where each goes is the project's publication target, an artifact bound by the role
`publication_target` (`dmw-ontology-publication/1`): a repository, a base branch, the branch
the release is written to, and per artefact the paths, with `{version}` for the release's
version. A target may name the one module it lays out (`module`); a project that releases
several modules holds a target for each. Nothing about a target is in code.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Final

from pydantic import AfterValidator, Field, StringConstraints

from dmw.content.process.definition_values import DefinitionModel
from dmw.kernel.digests import sha256_hex
from dmw.kernel.reference_texts import ItemIdText

if TYPE_CHECKING:
    from collections.abc import Mapping

PUBLICATION_TARGET_SCHEMA: Final = "dmw-ontology-publication/1"
PUBLICATION_TARGET_ROLE: Final = "publication_target"
VERSION_PLACEHOLDER: Final = "{version}"
MODULE_PLACEHOLDER: Final = "{module}"
NAME_PLACEHOLDER: Final = "{name}"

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
    """The authored axioms under the ontology's own name (ODK `primary_release: base`)."""
    MAIN_JSONLD = "main_jsonld"
    """The main artefact's graph in JSON-LD, for content negotiation."""
    MAIN_RDFXML = "main_rdfxml"
    """The main artefact's graph in RDF/XML, for content negotiation."""
    BASE = "base"
    """The module as the project holds it."""
    FULL = "full"
    """Base with its OWL 2 RL closure."""
    MODULE = "module"
    """For an ontology with modules: its core and each module, at paths with `{module}`."""
    MODULE_JSONLD = "module_jsonld"
    MODULE_RDFXML = "module_rdfxml"
    SHAPES = "shapes"
    QUESTIONS = "questions"
    QUESTION_PAGE = "question_page"
    REPORT = "report"
    DOCUMENTATION = "documentation"
    PROCESS_SHAPES = "process_shapes"
    """The union of the process shapes of the ontology's project and its libraries: what DMW
    checks a process graph with, closure first (F36)."""
    QUERY = "query"
    """Each process question as a plain SPARQL file, at paths with `{name}`."""
    EXAMPLE = "example"
    """Each example graph of the ontology's project as Turtle, at paths with `{name}`."""
    CATALOGUE = "catalogue"
    """An OASIS XML catalogue mapping the release's import IRIs to its files."""
    README = "readme"
    """What the bundle holds and how to validate a process graph with it."""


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
    module: ItemIdText | None = None
    """The ontology module this target lays out, by item ID: its paths name that module's
    files, so a release of another module is refused. A project that releases several modules
    holds a target for each and binds the one it releases."""


@dataclass(frozen=True, slots=True)
class ReleaseFile:
    path: str
    artefact: ReleaseArtefact
    content: bytes

    @property
    def sha256(self) -> str:
        return sha256_hex(self.content)


def release_files(
    target: PublicationTarget,
    version: str,
    artefacts: Mapping[ReleaseArtefact, bytes],
    parts: Mapping[str, Mapping[ReleaseArtefact, bytes]],
    named: Mapping[ReleaseArtefact, Mapping[str, bytes]] | None = None,
) -> tuple[ReleaseFile, ...]:
    """Every path the target names, with its artefact's bytes, in path order; a module
        artefact's paths once for each of `parts` (the core and each module) by name, so none for an
        ontology without modules; a query's or example's once for each of `named`'s by its name; the
    catalogue and the README not here (`INDEX_ARTEFACTS`), as they are written about these,
    but their paths are claimed here too. A
        target that names an artefact the release does not have, one path twice, or no `module`
        path for a release with parts, is refused: a part is never left out unseen."""
    if parts and ReleaseArtefact.MODULE not in target.files:
        listed = ", ".join(sorted(parts))
        message = f"The release has parts ({listed}); the target names no module paths."
        raise ValueError(message)
    files: dict[str, ReleaseFile] = {}
    taken: set[str] = set()
    for artefact, paths in target.files.items():
        if artefact in INDEX_ARTEFACTS:
            for template in paths:
                _take(taken, template, template.replace(VERSION_PLACEHOLDER, version))
            continue
        for name, content in _contents(artefact, artefacts, parts, named or {}):
            for template in paths:
                path = template.replace(VERSION_PLACEHOLDER, version)
                if name is not None:
                    path = path.replace(_PLACEHOLDERS.get(artefact, MODULE_PLACEHOLDER), name)
                _take(taken, template, path)
                files[path] = ReleaseFile(path=path, artefact=artefact, content=content)
    return tuple(files[path] for path in sorted(files))


def _take(taken: set[str], template: str, path: str) -> None:
    """Claim `path` for one file; an index file's path too, though it is written later."""
    if "{" in path or "}" in path or path in taken:
        message = f"The target's path {template!r} is not one distinct file name."
        raise ValueError(message)
    taken.add(path)


_MODULE_ARTEFACTS: Final = frozenset(
    {ReleaseArtefact.MODULE, ReleaseArtefact.MODULE_JSONLD, ReleaseArtefact.MODULE_RDFXML}
)
INDEX_ARTEFACTS: Final = frozenset({ReleaseArtefact.CATALOGUE, ReleaseArtefact.README})
"""Written from the other files' paths, by `release_bundle.bundle_index_files`."""
_PLACEHOLDERS: Final = {
    ReleaseArtefact.QUERY: NAME_PLACEHOLDER,
    ReleaseArtefact.EXAMPLE: NAME_PLACEHOLDER,
}
"""The artefacts written once per name, other than the module parts, by their placeholder."""


def _contents(
    artefact: ReleaseArtefact,
    artefacts: Mapping[ReleaseArtefact, bytes],
    parts: Mapping[str, Mapping[ReleaseArtefact, bytes]],
    named: Mapping[ReleaseArtefact, Mapping[str, bytes]],
) -> list[tuple[str | None, bytes]]:
    if artefact in _MODULE_ARTEFACTS:
        return [(name, written[artefact]) for name, written in sorted(parts.items())]
    if artefact in _PLACEHOLDERS:
        return sorted(named.get(artefact, {}).items())
    content = artefacts.get(artefact)
    if content is None:
        message = f"The release has no {artefact.value} artefact for the target to publish."
        raise ValueError(message)
    return [(None, content)]


def release_branch(target: PublicationTarget, version: str) -> str:
    branch = target.branch.replace(VERSION_PLACEHOLDER, version)
    if not re.fullmatch(r"[A-Za-z0-9._/-]+", branch) or ".." in branch:
        message = f"The target's branch {target.branch!r} is no valid branch name."
        raise ValueError(message)
    return branch
