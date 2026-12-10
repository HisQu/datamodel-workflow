"""An ontology module's release at one merged model version (V14; ADR-0037 D8, built
provisionally, awaiting acceptance).

The release is made of what the version already holds and what the checks already do: the
module without DMW's item header (base), its authored axioms in canonical form (main), and for
an ontology with modules its core and each module on top of it (`release_modules.py`), its
OWL 2 RL closure from module D's check engine (full), the project's shapes and competency
questions, the gate's report (the version's own checks, reasoning first, F72), and the
documentation page a tool step rendered. A version whose checks did not pass is never released.
Beside them, what a reuser outside DMW needs (F36, `release_bundle.py`): the process shapes and
questions of the project and its libraries, the project's example graphs, a catalogue and a
README. The pure parts are in `dmw.content.ontology_releases`.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, final

from pydantic import ValidationError

from dmw.content.domain.project_items import ProcessItemVersion, RdfItemVersion
from dmw.content.ontology_releases.release_bundle import (
    ReleaseExample,
    bundle_index_files,
    example_files,
    query_files,
)
from dmw.content.ontology_releases.release_documents import (
    ReleaseRecord,
    pull_request_text,
    questions_json,
    questions_page,
    release_report,
)
from dmw.content.ontology_releases.release_files import (
    PUBLICATION_TARGET_SCHEMA,
    PublicationTarget,
    ReleaseArtefact,
    ReleaseFile,
    release_branch,
    release_files,
)
from dmw.content.ontology_releases.release_header import ReleaseHeader, release_header
from dmw.content.ontology_releases.release_modules import ReleaseParts, release_parts
from dmw.content.ontology_releases.release_shapes import ReleaseShapes, release_shapes
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.project.check_requests import checks_for
from dmw.content.project.few_shot_example_files import parse_few_shot_example
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.project_repository import list_item_files
from dmw.content.project.rdf_item_files import rdf_item_body
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.rdf.ports import RdfSerialisation
from dmw.content.rdf.turtle_writer import turtle_text
from dmw.content.services.change_sets.check_runs import library_checks
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.project_libraries import library_closure
from dmw.content.services.project.upstream_pins import require_shareable_items
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.checks import CheckStatus, RdfGraphSource
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.project.check_requests import GraphChecks
    from dmw.content.rdf.terms import RdfTriple
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.item_resolution import ItemResolution
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.kernel.checks import CheckReport, MaterialisedGraph
    from dmw.kernel.refs import CollectionVersionRef, VersionRef

_MAXIMUM_TRIPLES: Final = 2_000_000


@dataclass(frozen=True, slots=True)
class PreparedRelease:
    """Everything a publication needs: the files at their paths and the pull request's text."""

    header: ReleaseHeader
    gate: CheckReport
    target: PublicationTarget
    branch: str
    files: tuple[ReleaseFile, ...]
    title: str
    body: str


