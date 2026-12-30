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

import os
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import (
    CheckedGraph,
    CompetencyQuestionContent,
    FewShotExampleContent,
    OntologyModuleContent,
    ShapesContent,
    read_item_file,
)
from dmw.content.rdf.canonical_graphs import CanonicalGraph, canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.seeding import DmwApiClient
from dmw.seeding.dmw_library import ShippedDmwLibrary
from dmw.seeding.item_replacement import written_reference
from dmw.seeding.review_reads import WITHOUT_BLOCKS, review_path
from tests.api.library_extraction import LIBRARY, current_library
from tests.api.old_release import REPOSITORY_VARIABLE, git_in
from tests.api.previous_release import previous_release
from tests.api.shipped_library import SHIPPED_LIBRARY_GROUP
from tests.api.test_dmw_library import _log_in_headers
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport
from tests.support import at, each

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


@pytest.mark.library_install
@pytest.mark.xdist_group(SHIPPED_LIBRARY_GROUP)
def test_every_recorded_version_passes_what_the_shipped_load_leaves_out(
    shipped_library_world: ShippedLibraryWorld,
) -> None:
    """Spec: ADR-0037, amendment 4: a shipped load checks the process graph at its last recorded
    version only, so the gate's one install checks it at each: with every process shapes item and
    question the library held there, nothing left out, and nothing that cannot run. The data
    model fails nowhere. A failing process check is waived at a replay, as before. A version of
    the library's bindings alone is never replayed: each load declares them first, as they are
    now, and is past it (history_versions.py)."""
    api = DmwApiClient(TestClientTransport(shipped_library_world.client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    path = f"/projects/{shipped_library_world.starts.first.library}/content/change-sets"
    listed = api.json("GET", path, query={"state": "merged", "limit": "200"})
    merged = {str(at(entry, "title")): entry for entry in each(listed)}
    library = ShippedDmwLibrary.read(LIBRARY)
    checks: dict[str, str] = {}
    """The process shapes and questions the library holds after each version: ID -> reference."""
    for change_set in (c for past in library.seed.history for c in past.change_sets):
        of_process = {i.item_id for i in change_set.items if i.file and _is_process(i.file)}
        title = change_set.replay_title
        if {item.item_id for item in change_set.items} == {str(library.declaring_item)}:
            assert title not in merged, title
            continue
        change_set_id = str(at(merged[title], "change_set_id"))
        review = api.json("GET", review_path(change_set_id), query=WITHOUT_BLOCKS)
        run, head = at(review, "review", "checks"), at(merged[title], "merge", "change_set_head")
        for checked in (run, at(review, "conflict_check")):
            assert str(at(checked, "version")).endswith(f"@{head}"), title
        statuses = {at(result, "status") for result in each(run, "results")}
        assert "pass" in statuses <= {"pass", "not_checked"}, title
        for item in each(review, "review", "items"):
            checks.pop(str(at(item, "item_id")), None)
            if at(item, "item_id") in of_process and at(item, "kind") != "ontology_module":
                checks[str(at(item, "item_id"))] = str(at(item, "new"))
        if not of_process and {item.kind for item in change_set.items} <= {"ontology_module"}:
            continue  # a domain module alone never reaches the process graph
        results = {
            str(at(result, "check_id")): result for result in each(run, "process", "results")
        }
        expected = {"process:consistency", "process:unsatisfiable_classes", *checks.values()}
        assert expected <= set(results), title
        assert "process:run" not in results, title
        assert "cannot_run" not in {at(result, "status") for result in results.values()}, title


def _is_process(file: str) -> bool:
    content = read_item_file(file.encode()).content
    read = OntologyModuleContent | ShapesContent | CompetencyQuestionContent
    return isinstance(content, read) and content.graph is CheckedGraph.PROCESS


def test_each_history_file_new_since_the_last_release_replays_after_the_ones_it_had() -> None:
    """Spec: ADR-0037, amendment 4: histories replay in file-name order and only the last version
    has its process graph checked. A new file that sorts before one an installation already
    replayed would never be last there: number it after them (renaming it is free until then)."""
    repository = os.environ.get(REPOSITORY_VARIABLE) or LIBRARY
    folder = f"{previous_release()}:server/seed/library/history"
    listed = git_in(repository, "ls-tree", "--full-tree", "--name-only", folder)
    assert listed.returncode == 0, listed.stderr.decode(errors="replace")
    had = set(listed.stdout.decode().split())
    new = {path.name for path in (LIBRARY / "history").glob("*.json")} - had
    assert not [name for name in sorted(new) if name < max(had)]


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
