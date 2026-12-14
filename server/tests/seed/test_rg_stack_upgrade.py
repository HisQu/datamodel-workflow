"""RG's stack upgrade (`server/seed/rg/rg-derived/rg-stack-upgrade`): a targeted seed that moves
a project holding the RG seed's items to Daniel Motz's FCO 0.12.1, FCX 0.6.0 and RGO 0.17.1, and
nothing else. Built provisionally, awaiting acceptance (its README).
"""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Final

import pyoxigraph
import pytest

from dmw.content.project.item_contents import OntologyModuleContent
from dmw.content.public.process import ArtifactContent
from dmw.content.term_alignment.upstream_modules import UPSTREAM_MODULES_SCHEMA, UpstreamModules
from dmw.seeding import read_process_seed
from tests.seed.test_rg_seed import DANIELS_REPOSITORY, RG_DERIVED_ITEMS, SEED_DIRECTORY

if TYPE_CHECKING:
    from dmw.seeding import ProcessSeed
    from dmw.seeding.process_seed import SeedItem

UPGRADE: Final = RG_DERIVED_ITEMS.parent / "rg-stack-upgrade"
DEMO_EXAMPLES: Final = RG_DERIVED_ITEMS.parent / "rg-demo-examples"
LIBRARY_MOVE_DEMOS: Final = RG_DERIVED_ITEMS.parent / "rg-library-move-demos"
RGO_CORE: Final = "src/ontology/rgo_core.ttl"
"""It declares the ontology <https://hisqu.de/rgo>, whose three other files have no header."""
OWL_ONTOLOGY: Final = pyoxigraph.NamedNode("http://www.w3.org/2002/07/owl#Ontology")
RDF_TYPE: Final = pyoxigraph.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
DCTERMS_LICENSE: Final = pyoxigraph.NamedNode("http://purl.org/dc/terms/license")

# The RG seed's history is 2 MB of JSON: parse it once, on test_rg_seed's worker.
pytestmark = pytest.mark.xdist_group("rg_seed")


@pytest.fixture(scope="module")
def seed() -> ProcessSeed:
    return read_process_seed(SEED_DIRECTORY)


@pytest.fixture(scope="module")
def upgrade() -> list[SeedItem]:
    (layer,) = read_process_seed(UPGRADE).layers
    return list(layer.items)


def test_it_moves_only_items_the_rg_seeds_hold_each_over_their_version(
    seed: ProcessSeed, upgrade: list[SeedItem]
) -> None:
    """A project that loaded the RG seed and its demo examples (`rg-demo-examples`, whose worked
    vitae and skill Daniel's D-8 names) takes the upgrade; one where a curator changed any of
    its items refuses it before writing (targeted_seed.py)."""
    (layer,) = read_process_seed(UPGRADE).layers
    held = {
        str(item.file.item_id): item.blob
        for item in (*seed.items, *read_process_seed(DEMO_EXAMPLES).items)
    }
    # The library move's demo seed moved two demo items on since; this seed is written over
    # the versions before it.
    (moved_on,) = read_process_seed(LIBRARY_MOVE_DEMOS).layers
    assert moved_on.replaces is not None
    held |= {item_id: str(version) for item_id, version in moved_on.replaces.items()}

    assert layer.replaces is not None
    assert set(layer.replaces) == {str(item.file.item_id) for item in upgrade}
    assert layer.replaces == {item_id: held[item_id] for item_id in layer.replaces}
    assert all(item.blob != layer.replaces[str(item.file.item_id)] for item in upgrade)


def test_its_pins_name_each_module_by_one_commit_its_bytes_and_the_licence_it_declares(
    upgrade: list[SeedItem],
) -> None:
    """The pins artifact names all six of Daniel's module items by one commit (RGO is one
    ontology in four files) and the SHA-256 of each stored item, so the import's
    lost-local-edits check reads them; each licence is the one its file declares (rgo_core.ttl
    for RGO's part files), whatever that licence is."""
    (pins,) = (
        item.file.content
        for item in upgrade
        if isinstance(item.file.content, ArtifactContent)
        and item.file.content.schema_name == UPSTREAM_MODULES_SCHEMA
    )
    modules = {
        str(item.file.item_id): item.content
        for item in upgrade
        if isinstance(item.file.content, OntologyModuleContent)
    }
    daniels = [
        pin
        for pin in UpstreamModules.model_validate(pins.content).modules
        if str(pin.repository) == DANIELS_REPOSITORY
    ]
    declared = {pin.path: _declared_licence(modules[pin.module]) for pin in daniels}

    assert {pin.module for pin in daniels} == modules.keys()
    assert len({pin.commit for pin in daniels}) == 1
    for pin in daniels:
        assert hashlib.sha256(modules[pin.module]).hexdigest() == pin.item_sha256, pin.path
        assert pin.licence == (declared[pin.path] or declared[RGO_CORE]), pin.path


def _declared_licence(module: bytes) -> str | None:
    """The `dcterms:license` of the file's ontology as its name (".../licenses/by-nc-nd/4.0/"
    is "CC BY-NC-ND 4.0"), or `None` for a file that declares no ontology."""
    store = pyoxigraph.Store()
    store.load(module, format=pyoxigraph.RdfFormat.TURTLE)
    ontologies = [quad.subject for quad in store.quads_for_pattern(None, RDF_TYPE, OWL_ONTOLOGY)]
    if not ontologies:
        return None
    (ontology,) = ontologies
    (licence,) = (quad.object for quad in store.quads_for_pattern(ontology, DCTERMS_LICENSE, None))
    assert isinstance(licence, pyoxigraph.NamedNode)
    code, version = licence.value.rstrip("/").split("/")[-2:]
    return f"CC {code.upper()} {version}"
