"""What a reuser outside DMW needs beside an ontology release (F36; built provisionally, awaiting
acceptance). Pure.

A release of the DMW process ontology is useful outside DMW only with the rules DMW checks
process graphs by. So the release also writes, at the paths its publication target names:
each process question as a plain SPARQL file, each example graph of the ontology's project as
Turtle, an OASIS XML catalogue (the format Protégé and the OWL API read) that maps each import
IRI the release's own files answer to the file, and a README that lists the files and says how
to validate a process graph and ask the questions with common open tools. The process shapes
themselves are one file, the union `release_shapes.py` writes. Nothing here is a second
publisher: `release_files.py` lays every file out by the same target.

An import the release does not hold, such as PROV-O, is resolved from its IRI; the README names
each one.
"""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final
from xml.sax.saxutils import quoteattr

from dmw.content.ontology_releases.release_files import (
    MODULE_PLACEHOLDER,
    VERSION_PLACEHOLDER,
    ReleaseArtefact,
    ReleaseFile,
)
from dmw.content.rdf.terms import Iri

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from dmw.content.ontology_releases.release_files import PublicationTarget
    from dmw.content.ontology_releases.release_header import ReleaseHeader
    from dmw.content.ontology_releases.release_modules import ReleaseParts
    from dmw.kernel.checks import CompetencyQuestionCheck

_IMPORTS: Final = Iri("http://www.w3.org/2002/07/owl#imports")
_SLUG_CUT: Final = re.compile(r"[^a-z0-9]+")
_MAXIMUM_SLUG: Final = 60


@dataclass(frozen=True, slots=True)
class ReleaseExample:
    """One example graph of the ontology's project: a few-shot example's output."""

    name: str
    turtle: str


def query_files(questions: Sequence[CompetencyQuestionCheck]) -> dict[str, bytes]:
    """Each question with a query as a SPARQL file named by its words (`_named`), the
    question and its expected answer as comments above the query."""
    files: list[tuple[str, bytes]] = []
    for question in questions:
        if question.query is None:
            continue
        lines = [f"# {question.title}"]
        if question.expected is None:
            lines.append("# No expected answer: asked on demand, its result is not checked.")
        lines.append(f"# Read over the graph and the ontology with {question.inference.value}.")
        content = "\n".join(lines) + "\n\n" + question.query.strip() + "\n"
        files.append((question.title, content.encode()))
    return _named(files)


def example_files(examples: Sequence[ReleaseExample]) -> dict[str, bytes]:
    """Each example graph as Turtle, named by the example's name (`_named`)."""
    return _named([(example.name, example.turtle.encode()) for example in examples])


def _named(files: Sequence[tuple[str, bytes]]) -> dict[str, bytes]:
    """Each file by a name made from its words; files whose words give the same name keep
    it in the order of their words and content, the second and later with `-2`, `-3`, ..., so
    none is lost and the same files always get the same names."""
    named: dict[str, bytes] = {}
    for words, content in sorted(files):
        slug = _slug(words)
        name, number = slug, 1
        while name in named:
            number += 1
            name = f"{slug}-{number}"
        named[name] = content
    return named


def bundle_index_files(
    target: PublicationTarget,
    version: str,
    header: ReleaseHeader,
    parts: ReleaseParts,
    files: Sequence[ReleaseFile],
) -> tuple[ReleaseFile, ...]:
    """The catalogue and the README at the paths the target names for them, each written for
    the folder it is in; none where the target names none."""
    answered = _answered_iris(target, version, header, parts, files)
    imports = sorted(
        {
            t.object.value
            for triples in (parts.main, *(part.triples for part in parts.written_parts))
            for t in triples
            if t.predicate == _IMPORTS and isinstance(t.object, Iri)
        }
    )
    written: list[ReleaseFile] = []
    for path in _paths(target, ReleaseArtefact.CATALOGUE, version):
        content = _catalogue(path, answered)
        written.append(ReleaseFile(path=path, artefact=ReleaseArtefact.CATALOGUE, content=content))
    written_paths = {file.path for file in files}
    imported = _Imports(
        answered,
        imports,
        _paths(target, ReleaseArtefact.CATALOGUE, version),
        _preferred(target, ReleaseArtefact.MAIN, version, written_paths),
        _preferred(target, ReleaseArtefact.PROCESS_SHAPES, version, written_paths),
    )
    for path in _paths(target, ReleaseArtefact.README, version):
        content = _readme(path, header, files, imported)
        written.append(ReleaseFile(path=path, artefact=ReleaseArtefact.README, content=content))
    return tuple(written)


