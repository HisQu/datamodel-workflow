"""Spec (curation-ui.md CU-6 and OMQ-8, extended to a seed's released modules, J-15 a; built
provisionally, awaiting acceptance; the b266 rehearsal from live, 9 Dec): the terms a module
brings when it is exactly a DMW ontology this server ships are the release's, reviewed where
it is developed. A load that moves a project's older copy of a shipped ontology to the
shipped one proposes no duplicate candidates for them, so the seed's change set merges
without a curator, as on a fresh install. Told by content, never by version label.

A fictional seed and project; the older copy is the shipped DMW terms without two of their
terms, which the lexical matcher finds close to terms the older copy has. A disposable
MongoDB through the in-process API."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

import pyoxigraph
import pytest

from dmw.content.public.project import OntologyModuleContent, read_item_file
from dmw.kernel.dmw_terms import DMWT_NAMESPACE
from dmw.kernel.ids import ItemId
from dmw.kernel.json_forms import readable_json_bytes
from dmw.kernel.released_ontologies import released_ontology
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.loader_change_sets import merge_loader_change_set
from dmw.seeding.process_seed import SeedItem
from dmw.seeding.process_seeding import _edit
from dmw.seeding.project_curators import curate_seeded_kinds
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport
from tests.seeding.test_seed_export import _artifact

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

PROJECT: Final = "Fictional library holding older DMW terms"
TERMS: Final = str(ItemId.generate())
NOTES: Final = str(ItemId.generate())
ADDED: Final = ("StepRun", "usedLlm")
"""Terms the shipped DMW terms add over the older copy; the lexical matcher finds each close
to a term the older copy has (dmwt:ActivityType, dmwt:requestedLlm)."""


def _older_terms_file() -> bytes:
    """The shipped DMW terms without the triples about `ADDED`, as a model module item."""
    store = pyoxigraph.Store()
    store.load(released_ontology("dmw-terms").turtle, format=pyoxigraph.RdfFormat.TURTLE)
    dropped = {pyoxigraph.NamedNode(DMWT_NAMESPACE + name) for name in ADDED}
    kept = [quad.triple for quad in store if quad.subject not in dropped]
    turtle = pyoxigraph.serialize(kept, format=pyoxigraph.RdfFormat.TURTLE)
    assert turtle is not None
    header = f"# dmw-ontology-module/1\n# item_id: {TERMS}\n# name: DMW terms, an older copy\n"
    return header.encode() + turtle


def _seed(tmp_path: Path) -> Path:
    """A seed that loads the shipped DMW terms as a released module, with a history, so a
    load replaces what changed, as the DMW library's does."""
    seed = tmp_path / "fictional-library-terms"
    (seed / "items").mkdir(parents=True)
    (seed / "history").mkdir()
    manifest = {
        "format": "dmw-seed/2",
        "history": "history",
        "items": ["items"],
        "released_modules": [{"item_id": TERMS, "release": "dmw-terms"}],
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
                        "file": _artifact(NOTES, "A fictional note.").decode(),
                    }
                ],
            }
        ],
    }
    (seed / "history" / "01-fictional.json").write_bytes(readable_json_bytes(history))
    return seed


def _hold_the_older_terms(api: DmwApiClient, project_id: str) -> None:
    content = _older_terms_file()
    item = SeedItem(
        path=Path("older-terms.ttl"),
        file=read_item_file(content),
        stored_as_written=False,
        content=content,
    )
    proposed = api.propose_change_set(project_id, "The older terms", [_edit(item, "create")])
    merge_loader_change_set(api, proposed.change_set.change_set_id, "As an older load.")


@pytest.mark.mongo_integration
def test_a_load_moving_a_module_to_a_shipped_ontology_proposes_no_duplicates_of_its_terms(
    client: TestClient, tmp_path: Path
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project_id = api.create_project(PROJECT).id
    curate_seeded_kinds(api, project_id, user, {"ontology_module", "artifact"})
    _hold_the_older_terms(api, project_id)

    seed_processes(api, read_process_seed(_seed(tmp_path)), project_name=PROJECT, user=user)

    stored = read_item_file(api.item_file(str(api.item_reference(project_id, TERMS)))).content
    assert isinstance(stored, OntologyModuleContent)
    store = pyoxigraph.Store()
    store.load(stored.turtle.encode(), format=pyoxigraph.RdfFormat.TURTLE)
    declared = {quad.subject for quad in store}
    assert {pyoxigraph.NamedNode(DMWT_NAMESPACE + name) for name in ADDED} <= declared, (
        "the module is the shipped DMW terms"
    )
