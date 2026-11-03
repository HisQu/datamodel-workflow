"""Spec (F158 part 2c, the orchestrator, 3 Nov): a project load writes over an item only where
the project holds a version the seed itself shipped. A version a person made on the server
since is kept as they left it and the load names it; it is never overwritten (D-7 loads into a
live project with a history, `REPLACE_CHANGED`). That holds for every writer of the load: the
layers, the bindings (whose library pins the loader writes), the replay of the seed's history
and the removal of the items it retires. Whose version it is shows in its content alone, not in
the title of the change set that made it (Sol r3 S4 to S6). All data is fictional.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import ArtifactContent, ProjectBindings
from dmw.content.public.project import read_item_file, stored_item_bytes
from dmw.kernel.json_forms import readable_json_bytes
from dmw.seeding import DmwApiClient, ExistingItemPolicy, read_process_seed, seed_processes
from dmw.seeding.change_set_history import ChangeSetHistory, HistorySource
from dmw.seeding.loader_change_sets import change_set_title, merge_loader_change_set
from dmw.seeding.process_seed import RetiredItem, SeedItem, SeedLayer
from dmw.seeding.saved_runs import ReplayedChangeSet, ReplayedItem
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

    from dmw.seeding import SeedReport
    from dmw.seeding.api_client import SignedInUser
    from dmw.seeding.process_seed import ProcessSeed

REPLACE_CHANGED: Final = ExistingItemPolicy.REPLACE_CHANGED
BY_PERSON: Final = "A curator's note, written on the server."
NEXT: Final = "The seed's next version."
NEXT_TERM: Final = "urn:example:fictional-next-term"
LABEL: Final = "http://www.w3.org/2000/01/rdf-schema#label"
BINDINGS_ID: Final = "01a1a0f9-7687-73ef-8069-f158f158b1d5"


@dataclass(frozen=True, slots=True)
class _Loaded:
    api: DmwApiClient
    user: SignedInUser
    seed: ProcessSeed
    project_id: str
    edited: SeedItem
    untouched: SeedItem

    def stored(self, item: SeedItem) -> bytes:
        found = self.api.item_reference(self.project_id, str(item.file.item_id))
        assert found is not None, item.path
        return self.api.item_file(found)

    def edit(self, item: SeedItem, changed: SeedItem, *, title: str) -> None:
        """A person's change on the server, merged as a curator merges it."""
        reference = self.api.item_reference(self.project_id, str(item.file.item_id))
        assert reference is not None
        proposed = self.api.propose_change_set(
            self.project_id,
            title,
            [
                {
                    "operation": "replace",
                    "item_id": str(item.file.item_id),
                    "content": changed.file.content.model_dump(mode="json"),
                    "based_on": reference.split("@", 1)[1],
                }
            ],
        )
        merge_loader_change_set(self.api, proposed.change_set.change_set_id, "The curator's edit.")

    def next_load(self, seed: ProcessSeed, *items: SeedItem) -> ProcessSeed:
        """The seed's next release: these items replace the project's changed ones."""
        return replace(
            seed,
            layers=(SeedLayer("items", items, REPLACE_CHANGED),),
            shipped=frozenset(item.blob for item in self.seed.items),
        )

    def load(self, seed: ProcessSeed) -> SeedReport:
        return seed_processes(self.api, seed, project_name=_project(seed.name), user=self.user)


def _project(name: str) -> str:
    return f"Fictional kept edits {name}"


def _two_artifacts(seed: ProcessSeed) -> tuple[SeedItem, SeedItem]:
    edited, untouched = [
        item
        for item in seed.items
        if isinstance(item.file.content, ArtifactContent) and item.path.suffix == ".md"
    ][:2]
    return edited, untouched


def _changed(item: SeedItem, line: str) -> SeedItem:
    content = item.content + f"\n{line}\n".encode()
    return replace(item, file=read_item_file(content), content=content)


def _bindings(roles: dict[str, str]) -> SeedItem:
    draft = {
        "content": {"libraries": {}, "module": "project", "roles": roles},
        "derived_from": [],
        "description": "Fictional bindings.",
        "format": "dmw-artifact/1",
        "item_id": BINDINGS_ID,
        "media_type": "application/json",
        "name": "Fictional bindings",
        "schema": "dmw-bindings/1",
    }
    content = stored_item_bytes(readable_json_bytes(draft))
    path = Path("artifacts/fictional-bindings.json")
    return SeedItem(
        path=path, file=read_item_file(content), stored_as_written=True, content=content
    )


def _first_load(client: TestClient, name: str, *extra: SeedItem) -> _Loaded:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    shipped = read_process_seed(SEED_DIRECTORY)
    [layer] = shipped.layers
    seed = replace(
        shipped,
        name=name,
        layers=(replace(layer, items=(*layer.items, *extra)),),
    )
    first = seed_processes(api, seed, project_name=_project(name), user=user)
    return _Loaded(api, user, seed, first.project_id, *_two_artifacts(seed))


def _kept_in(report: SeedReport, item: SeedItem) -> list[str]:
    [layer] = [layer for layer in report.layers if layer.name == "items"]
    return [kept for kept in layer.items_kept_changed if str(item.file.item_id) in kept]