def _answered_iris(
    target: PublicationTarget,
    version: str,
    header: ReleaseHeader,
    parts: ReleaseParts,
    files: Sequence[ReleaseFile],
) -> dict[str, str]:
    """Each IRI of the release's own documents and their versions, with the Turtle file that
    holds it: the file of the target's first path with `{version}`, else of its first path."""
    written = {file.path for file in files}
    answered: dict[str, str] = {}
    main = _preferred(target, ReleaseArtefact.MAIN, version, written)
    if main is not None:
        answered |= {header.ontology_iri: main, header.version_iri: main}
    for part in parts.written_parts:
        path = _preferred(target, ReleaseArtefact.MODULE, version, written, part.name)
        if path is not None:
            answered |= {part.iri: path, part.version_iri: path}
    return answered


def _preferred(
    target: PublicationTarget,
    artefact: ReleaseArtefact,
    version: str,
    written: AbstractSet[str],
    module: str | None = None,
) -> str | None:
    """The path of `artefact` (of the part `module`) a reader should load: from the target's
    own templates, a versioned one first, so no path is guessed from its text."""
    templates = sorted(target.files.get(artefact, ()), key=lambda t: VERSION_PLACEHOLDER not in t)
    for template in templates:
        path = template.replace(VERSION_PLACEHOLDER, version)
        if module is not None:
            path = path.replace(MODULE_PLACEHOLDER, module)
        if path in written:
            return path
    return None


def _catalogue(path: str, answered: Mapping[str, str]) -> bytes:
    folder = posixpath.dirname(path)
    entries = [
        f"    <uri name={quoteattr(iri)} uri={quoteattr(_relative(target, folder))}/>"
        for iri, target in sorted(answered.items())
    ]
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
        '<catalog prefer="public" xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">\n'
        + "".join(f"{entry}\n" for entry in entries)
        + "</catalog>\n"
    ).encode()


@dataclass(frozen=True, slots=True)
class _Imports:
    answered: Mapping[str, str]
    """The release's own IRIs, each with the file that holds it."""
    imports: Sequence[str]
    """Every IRI the release's documents import."""
    catalogues: Sequence[str]
    """The catalogue's paths."""
    main: str | None
    """The ontology file a reader loads (`_preferred`)."""
    shapes: str | None
    """The process shapes file a reader loads."""


def _readme(
    path: str, header: ReleaseHeader, files: Sequence[ReleaseFile], imported: _Imports
) -> bytes:
    folder = posixpath.dirname(path)
    answered, imports, catalogues = imported.answered, imported.imports, imported.catalogues

    def listed(artefact: ReleaseArtefact) -> list[str]:
        return sorted(_relative(file.path, folder) for file in files if file.artefact is artefact)

    ontology = _relative(imported.main, folder) if imported.main else header.version_iri
    shapes = _relative(imported.shapes, folder) if imported.shapes else None
    queries, examples = listed(ReleaseArtefact.QUERY), listed(ReleaseArtefact.EXAMPLE)
    lines = [
        f"# {header.title} {header.version}: what you need to use it outside DMW",
        "",
        f"The ontology: `{ontology}`."
        + (f" The rules DMW checks a process graph by: `{shapes}`." if shapes else ""),
        "",
    ]
    if examples:
        lines += ["Example graphs:", ""]
        lines += [f"- `{example}`" for example in examples] + [""]
    if queries:
        lines += [
            "Questions you can ask of a process graph, one SPARQL query each; a comment above",
            "the query says whether DMW checks its answer:",
            "",
        ]
        lines += [f"- `{query}`" for query in queries] + [""]
    lines += ["## Imports", ""]
    for iri in imports:
        where = answered.get(iri)
        lines.append(
            f"- <{iri}>: "
            + (
                f"this release's `{_relative(where, folder)}` (the catalogue maps it)"
                if where is not None
                else "not in this release; read from its IRI"
            )
        )
    if not imports:
        lines.append("None.")
    for catalogue in catalogues:
        lines += [
            "",
            f"`{_relative(catalogue, folder)}` maps this release's own IRIs to its files, so an",
            "editor such as Protégé reads them offline.",
        ]
    lines += [
        "",
        "## Check a process graph",
        "",
        "DMW checks a process graph on its OWL 2 RL closure with the ontology. With pySHACL:",
        "",
        "```sh",
        "pip install pyshacl",
        f"pyshacl --shacl {shapes or '<shapes>'} --ont-graph {ontology} --inference owlrl "
        f"{examples[0] if examples else '<your-graph.ttl>'}",
        "```",
        "",
        "Each query reads the same closure: load the graph and the ontology, apply OWL 2 RL",
        "(for example with the owlrl package), then run the query.",
        "",
    ]
    return "\n".join(lines).encode()


def _paths(target: PublicationTarget, artefact: ReleaseArtefact, version: str) -> list[str]:
    return [path.replace(VERSION_PLACEHOLDER, version) for path in target.files.get(artefact, ())]


def _relative(path: str, folder: str) -> str:
    return posixpath.relpath(path, folder or ".")


def _slug(text: str) -> str:
    """A file name from words: lower case, a hyphen between words, at most 60 characters."""
    return _SLUG_CUT.sub("-", text.lower()).strip("-")[:_MAXIMUM_SLUG].rstrip("-") or "unnamed"
