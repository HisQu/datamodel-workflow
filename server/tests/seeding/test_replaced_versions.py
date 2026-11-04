"""A targeted seed (`seed.json` `replaces`): it loads only the items it names, and only over
the exact versions it names, so it never overwrites a version someone made on the server.

Spec: the DMW orchestrator's brief of 3 Nov 2026 for the RG repin to Ontology-Development
`core`'s head on the live server: "Never overwrite a module someone edited on live. [...] the
live step must first verify, through the API, that each live module item is exactly the
version the seed shipped before, and refuse otherwise." A load run again after it succeeded
finds the seed's own versions and changes nothing. Fictional modules only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import stored_item_bytes
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import SeedingFailedError, process_seeding, read_process_seed, seed_processes
from dmw.seeding.item_replacement import written_reference
from dmw.seeding.process_seed import ExistingItemPolicy, git_blob_id
from dmw.seeding.shipped_versions import seed_versions
from dmw.seeding.targeted_seed import require_replaced_versions

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.seeding import ProcessSeed

KEPT: Final = "01a1a1dd-0000-7000-8000-000000000001"
REPINNED: Final = "01a1a1dd-0000-7000-8000-000000000002"
ADDED: Final = "01a1a1dd-0000-7000-8000-000000000003"
EARLIER: Final = "0" * 40
"""The version of REPINNED the seed shipped before, as the project holds it."""
PROJECT: Final = "01a18638-0000-7000-8000-000000000000"


def _module(item_id: str, name: str) -> str:
    return (
        f"# dmw-ontology-module/1\n# item_id: {item_id}\n# name: {name}\n\n"
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n\n"
        f"<https://example.invalid/{name}#Term> a owl:Class .\n"
    )


def _targeted_seed(tmp_path: Path, replaces: dict[str, str | None]) -> ProcessSeed:
    folder = tmp_path / "shared" / "items" / "ontology-modules"
    folder.mkdir(parents=True)
    for item_id, name in ((KEPT, "kept"), (REPINNED, "repinned"), (ADDED, "added")):
        (folder / f"{name}.ttl").write_text(_module(item_id, name), encoding="utf-8")
    seed = tmp_path / "repin"
    seed.mkdir()
    manifest = {"format": "dmw-seed/2", "items": ["../shared/items"], "replaces": replaces}
    (seed / "seed.json").write_text(compact_json_text(manifest), encoding="utf-8")
    return read_process_seed(seed)


class _Api:
    """The server's item heads, read through the API; any write fails the test."""

    def __init__(self, heads: dict[str, str]) -> None:
        self.heads = heads
        self.reads: list[str] = []

    def item_reference(self, project_id: str, item_id: str) -> str | None:
        assert project_id == PROJECT
        self.reads.append(item_id)
        return self.heads.get(item_id)

    def __getattr__(self, name: str) -> object:
        message = f"the load called {name} before it checked the versions it replaces"
        raise AssertionError(message)


def _reference(seed: ProcessSeed, item_id: str) -> str:
    (item,) = (item for item in seed.items if str(item.file.item_id) == item_id)
    return written_reference(item)


def test_a_targeted_seed_holds_only_the_items_it_names_and_replaces_them(tmp_path: Path) -> None:
    seed = _targeted_seed(tmp_path, {REPINNED: EARLIER, ADDED: None})

    assert {str(item.file.item_id) for item in seed.items} == {REPINNED, ADDED}
    assert [layer.existing_items for layer in seed.layers] == [ExistingItemPolicy.REPLACE_CHANGED]
    assert {kind.value for kind in seed.curated_kinds} == {"ontology_module"}


def test_a_targeted_seed_loads_no_prepared_layer(tmp_path: Path) -> None:
    """Sol r2: a `prepared/` layer would replace items over unchecked versions."""
    seed = _targeted_seed(tmp_path, {REPINNED: EARLIER})
    (tmp_path / "repin" / "prepared" / "ontology-modules").mkdir(parents=True)

    with pytest.raises(SeedingFailedError, match="no prepared/ layer"):
        read_process_seed(tmp_path / "repin", with_prepared=True)
    assert seed.layers[0].replaces is not None


def test_a_targeted_seed_naming_an_item_its_folders_lack_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SeedingFailedError, match="01a1a1dd-0000-7000-8000-00000000000f"):
        _targeted_seed(tmp_path, {"01a1a1dd-0000-7000-8000-00000000000f": EARLIER})


