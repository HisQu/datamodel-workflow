"""Spec (M-4; the batch 72 deploy rehearsal of 3 Nov): a project whose own DMW process
ontology, its core, is older than this server refuses every change set's checks until its
basis is updated. A seed that ships the ontology as its project's core (`released_modules`,
graph `process`) brings the core it finds to the release before it replays its history,
whose change sets are checked against it; a project that does not hold it yet gets it with
the items, as before. The DMW library's install at every start is such a load.

The release's shapes of the process graph check what this server's writer writes, so they come
to the release with the core, in its change set: an older release's shapes ask for a term this
server no longer writes (the b266 rehearsal from live, 9 Dec: `dmwp:modelUse` before
`dmwp:hasModelUse`). That change set's base still holds the older core, which this server
cannot check, so a head with any shapes finding is compared with an empty base (R-3).

A fictional seed, a fictional project and an older core made of the released ontology minus
one term this server writes, in a disposable MongoDB through the in-process API. The older
core is written as the server that wrote it then: without that term among its writer terms;
the older shapes too, by a server whose writer still wrote the term they ask for."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

import pyoxigraph
import pytest

from dmw.content.process.graph import process_graph
from dmw.content.process.graph.declaration_triples import tool_statements
from dmw.content.process.graph.ontology_core import (
    WRITER_TERMS,
    missing_writer_terms,
    pinned_core,
)
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE
from dmw.content.public.project import OntologyModuleContent, ShapesContent, read_item_file
from dmw.kernel.ids import ItemId
from dmw.kernel.json_forms import readable_json_bytes
from dmw.kernel.rdf import Iri, Literal
from dmw.kernel.released_ontologies import released_ontology
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.loader_change_sets import merge_loader_change_set
from dmw.seeding.process_seed import SeedItem
from dmw.seeding.process_seeding import _edit
from dmw.seeding.project_curators import curate_seeded_kinds
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport
from tests.seeding.test_seed_export import _artifact

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from fastapi.testclient import TestClient

    from dmw.content.process.graph.declaration_triples import Statement
    from dmw.content.process.tools import ToolInterface, ToolOutput

PROJECT: Final = "Fictional library on an older basis"
CORE: Final = str(ItemId.generate())
NOTES: Final = str(ItemId.generate())
DROPPED: Final = min(WRITER_TERMS)
"""The term the older core lacks: one this server writes."""


def _core_file(turtle: bytes, name: str) -> bytes:
    """An ontology module file of the core, as a seed's released module is written."""
    header = f"# dmw-ontology-module/1\n# item_id: {CORE}\n# name: {name}\n# graph: process\n"
    return header.encode() + turtle


def older_core_turtle() -> bytes:
    """The released ontology without the triples about `DROPPED`: an older release's core."""
    store = pyoxigraph.Store()
    store.load(released_ontology("dmw-process").turtle, format=pyoxigraph.RdfFormat.TURTLE)
    dropped = pyoxigraph.NamedNode(DMWP.term(DROPPED).value)
    kept = [quad.triple for quad in store if quad.subject != dropped]
    turtle = pyoxigraph.serialize(kept, format=pyoxigraph.RdfFormat.TURTLE)
    assert turtle is not None
    return turtle


def older_core_file() -> bytes:
    return _core_file(older_core_turtle(), "DMW process ontology, an older release")


def _seed(tmp_path: Path) -> Path:
    """A seed shipping the ontology as its core, and a history of one change set that adds
    notes, which a project that loaded an earlier version of the seed never replayed."""
    seed = tmp_path / "fictional-library"
    (seed / "items").mkdir(parents=True)
    (seed / "history").mkdir()
    manifest = {
        "format": "dmw-seed/2",
        "history": "history",
        "items": ["items"],
        "released_modules": [{"graph": "process", "item_id": CORE, "release": "dmw-process"}],
    }
    (seed / "seed.json").write_bytes(readable_json_bytes(manifest))
    history = {
        "format": "dmw-change-set-history/1",
        "exported_from": {"project": "Fictional library", "model_version": "a" * 40},
        "change_sets": [
            {
                "recorded_change_set_id": str(ItemId.generate()),
                "title": "Fictional notes",
                "merged": True,
                "merge_reason": "Fictional.",
                "items": [
                    {
                        "kind": "artifact",
                        "item_id": NOTES,
                        "operation": "create",
                        "file": _artifact(NOTES, "Added after the older release.").decode(),
                    }
                ],
            }
        ],
    }
    (seed / "history" / "01-fictional.json").write_bytes(readable_json_bytes(history))
    return seed