@pytest.mark.mongo_integration
def test_a_load_keeps_an_item_changed_on_the_server_and_replaces_an_untouched_one(
    client: TestClient,
) -> None:
    loaded = _first_load(client, "layers")
    edited, untouched = loaded.edited, loaded.untouched
    [canonical] = [item for item in loaded.seed.items if item.path.name == "petitions-core.ttl"]
    assert not canonical.stored_as_written, "the server stores its graph in canonical form"
    loaded.edit(edited, _changed(edited, BY_PERSON), title="A curator's own edit")
    later = loaded.next_load(
        loaded.seed,
        _changed(edited, NEXT),
        _changed(untouched, NEXT),
        _changed(canonical, f'<{NEXT_TERM}> <{LABEL}> "{NEXT}" .'),
    )

    report = loaded.load(later)

    assert BY_PERSON.encode() in loaded.stored(edited)
    assert NEXT.encode() not in loaded.stored(edited)
    assert NEXT.encode() in loaded.stored(untouched)
    assert NEXT_TERM.encode() in loaded.stored(canonical), "the seed's own canonical version"
    [layer] = [layer for layer in report.layers if layer.name == "items"]
    assert layer.items_replaced == 2
    assert len(_kept_in(report, edited)) == 1


@pytest.mark.mongo_integration
def test_a_change_set_titled_as_the_loader_titles_its_own_is_still_a_persons(
    client: TestClient,
) -> None:
    """Sol r3 S6: a curator who merges their change under the loader's title, as when they
    finish a load's open change set, still made that version."""
    loaded = _first_load(client, "titles")
    edited = loaded.edited
    loaded.edit(
        edited, _changed(edited, BY_PERSON), title=change_set_title(loaded.seed.name, "items")
    )

    report = loaded.load(loaded.next_load(loaded.seed, _changed(edited, NEXT)))

    assert BY_PERSON.encode() in loaded.stored(edited)
    assert NEXT.encode() not in loaded.stored(edited)
    assert len(_kept_in(report, edited)) == 1


@pytest.mark.mongo_integration
def test_a_load_keeps_bindings_a_person_changed_and_names_them(client: TestClient) -> None:
    """Sol r3 S5: the bindings are the seed's but for the library pins the loader writes; a
    role a curator bound differently is theirs."""
    guideline, _ = _two_artifacts(read_process_seed(SEED_DIRECTORY))
    roles = {"annotation_guideline": str(guideline.file.item_id)}
    loaded = _first_load(client, "bindings", _bindings(roles))
    [bindings] = [item for item in loaded.seed.items if str(item.file.item_id) == BINDINGS_ID]
    curators = {"annotation_guideline": str(loaded.untouched.file.item_id)}
    loaded.edit(bindings, _bindings(curators), title="A curator binds another guideline")
    seeds_next = _bindings({**roles, "label_list": str(loaded.untouched.file.item_id)})

    report = loaded.load(loaded.next_load(loaded.seed, seeds_next))

    stored = read_item_file(loaded.stored(bindings)).content
    assert isinstance(stored, ArtifactContent)
    assert ProjectBindings.model_validate(stored.content).roles == curators
    assert len(_kept_in(report, bindings)) == 1


def _history(*change_sets: tuple[str, tuple[SeedItem, ...]]) -> ChangeSetHistory:
    return ChangeSetHistory(
        format="dmw-change-set-history/1",
        exported_from=HistorySource(project="Fictional origin", model_version="0" * 40),
        change_sets=tuple(
            ReplayedChangeSet(
                recorded_change_set_id=f"fictional-{number}",
                title=title,
                merged=True,
                merge_reason="Recorded in the fictional origin.",
                items=tuple(
                    ReplayedItem(
                        kind=item.kind.value,
                        item_id=str(item.file.item_id),
                        operation="replace",
                        file=item.content.decode(),
                    )
                    for item in items
                ),
            )
            for number, (title, items) in enumerate(change_sets)
        ),
    )


@pytest.mark.mongo_integration
def test_a_replayed_history_keeps_an_item_a_person_changed_in_each_change_set(
    client: TestClient,
) -> None:
    """Sol r3 S4: the seed's history is a writer of the load too. Its new change sets leave a
    person's version out and name it; a later change set building on that item keeps it again
    and names it again, and the untouched item is replayed."""
    loaded = _first_load(client, "history")
    edited, untouched = loaded.edited, loaded.untouched
    loaded.edit(edited, _changed(edited, BY_PERSON), title="A curator's own edit")
    edited_once, edited_twice = _changed(edited, "History 1."), _changed(edited, "History 2.")
    untouched_once = _changed(untouched, "History 1.")
    history = _history(
        ("Fictional first change", (edited_once, untouched_once)),
        ("Fictional second change", (edited_twice,)),
    )
    later = replace(loaded.next_load(loaded.seed, edited_twice, untouched_once), history=(history,))

    report = loaded.load(later)

    assert BY_PERSON.encode() in loaded.stored(edited)
    assert b"History" not in loaded.stored(edited)
    assert b"History 1." in loaded.stored(untouched)
    [replayed] = report.history
    named = [kept for kept in replayed.items_kept_changed if str(edited.file.item_id) in kept]
    assert len(named) == 2, replayed.items_kept_changed
    assert len(_kept_in(report, edited)) == 1


@pytest.mark.mongo_integration
def test_a_load_keeps_a_retired_item_a_person_changed(client: TestClient) -> None:
    """The removal of the items a seed retires is a writer of the load too."""
    loaded = _first_load(client, "retired")
    edited = loaded.edited
    loaded.edit(edited, _changed(edited, BY_PERSON), title="A curator's own edit")
    rest = tuple(item for item in loaded.seed.items if item.file.item_id != edited.file.item_id)
    retiring = replace(
        loaded.next_load(loaded.seed, *rest),
        retired=(RetiredItem(kind=edited.kind, item_id=str(edited.file.item_id)),),
    )

    report = loaded.load(retiring)

    assert BY_PERSON.encode() in loaded.stored(edited)
    assert [kept for kept in report.retired_kept_changed if str(edited.file.item_id) in kept]
