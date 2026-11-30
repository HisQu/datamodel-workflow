"""Spec (#201; Q-30, Q-115 (b)): a seed load moves an existing corpus to another source
commit only through a reviewed corpus change set, keyed by the move, and touches nothing
else; built provisionally, awaiting acceptance."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import pytest

from dmw.seeding import DmwApiClient, SeedingFailedError, read_process_seed, seed_processes
from dmw.seeding.corpus_loading import recorded_source_commit
from tests.seeding.in_process import (
    CURATOR_EMAIL,
    PASSWORD,
    TestClientTransport,
    running_application,
)
from tests.seeding.source_seeds import OTHER_COMMIT, RECORDED_COMMIT
from tests.seeding.source_seeds import fictional_source_seed as _seed

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from fastapi.testclient import TestClient

    from dmw.seeding.process_seeding import SeedReport


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    """The seeding package's server."""
    with running_application(tmp_path, local_mirrors=True) as test_client:
        yield test_client


PROJECT = "Fictional source seed"


def _loaded(api: DmwApiClient, tmp_path: Path) -> SeedReport:
    """The fictional project and corpus at the recorded commit, as a first load leaves them."""
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    seed = read_process_seed(_seed(tmp_path / "recorded", RECORDED_COMMIT, all_records=False))
    return seed_processes(api, seed, project_name=PROJECT, user=user)


def _moving(api: DmwApiClient, seed: Path, *, project: str = PROJECT) -> str:
    """The message of a move that stops (its change set waits, or nothing moves)."""
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    with pytest.raises(SeedingFailedError) as stopped:
        seed_processes(
            api, read_process_seed(seed), project_name=project, user=user, move_corpus_source=True
        )
    return stopped.value.message


def _change_set(message: str) -> str:
    found = re.search(r"corpus change set (\S+) \(", message)
    assert found is not None, message
    return found.group(1)


@pytest.mark.mongo_integration
def test_a_move_that_changes_texts_waits_for_a_curators_merge_and_loads_only_the_corpus(
    client: TestClient, tmp_path: Path
) -> None:
    """Spec (Q-30, Q-115 (b); #201): a move that would change documents' texts proposes them
    as one corpus change set and stops, naming what it changes and its impact report, with
    the corpus unchanged; asked again, it names the same change set. After a curator merges
    it, the same load records the new source and writes no items."""
    api = DmwApiClient(TestClientTransport(client))
    first = _loaded(api, tmp_path)
    assert first.corpus is not None
    other = _seed(tmp_path / "other", OTHER_COMMIT, all_records=False, text="Fabelbach, corrected.")

    waiting, still_waiting = _moving(api, other), _moving(api, other)

    assert "1 modified" in waiting
    assert "0 unchanged, 0 moved, 0 changed, 0 removed" in waiting
    assert _change_set(still_waiting) == _change_set(waiting)
    [corpus] = api.corpora(first.project_id)
    assert corpus.latest_version == first.corpus.corpus_version
    path = f"/content/corpus-change-sets/{_change_set(waiting)}"
    read = api.json("GET", path, query={"limit": "1"})
    assert isinstance(read, dict)
    api.json("POST", f"{path}/merge", json_body={"reviewed_head": read["head"], "reason": "Moved."})

    moved = seed_processes(
        api,
        read_process_seed(other),
        project_name=PROJECT,
        user=api.log_in(CURATOR_EMAIL, PASSWORD),
        move_corpus_source=True,
    )

    assert moved.layers == ()
    assert moved.corpus is not None
    assert moved.corpus.source_provenance is not None
    assert OTHER_COMMIT in moved.corpus.source_provenance


@pytest.mark.mongo_integration
def test_moves_of_other_documents_at_the_same_commit_are_separate_proposals(
    client: TestClient, tmp_path: Path
) -> None:
    """Spec (#201): a move's proposal is keyed by its corpus, commit and documents, so a sample
    and a full source of one commit, or a corrected payload, never answer for each other."""
    api = DmwApiClient(TestClientTransport(client))
    _loaded(api, tmp_path)
    one = _seed(tmp_path / "one", OTHER_COMMIT, all_records=False, text="Fabelbach, one.")
    two = _seed(tmp_path / "two", OTHER_COMMIT, all_records=False, text="Fabelbach, two.")

    assert _change_set(_moving(api, one)) != _change_set(_moving(api, two))


@pytest.mark.mongo_integration
def test_a_move_without_its_project_or_corpus_writes_nothing(
    client: TestClient, tmp_path: Path
) -> None:
    """Spec (#201): a move never makes its target. Into a project that is not there, or one
    without the corpus, it stops before any write, so no unreviewed corpus appears."""
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    other = _seed(tmp_path / "other", OTHER_COMMIT, all_records=False)
    empty = api.create_project("Fictional project without a corpus")

    missing_project = _moving(api, other, project="Fictional project nobody made")
    missing_corpus = _moving(api, other, project="Fictional project without a corpus")

    assert "Fictional project nobody made" in missing_project
    assert "nothing was written" in missing_corpus
    assert "Fictional project nobody made" not in [project.name for project in api.projects()]
    assert api.corpora(empty.id) == []


@pytest.mark.mongo_integration
def test_a_move_records_no_source_for_documents_no_reviewed_move_brought(
    client: TestClient, tmp_path: Path
) -> None:
    """Spec (#201, the orchestrator's re-check): when the corpus already holds the documents
    but no keyed move of them was merged, the move records nothing: a source is recorded
    only on a reviewed move's evidence."""
    api = DmwApiClient(TestClientTransport(client))
    first = _loaded(api, tmp_path)
    same_texts = _seed(tmp_path / "other", OTHER_COMMIT, all_records=False)

    refused = _moving(api, same_texts)

    assert "no reviewed move" in refused
    [corpus] = api.corpora(first.project_id)
    recorded = recorded_source_commit(api, first.project_id, corpus.corpus_id)
    assert recorded == RECORDED_COMMIT