@final
class OntologyReleaseService:
    __slots__ = ("_change_sets", "_content", "_context", "_items")

    def __init__(
        self,
        context: ContentContext,
        project_content: ProjectContentService,
        project_change_sets: ProjectChangeSetService,
        items: ItemResolution,
    ) -> None:
        self._context = context
        self._content = project_content
        self._change_sets = project_change_sets
        self._items = items

    async def prepare(
        self,
        *,
        version: CollectionVersionRef,
        module: VersionRef,
        target: VersionRef,
        documentation: bytes,
        record: ReleaseRecord,
    ) -> PreparedRelease:
        """The release of `module` at `version`, laid out by `target`;
        `ONTOLOGY_RELEASE_CHECKS_FAILED` if the version's checks did not pass. `module` must be
        the module version `version` holds, so the gate checked exactly what is released. A
        module pinned under a licence that forbids sharing derivatives is released only as
        imported (`require_shareable_items`)."""
        held = await self._items.find_item(version, module.item_id)
        if held != module:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"The module version {module} is not the one model version {version} holds "
                f"({held}); a release is made at the model version that holds it.",
                details={"field": "module", "held": str(held)},
            )
        publication = await self._target(target)
        if publication.module is not None and ItemId.parse(publication.module) != module.item_id:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"The publication target lays out module {publication.module}, not the released "
                f"module {module.item_id}; bind the target of the module you release.",
                details={"field": "publication_target"},
            )
        await in_worker_thread(
            lambda: require_shareable_items(self._context, version, (module.item_id,))
        )
        base = await self._module_turtle(held)
        header, parts, prefixes = await in_worker_thread(lambda: _parts(base))
        gate = (await self._change_sets.model_version_checks(version)).model
        if gate.status is not CheckStatus.PASSED:
            raise DmwError(
                ErrorCode.ONTOLOGY_RELEASE_CHECKS_FAILED,
                f"The checks of model version {version} did not pass ({gate.status.value}), "
                "so it cannot be released.",
                details={"status": gate.status.value},
            )
        # Canonical, so a release made again (a dry run, a publish after a stop) has the same
        # bytes: the engine's blank node labels differ from run to run.
        main = await in_worker_thread(lambda: _serialised(parts.main, prefixes))
        materialised = await self._context.check_engine.materialise(
            RdfGraphSource(name=str(module), turtle=base)
        )
        full_graph = await in_worker_thread(
            lambda: _canonical(materialised.turtle, materialised.inferred_triple_count)
        )
        full = replace(materialised, turtle=full_graph.turtle)
        written = await in_worker_thread(
            lambda: {
                released.name: _serialised(released.triples, prefixes).artefacts(
                    ReleaseArtefact.MODULE,
                    ReleaseArtefact.MODULE_JSONLD,
                    ReleaseArtefact.MODULE_RDFXML,
                )
                for released in parts.written_parts
            }
        )
        named = await in_worker_thread(lambda: self._named(version))
        artefacts = await in_worker_thread(
            lambda: self._artefacts(
                version=version,
                header=header,
                base=base,
                main=main,
                full=full,
                full_graph=full_graph,
                gate=gate,
                documentation=documentation,
                record=record,
            )
        )
        try:
            files = release_files(publication, header.version, artefacts, written, named)
            index = bundle_index_files(publication, header.version, header, parts, files)
            files = tuple(sorted((*files, *index), key=lambda file: file.path))
            branch = release_branch(publication, header.version)
        except ValueError as error:
            raise DmwError(
                ErrorCode.INVALID_VALUE, str(error), details={"field": "publication_target"}
            ) from error
        title, body = pull_request_text(header, files, gate, record)
        return PreparedRelease(
            header=header,
            gate=gate,
            target=publication,
            branch=branch,
            files=files,
            title=title,
            body=body,
        )

    def _artefacts(  # noqa: PLR0913 - the parts the artefacts are made of
        self,
        *,
        version: CollectionVersionRef,
        header: ReleaseHeader,
        base: bytes,
        main: _Graph,
        full: MaterialisedGraph,
        full_graph: _Graph,
        gate: CheckReport,
        documentation: bytes,
        record: ReleaseRecord,
    ) -> dict[ReleaseArtefact, bytes]:
        checks = checks_for(
            self._context.open_store(version.collection_id), version.commit, CheckedGraph.MODEL
        )
        artefacts = {
            **main.artefacts(
                ReleaseArtefact.MAIN, ReleaseArtefact.MAIN_JSONLD, ReleaseArtefact.MAIN_RDFXML
            ),
            ReleaseArtefact.BASE: base,
            ReleaseArtefact.FULL: full_graph.turtle,
            ReleaseArtefact.QUESTIONS: questions_json(
                header, checks.competency_question_checks, gate
            ),
            ReleaseArtefact.QUESTION_PAGE: questions_page(
                header, checks.competency_question_checks, gate
            ),
            ReleaseArtefact.REPORT: release_report(header, gate, full, record),
            ReleaseArtefact.DOCUMENTATION: documentation,
        }
        shapes = release_shapes(
            [
                ReleaseShapes(
                    name=check.title or check.check_id,
                    reference=check.check_id,
                    turtle=check.shapes.turtle,
                )
                for check in checks.shapes_checks
            ],
            OxigraphRdfSyntax(),
            maximum_triples=_MAXIMUM_TRIPLES,
        )
        if shapes is not None:
            artefacts[ReleaseArtefact.SHAPES] = shapes
        process_shapes = release_shapes(
            [
                ReleaseShapes(
                    name=check.title or check.check_id,
                    reference=check.check_id,
                    turtle=check.shapes.turtle,
                )
                for check in self._process_checks(version).shapes_checks
            ],
            OxigraphRdfSyntax(),
            maximum_triples=_MAXIMUM_TRIPLES,
        )
        if process_shapes is not None:
            artefacts[ReleaseArtefact.PROCESS_SHAPES] = process_shapes
        return artefacts

    def _process_checks(self, version: CollectionVersionRef) -> GraphChecks:
        """The process shapes and questions of the version and its pinned libraries, as the
        version's process check runs them."""
        store = self._context.open_store(version.collection_id)
        return checks_for(store, version.commit, CheckedGraph.PROCESS) + library_checks(
            self._context, library_closure(self._context, version), CheckedGraph.PROCESS
        )

    def _named(self, version: CollectionVersionRef) -> dict[ReleaseArtefact, dict[str, bytes]]:
        """The process questions as SPARQL files and the version's example graphs, each by
        its name; an example that shows expected violations is test data and stays out."""
        store = self._context.open_store(version.collection_id)
        examples = [
            parse_few_shot_example(required_blob(store, item_file.file.blob)).content
            for item_file in list_item_files(store, version.commit)
            if item_file.location.kind is ProjectItemKind.FEW_SHOT_EXAMPLE
        ]
        return {
            ReleaseArtefact.QUERY: query_files(
                self._process_checks(version).competency_question_checks
            ),
            ReleaseArtefact.EXAMPLE: example_files(
                [
                    ReleaseExample(name=example.name, turtle=example.output_turtle)
                    for example in examples
                    if example.expected_violations is None
                ]
            ),
        }

    async def _module_turtle(self, module: VersionRef) -> bytes:
        opened = await self._content.open_item(module)
        if (
            not isinstance(opened, RdfItemVersion)
            or opened.kind is not ProjectItemKind.ONTOLOGY_MODULE
        ):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A release publishes an ontology module.",
                details={"field": "module"},
            )
        return rdf_item_body(opened.turtle.encode("utf-8"))

    async def _target(self, target: VersionRef) -> PublicationTarget:
        opened = await self._content.open_item(target)
        content = opened.content if isinstance(opened, ProcessItemVersion) else None
        if (
            not isinstance(content, ArtifactContent)
            or content.schema_name != PUBLICATION_TARGET_SCHEMA
        ):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"The publication target is an artifact of schema {PUBLICATION_TARGET_SCHEMA}.",
                details={"field": "publication_target"},
            )
        try:
            return PublicationTarget.model_validate(content.content)
        except ValidationError as error:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"The publication target is not a valid {PUBLICATION_TARGET_SCHEMA}.",
                details={"field": "publication_target", "problems": str(error)[:2000]},
            ) from error