def test_the_versions_it_replaces_or_its_own_let_the_load_go_on(tmp_path: Path) -> None:
    seed = _targeted_seed(tmp_path, {REPINNED: EARLIER, ADDED: None})

    own = seed_versions(seed)
    require_replaced_versions(_Api({REPINNED: f"{REPINNED}@{EARLIER}"}), PROJECT, seed, own)  # type: ignore[arg-type]
    loaded_before = {REPINNED: _reference(seed, REPINNED), ADDED: _reference(seed, ADDED)}
    require_replaced_versions(_Api(loaded_before), PROJECT, seed, own)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "heads",
    [
        {REPINNED: f"{REPINNED}@{'1' * 40}"},
        {},
        {REPINNED: f"{REPINNED}@{EARLIER}", ADDED: f"{ADDED}@{'2' * 40}"},
    ],
    ids=["edited on the server", "missing", "added by someone else"],
)
def test_any_other_version_stops_the_load_before_it_writes(
    tmp_path: Path, heads: dict[str, str]
) -> None:
    seed = _targeted_seed(tmp_path, {REPINNED: EARLIER, ADDED: None})
    api = _Api(heads)

    with pytest.raises(SeedingFailedError, match="nothing was loaded"):
        seed_processes(api, seed, project_name=PROJECT, user=None, project_id=PROJECT)  # type: ignore[arg-type]
    assert sorted(api.reads) == sorted([REPINNED, ADDED])


class _PlanningApi(_Api):
    """The heads as planning reads them, after the check; the earlier version's file."""

    def __init__(self, heads: dict[str, str], earlier: bytes) -> None:
        super().__init__(heads)
        self.earlier = earlier

    def item_file(self, reference: str) -> bytes:
        assert reference == f"{REPINNED}@{EARLIER}"
        return self.earlier


# Sol r1 S1: an edit made on the server after the check and before the edits are planned
# must not become what the change set replaces; the server then refuses an edit whose base
# is no longer the item's version (content/project/item_edits.py), so the load can only
# ever replace the version it checked.
def test_the_edits_replace_only_the_checked_versions(tmp_path: Path) -> None:
    seed = _targeted_seed(tmp_path, {REPINNED: EARLIER, ADDED: None})
    (layer,) = seed.layers
    earlier = _module(REPINNED, "earlier").encode()

    edited = _PlanningApi({REPINNED: f"{REPINNED}@{'3' * 40}"}, earlier)
    with pytest.raises(SeedingFailedError, match=r"nothing was loaded: repinned\.ttl is at"):
        process_seeding._layer_edits(edited, PROJECT, layer)  # type: ignore[arg-type]  # noqa: SLF001

    checked = _PlanningApi({REPINNED: f"{REPINNED}@{EARLIER}"}, earlier)
    planned = process_seeding._layer_edits(checked, PROJECT, layer)  # type: ignore[arg-type]  # noqa: SLF001
    assert [(edit["operation"], edit.get("based_on")) for edit in planned.edits] == [  # type: ignore[union-attr, call-overload, index]
        ("create", None),
        ("replace", EARLIER),
    ]


CURATED: Final = "e" * 40
"""A version a curator made on the server, which a targeted seed names in `replaces`."""


class _CuratedApi(_Api):
    """The heads as planning reads them; the curator's version is a module of its own."""

    def item_file(self, reference: str) -> bytes:
        assert reference == f"{REPINNED}@{CURATED}"
        return _module(REPINNED, "curated").encode()


def test_a_curators_version_the_seed_replaces_is_replaced_not_kept(tmp_path: Path) -> None:
    """One rule (F158 part 2c with the core-pin coder, 3 Nov): a load writes over a version the
    seed wrote, or one it names in `replaces`. A project load keeps a person's version; the one
    a targeted seed names is the one it was made to replace, so it goes."""
    seed = _targeted_seed(tmp_path, {REPINNED: CURATED, ADDED: None})
    (layer,) = seed.layers
    curated = _CuratedApi({REPINNED: f"{REPINNED}@{CURATED}"})

    planned = process_seeding._layer_edits(curated, PROJECT, layer, seed_versions(seed))  # type: ignore[arg-type]  # noqa: SLF001

    assert [(edit["operation"], edit.get("based_on")) for edit in planned.edits] == [  # type: ignore[union-attr, call-overload, index]
        ("create", None),
        ("replace", CURATED),
    ]
    assert not planned.kept_changed


def test_a_targeted_load_run_again_finds_its_stored_versions_its_own(tmp_path: Path) -> None:
    """The core-pin finding of 3 Nov: the server stores an RDF item canonically, so after the
    first load the project holds the stored form's blob, not the file's. A second run finds the
    seed's own versions and goes on, rather than refusing."""
    _targeted_seed(tmp_path, {REPINNED: EARLIER, ADDED: None})
    module = tmp_path / "shared" / "items" / "ontology-modules" / "repinned.ttl"
    module.write_bytes(  # written by hand, so the server stores another form of it
        _module(REPINNED, "repinned").replace(" a owl:Class", "  a  owl:Class").encode()
    )
    seed = read_process_seed(tmp_path / "repin")
    stored = {
        str(
            item.file.item_id
        ): f"{item.file.item_id}@{git_blob_id(stored_item_bytes(item.content))}"
        for item in seed.items
    }
    assert stored[REPINNED] != _reference(seed, REPINNED), "stored canonically, not as written"

    require_replaced_versions(_Api(stored), PROJECT, seed, seed_versions(seed))  # type: ignore[arg-type]
