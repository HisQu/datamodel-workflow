"""Spec: a project runs the library versions the library's tests run (G1 of the library proof,
2 Nov 2026). The DMW library as the server's launchers install it (`build_application` with
`seed/library`: its history replayed, then `items/`, then what `seed.json` retires) holds
exactly the items `current_library()` seeds for the end-to-end runs of every library Workflow
(tests/e2e/library_project.py). A process definition is at the version its file is, which the
pins of the other definitions name. Any other item holds the file's content; an RDF graph is
stored in canonical form (content spec D-9), as is a few-shot example's output graph (the
library's process test data, reviews.md R-6), so it holds the file's graph. Both starts.
MongoDB; the shipped library and a fictional administrator."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import (
    FewShotExampleContent,
    OntologyModuleContent,
    ShapesContent,
    read_item_file,
)
from dmw.content.rdf.canonical_graphs import CanonicalGraph, canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.seeding.item_replacement import written_reference
from tests.api.library_extraction import current_library
from tests.api.shipped_library import SHIPPED_LIBRARY_GROUP
from tests.api.test_dmw_library import _log_in_headers

if TYPE_CHECKING:
    from dmw.seeding.process_seed import SeedItem
    from tests.api.shipped_library import LibraryStart, ShippedLibraryWorld

pytestmark = pytest.mark.mongo_integration

MAXIMUM_TRIPLES: Final = 1_000_000


@pytest.mark.library_install
@pytest.mark.xdist_group(SHIPPED_LIBRARY_GROUP)
def test_the_installed_library_holds_the_versions_the_library_tests_seed(
    shipped_library_world: ShippedLibraryWorld,
) -> None:
    world = shipped_library_world
    seeded = {str(item.file.item_id): item for item in current_library().items}
    headers = _log_in_headers(world.client)

    def differing(start: LibraryStart) -> list[str]:
        differences: list[str] = []
        for item_id, item in seeded.items():
            reference = start.items.get(item_id)
            if reference is None:
                differences.append(f"{item.path.name}: not installed")
            elif item.stored_as_written:
                if reference != written_reference(item):
                    differences.append(f"{item.path.name}: installed at {reference}")
            else:
                read = world.client.get(f"/api/content/items/{reference}/file", headers=headers)
                assert read.status_code == 200, read.text
                if not _holds(read.content, item):
                    differences.append(f"{item.path.name}: installed {reference} differs")
        return differences

    for start in (world.starts.first, world.starts.second):
        assert set(start.items) - set(seeded) == set(), "installed beyond the seeded items"
        differences = differing(start)
        assert not differences, "\n".join(differences)


def _holds(stored: bytes, item: SeedItem) -> bool:
    """Whether the stored file holds what the seed file does: an RDF graph (an RDF item's
    body, a few-shot example's output, reviews.md R-6) as the same graph, with the same other
    fields; anything else as it is written."""
    installed, seeded = read_item_file(stored).content, item.file.content
    if not isinstance(installed, type(seeded)):
        return False
    if isinstance(seeded, OntologyModuleContent | ShapesContent):
        field = "turtle"
    elif isinstance(seeded, FewShotExampleContent):
        field = "output_turtle"
    else:
        return installed == seeded
    same_fields = installed.model_copy(update={field: ""}) == seeded.model_copy(update={field: ""})
    return same_fields and _graph(getattr(installed, field)) == _graph(getattr(seeded, field))


def _graph(turtle: str) -> CanonicalGraph:
    syntax = OxigraphRdfSyntax()
    parsed = syntax.parse_turtle(turtle.encode(), maximum_triples=MAXIMUM_TRIPLES)
    return canonical_graph(parsed.triples, syntax)