@dataclass(frozen=True, slots=True)
class _Graph:
    """One graph in each syntax the release writes it in, all from one canonical graph."""

    turtle: bytes
    json_ld: bytes
    rdf_xml: bytes

    def artefacts(
        self, turtle: ReleaseArtefact, json_ld: ReleaseArtefact, rdf_xml: ReleaseArtefact
    ) -> dict[ReleaseArtefact, bytes]:
        return {turtle: self.turtle, json_ld: self.json_ld, rdf_xml: self.rdf_xml}


def _canonical(turtle: bytes, triple_count: int) -> _Graph:
    """The engine's closure as `_serialised`; module D bounded it, its count bounds the parse."""
    parsed = OxigraphRdfSyntax().parse_turtle(turtle, maximum_triples=triple_count)
    return _serialised(parsed.triples, parsed.prefixes)


def _serialised(triples: Sequence[RdfTriple], prefixes: Mapping[str, str]) -> _Graph:
    """The graph in module B's canonical Turtle (content D-9), and the same canonical triples
    in sorted order as JSON-LD and RDF/XML."""
    syntax = OxigraphRdfSyntax()
    graph = canonical_graph(triples, syntax)
    ordered = graph.sorted_triples()
    return _Graph(
        turtle=turtle_text(graph, header_lines=(), prefixes=prefixes).encode("utf-8"),
        json_ld=syntax.serialise(ordered, RdfSerialisation.JSON_LD, prefixes=prefixes),
        rdf_xml=syntax.serialise(ordered, RdfSerialisation.RDF_XML, prefixes=prefixes),
    )


def _parts(base: bytes) -> tuple[ReleaseHeader, ReleaseParts, Mapping[str, str]]:
    parsed = OxigraphRdfSyntax().parse_turtle(base, maximum_triples=_MAXIMUM_TRIPLES)
    header = release_header(parsed.triples)
    return header, release_parts(parsed.triples, header), parsed.prefixes