def _hold_the_older_core(
    api: DmwApiClient, project_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The project as an older server left it: its core lacks `DROPPED`, which that server did
    not write yet."""
    content = older_core_file()
    item = SeedItem(
        path=Path("older-core.ttl"),
        file=read_item_file(content),
        stored_as_written=False,
        content=content,
    )
    with monkeypatch.context() as older_server:
        older_server.setattr(
            "dmw.content.services.process.model_closure.missing_writer_terms",
            lambda core: frozenset(),  # noqa: ARG005 - the older server wrote fewer terms
        )
        proposed = api.propose_change_set(project_id, "The older core", [_edit(item, "create")])
        merge_loader_change_set(api, proposed.change_set.change_set_id, "As an older release.")


@pytest.mark.mongo_integration
def test_a_load_moves_the_core_it_finds_to_the_release_before_its_history(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project_id = api.create_project(PROJECT).id
    curate_seeded_kinds(api, project_id, user, {"ontology_module", "artifact"})
    _hold_the_older_core(api, project_id, monkeypatch)

    report = seed_processes(
        api, read_process_seed(_seed(tmp_path)), project_name=PROJECT, user=user
    )

    assert report.project_id == project_id
    assert api.item_reference(project_id, NOTES) is not None, "the history replayed"
    stored = read_item_file(api.item_file(str(api.item_reference(project_id, CORE)))).content
    assert isinstance(stored, OntologyModuleContent)
    core = pinned_core("stored", stored.turtle.encode())
    assert DROPPED in core.vocabulary.declared, "the core is the release's"
    assert not missing_writer_terms(core)


SHAPES: Final = str(ItemId.generate())
RETIRED_TERM: Final = "modelUse"
"""What the older release's writer wrote, and its shapes asked for: a term this server no longer
writes and the ontology no longer declares (replaced by dmwp:hasModelUse, audit Q11), so it
is named by its IRI, as an upgrade names an old term."""


def _shapes_file(path: str, name: str, *, notes: bool = False) -> bytes:
    """Shapes of the process graph that ask every built-in tool, which every process graph
    describes, for `path`; with `notes`, also an info for each, as a release's shapes have
    findings that do not block a merge, which compare the head with its base (R-3)."""
    header = (
        f"# dmw-shapes/1\n# item_id: {SHAPES}\n# name: {name}\n"
        "# inference: none\n# graph: process\n\n"
    )
    turtle = f"""@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix dmwp: <https://w3id.org/hisqu/dmw/process#> .
@prefix ex: <https://example.org/fictional-shapes#> .

ex:BuiltInToolModelUse a sh:NodeShape ;
    sh:targetClass dmwp:BuiltInTool ;
    sh:property [ sh:path dmwp:{path} ; sh:minCount 1 ] .
"""
    note = """
ex:BuiltInToolNote a sh:NodeShape ;
    sh:targetClass dmwp:BuiltInTool ;
    sh:property [ sh:path ex:fictionalNote ; sh:minCount 1 ; sh:severity sh:Info ] .
"""
    return (header + turtle + (note if notes else "")).encode()


def _seed_with_shapes(tmp_path: Path) -> Path:
    """A seed shipping the ontology as its core and its shapes of the process graph, which
    ask for what this server writes."""
    seed = tmp_path / "fictional-library-with-shapes"
    (seed / "items" / "shapes").mkdir(parents=True)
    manifest = {
        "format": "dmw-seed/2",
        "items": ["items"],
        "released_modules": [{"graph": "process", "item_id": CORE, "release": "dmw-process"}],
    }
    (seed / "seed.json").write_bytes(readable_json_bytes(manifest))
    shapes = _shapes_file("hasModelUse", "Fictional process shapes", notes=True)
    (seed / "items" / "shapes" / "fictional-process-shapes.ttl").write_bytes(shapes)
    return seed


def _older_writer(
    subject: Iri, interface: ToolInterface, outputs: Mapping[str, ToolOutput]
) -> Iterator[Statement]:
    """The tool statements an older release wrote: this server's, and the term it retired."""
    yield from tool_statements(subject, interface, outputs)
    yield subject, Iri(PROCESS_NAMESPACE + RETIRED_TERM), Literal("none")


def _hold_the_older_release(
    api: DmwApiClient, project_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The project as an older server left it: its core lacks `DROPPED`, and its shapes ask
    for `RETIRED_TERM`, which that server's writer wrote."""
    items = []
    for name, content in (
        ("older-core.ttl", older_core_file()),
        ("older-shapes.ttl", _shapes_file(RETIRED_TERM, "Fictional process shapes, older")),
    ):
        items.append(
            SeedItem(
                path=Path(name),
                file=read_item_file(content),
                stored_as_written=False,
                content=content,
            )
        )
    with monkeypatch.context() as older_server:
        older_server.setattr(
            "dmw.content.services.process.model_closure.missing_writer_terms",
            lambda core: frozenset(),  # noqa: ARG005 - the older server wrote fewer terms
        )
        older_server.setattr(process_graph, "tool_statements", _older_writer)
        proposed = api.propose_change_set(
            project_id, "The older release", [_edit(item, "create") for item in items]
        )
        merge_loader_change_set(api, proposed.change_set.change_set_id, "As an older release.")


@pytest.mark.mongo_integration
def test_a_load_moves_the_process_shapes_to_the_release_with_the_core(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project_id = api.create_project(PROJECT).id
    curate_seeded_kinds(api, project_id, user, {"ontology_module", "shapes"})
    _hold_the_older_release(api, project_id, monkeypatch)

    seed_processes(
        api, read_process_seed(_seed_with_shapes(tmp_path)), project_name=PROJECT, user=user
    )

    stored = read_item_file(api.item_file(str(api.item_reference(project_id, SHAPES)))).content
    assert isinstance(stored, ShapesContent)
    assert "hasModelUse" in stored.turtle, "the shapes are the release's"
    assert RETIRED_TERM not in stored.turtle
