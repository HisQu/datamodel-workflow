"""Spec (terms-publication, the orchestrator's brief of 9 Dec 2026; V14, OR-3, OR-6): the DMW
terms vocabulary (`dmwt:`) is released as the process ontology is, by the same release and
from the project "DMW process ontology" as seeded. Its own publication target puts the
vocabulary at `public/dmw/terms` beside the process ontology, so a reader who resolves a
`dmwt:` IRI gets a document that holds the term. A target lays out one module: releasing
another module with it is refused. The release follows the release commit (W-12): the
version loses its pre-release suffix and gains its version IRI."""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from rdflib import Graph, URIRef
from rdflib.compare import isomorphic

from dmw.content.public.process import WorkflowContent
from dmw.content.public.project import (
    CreateItem,
    OntologyModuleContent,
    ReleaseRecord,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.released_ontologies import released_ontology
from dmw.seeding import read_process_seed
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import PreparedRelease
    from dmw.kernel.refs import CollectionVersionRef, VersionRef

SEED: Final = Path(__file__).resolve().parents[3] / "seed" / "dmw-process-ontology"
PROCESS_DRAFT: Final = ItemId.parse("01a1812f-c444-7725-a8a7-438cab785b4b")
TERMS_DRAFT: Final = ItemId.parse("01a1812f-c444-7725-a8a7-438d52a62dd8")
TERMS_TARGET: Final = ItemId.parse("01a2588c-96a8-7556-8ef6-4c623905009e")
TERMS: Final = "https://w3id.org/hisqu/dmw/terms"
AUTHOR: Final = UserId.generate()
RECORD: Final = ReleaseRecord(thread_id="fictional-thread", model_version="fictional@version")


SHIPPED: Final = released_ontology("dmw-terms").version
"""The version the shipped file names: a development version between releases (W-12)."""
VERSION: Final = SHIPPED.split("-", 1)[0]
"""The release it becomes."""


def _release_commit(turtle: str) -> str:
    """What the release commit does to the vocabulary's header (W-12): it names the release
    by its version and gives it its version IRI. Nothing else changes; a file that is
    already a release is released as it is."""
    if SHIPPED == VERSION:
        return turtle
    dev_line = f'owl:versionInfo "{SHIPPED}" ;'
    assert turtle.count(dev_line) == 1
    return turtle.replace(
        dev_line, f'owl:versionIRI <{TERMS}/{VERSION}> ;\n    owl:versionInfo "{VERSION}" ;'
    )


async def _seeded_project(content: ContentModule) -> CollectionVersionRef:
    """The project as its seed loads it, after the vocabulary's release commit. Its Workflow
    stays out: it runs steps of the DMW library, which this project without a library pin
    cannot resolve, and a release reads none of it."""
    edits = []
    for item in read_process_seed(SEED).items:
        file_content = item.file.content
        if isinstance(file_content, WorkflowContent):
            continue
        if item.file.item_id == TERMS_DRAFT:
            assert isinstance(file_content, OntologyModuleContent)
            file_content = file_content.model_copy(
                update={"turtle": _release_commit(file_content.turtle)}
            )
        edits.append(CreateItem(file_content, item_id=item.file.item_id))
    project = ProjectId.generate()
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="The DMW process ontology project, the terms ready for release",
        edits=edits,
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Seed."
    )
    return await content.project_content.latest_version(project)


async def _held(
    content: ContentModule, version: CollectionVersionRef, item_id: ItemId
) -> VersionRef:
    listing = await content.project_content.list_items(version, offset=0, limit=100)
    return next(item.reference for item in listing.items if item.reference.item_id == item_id)


async def _release(
    content: ContentModule, version: CollectionVersionRef, module: ItemId
) -> PreparedRelease:
    return await content.ontology_releases.prepare(
        version=version,
        module=await _held(content, version, module),
        target=await _held(content, version, TERMS_TARGET),
        documentation=b"<html>DMW terms</html>",
        record=RECORD,
    )


def _graph(data: bytes, syntax: str) -> Graph:
    with warnings.catch_warnings():
        # rdflib's own JSON-LD parser, not the release's files.
        warnings.filterwarnings("ignore", "ConjunctiveGraph is deprecated", DeprecationWarning)
        return Graph().parse(data=data, format=syntax)


@pytest.mark.asyncio
async def test_a_dry_run_release_puts_the_terms_at_public_dmw_terms(
    content_module: ContentModule,
) -> None:
    version = await _seeded_project(content_module)

    release = await _release(content_module, version, TERMS_DRAFT)
    files = {file.path: file.content for file in release.files}

    assert release.target.dry_run
    assert release.header.version_iri == f"{TERMS}/{VERSION}"
    assert release.branch == f"dmw-release/terms-{VERSION}"
    assert set(files) == {
        "public/dmw/terms.ttl",
        "public/dmw/terms.jsonld",
        "public/dmw/terms.rdf",
        f"public/dmw/terms/{VERSION}.ttl",
        f"public/dmw/terms/{VERSION}.jsonld",
        f"public/dmw/terms/{VERSION}.rdf",
        f"public/dmw/terms/{VERSION}-base.ttl",
        f"public/dmw/terms/{VERSION}-full.ttl",
        f"public/dmw/terms/{VERSION}-shapes.ttl",
        f"public/dmw/terms/{VERSION}-report.md",
        "public/dmw/terms/index.html",
        f"public/dmw/terms/{VERSION}.html",
    }
    # Every term the vocabulary defines resolves to the namespace document, in each syntax.
    shipped = _graph(released_ontology("dmw-terms").turtle, "turtle")
    terms = {term for term in shipped.subjects() if str(term).startswith(f"{TERMS}#")}
    assert URIRef(f"{TERMS}#StepRun") in terms
    main = _graph(files["public/dmw/terms.ttl"], "turtle")
    assert terms <= set(main.subjects())
    for path, syntax in (("public/dmw/terms.jsonld", "json-ld"), ("public/dmw/terms.rdf", "xml")):
        assert isomorphic(_graph(files[path], syntax), main), path
    assert files[f"public/dmw/terms/{VERSION}.ttl"] == files["public/dmw/terms.ttl"]
    # The process ontology, the project's other draft, stays out of the terms' document.
    process = "https://w3id.org/hisqu/dmw/process#"
    assert not any(str(subject).startswith(process) for subject in main.subjects())


@pytest.mark.asyncio
async def test_a_target_refuses_a_module_it_does_not_lay_out(
    content_module: ContentModule,
) -> None:
    # The terms target would write the process ontology over /terms.
    version = await _seeded_project(content_module)

    with pytest.raises(DmwError) as refused:
        await _release(content_module, version, PROCESS_DRAFT)

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["field"] == "publication_target"
