"""Spec: seed-format / ADR-0027 provisional: checked seed selection is a normal
merged import; a later connection retains partial scope and never treats a sample as all.
"""

from __future__ import annotations

import json
import shutil
import time
from typing import TYPE_CHECKING

import pytest

from dmw.api.resources import ApplicationResources
from dmw.content.public.corpus import SegmentationConfiguration
from dmw.content.public.git_host import MirrorIn
from dmw.content.public.versioning import CollectionKind, canonical_json_bytes
from dmw.kernel.digests import sha256_digest
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.json_forms import compact_json_text, readable_json_bytes
from dmw.seeding import (
    DmwApiClient,
    SeedingFailedError,
    corpus_loading,
    read_process_seed,
    seed_processes,
)
from dmw.seeding.process_seed import git_blob_id
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import (
    CURATOR_EMAIL,
    PASSWORD,
    TestClientTransport,
    running_application,
)
from tests.source_control.live_git import commit_file, new_local_repository

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from fastapi.testclient import TestClient
    from pydantic import JsonValue


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    """The seeding package's server, its sources following a local upstream."""
    with running_application(tmp_path, local_mirrors=True) as test_client:
        yield test_client


def _upstream(tmp_path: Path) -> Path:
    """The local repository a test's source follows; the seed's evidence names it."""
    return tmp_path / "upstream"


def _seed(
    tmp_path: Path,
    commit: str,
    *,
    all_records: bool,
    segmentation: bytes | None = None,
    text: str = "Fabelbach, a fictional entry.",
) -> Path:
    directory = tmp_path / "seed"
    (directory / "items/tools").mkdir(parents=True)
    tool = SEED_DIRECTORY.parent / "rg/items/tools/convert-rg-source.py"
    shutil.copyfile(tool, directory / "items/tools/converter.py")
    (directory / "corpus").mkdir()
    segmentation = segmentation or (SEED_DIRECTORY / "corpus/segmentation.json").read_bytes()
    (directory / "corpus/segmentation.json").write_bytes(segmentation)
    record = {"key": "fictional-1", "text": text, "metadata": {"volume": "1"}}
    payload = compact_json_text(record).encode() + b"\n"
    (directory / "corpus/documents.jsonl").write_bytes(payload)
    source = {
        "repository": str(_upstream(tmp_path)),
        "commit": commit,
        "converter": "01a17e05-0f00-75e0-8961-abb1bb6a944c@" + git_blob_id(tool.read_bytes()),
        "converter_version": "fixture-converter/1",
        "selection": "all" if all_records else ["fictional-1"],
        "payload_sha256": sha256_digest(payload),
        "verification": [
            {
                "fact": "commit",
                "status": "verified",
                "note": "Fictional source fixture at this commit.",
            }
        ],
        "segmentation_sha256": sha256_digest(
            canonical_json_bytes(
                SegmentationConfiguration.model_validate_json(segmentation).model_dump(mode="json")
            )
        ),
    }
    (directory / "corpus/source.json").write_bytes(readable_json_bytes(source))
    (directory / "seed.json").write_bytes(
        readable_json_bytes(
            {
                "format": "dmw-seed/2",
                "corpus_source": "corpus/source.json",
            }
        )
    )
    return directory


def _source_fixture(
    client: TestClient, project: str, user_id: str, tmp_path: Path
) -> tuple[str, str]:
    """A hosted source that follows a local upstream: an update fetches it first (D-18)."""
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    upstream = new_local_repository(_upstream(tmp_path))
    commit = commit_file(upstream, "entry.txt", b"Fabelbach, a fictional entry.")

    async def source_fixture() -> tuple[str, str]:
        host = resources.content.hosting
        record = await host.create(
            project_id=ProjectId.parse(project),
            kind=CollectionKind.SOURCE,
            name="Fictional register",
            actor=UserId.parse(user_id),
        )
        await host.configure_mirror(record.collection_id, MirrorIn(str(upstream), ("main",), None))
        await host.fetch_mirror(record.collection_id)
        return str(record.collection_id), commit

    return client.portal.call(source_fixture)


def _update_now(api: DmwApiClient, source_id: str, connection_id: str) -> list[JsonValue]:
    """A person's "Update now" through the API: answered at once; the application's mirror
    loop fetches and its job asks for the import. The connection's requests after."""
    update = api.json("POST", f"/sources/{source_id}/connections/{connection_id}/update")
    assert isinstance(update, dict)
    assert update["state"] == "fetching", "answered at once; the mirror loop fetches"
    deadline = time.monotonic() + 60
    while (served := _served_connection(api, source_id))["state"] == "fetching":
        assert time.monotonic() < deadline, "The mirror loop fetched nothing within 60 s."
        time.sleep(0.05)
    requests = served["requests"]
    assert isinstance(requests, list)
    return requests


def _served_connection(api: DmwApiClient, source_id: str) -> dict[str, JsonValue]:
    served = api.json("GET", f"/sources/{source_id}/connections")
    assert isinstance(served, list)
    assert isinstance(served[0], dict)
    return served[0]


@pytest.mark.mongo_integration
@pytest.mark.parametrize("all_records", [False, True])
def test_merged_seed_source_supplies_a_scoped_baseline_to_a_later_connection(
    client: TestClient,
    tmp_path: Path,
    *,
    all_records: bool,
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project = api.create_project("Fictional source seed").id
    source_id, commit = _source_fixture(client, project, user.id, tmp_path)
    seed = read_process_seed(_seed(tmp_path, commit, all_records=all_records))
    loaded = seed_processes(api, seed, project_name="Fictional source seed", user=user)
    corpus = loaded.corpus
    assert corpus is not None
    imports = api.json("GET", f"/projects/{project}/corpus-change-sets", query={"state": "merged"})
    assert isinstance(imports, list)
    assert len(imports) == 1
    assert isinstance(imports[0], dict)
    view = api.json("GET", f"/content/corpus-change-sets/{imports[0]['change_set_id']}")
    assert isinstance(view, dict)
    provenance = view["provenance"]
    assert isinstance(provenance, dict)
    source_version = provenance["source_version"]
    assert isinstance(source_version, dict)
    assert source_version["new"] == commit
    assert source_version["source_id"] is None
    evidence = source_version["seed"]
    assert isinstance(evidence, dict)
    checks = evidence["verification"]
    assert isinstance(checks, list)
    assert {c["fact"]: c["status"] for c in checks if isinstance(c, dict)} == {
        "converter": "verified",
        "selection": "verified",
        "segmentation": "verified",
        "repository": "unverified",
        "commit": "unverified",
        "derivation": "unverified",
    }
    connection = api.json(
        "POST",
        f"/sources/{source_id}/connections",
        json_body={
            "corpus_id": corpus.corpus_id,
            "policy": "on_demand",
            "workflow": "01a15e50-0000-7000-8000-000000000009@" + "a" * 40,
        },
    )
    assert isinstance(connection, dict)
    assert connection["imported"] == commit
    assert connection["state"] == ("up_to_date" if all_records else "update_available")
    assert connection["imported_selection"] == (None if all_records else ["fictional-1"])
    requests = _update_now(api, source_id, str(connection["connection_id"]))
    if all_records:
        # The head is imported in full: nothing is asked for (content.md D-18).
        assert requests == []
    else:
        assert isinstance(requests[0], dict)
        assert requests[0]["old_commit"] is None
    again = seed_processes(api, seed, project_name="Fictional source seed", user=user)
    assert again.corpus is not None
    assert again.corpus.corpus_version == corpus.corpus_version


def test_modified_seed_payload_is_refused_before_import(tmp_path: Path) -> None:
    directory = _seed(tmp_path, "a" * 40, all_records=False)
    with (directory / "corpus/documents.jsonl").open("ab") as file:
        file.write(b"\n")
    with pytest.raises(SeedingFailedError, match="payload digest differs"):
        read_process_seed(directory)


def test_a_descriptor_for_other_documents_is_dropped_and_reported_not_borrowed(
    tmp_path: Path,
) -> None:
    """Spec: legacy external records load without another selection's source claim, and
    the seed says the evidence was dropped; their own sidecar still fails when it differs."""
    directory = _seed(tmp_path, "a" * 40, all_records=False)
    external = tmp_path / "external.jsonl"
    external.write_bytes(b'{"key":"fictional-2","text":"Another fictional entry."}\n')
    corpus = read_process_seed(directory, corpus_documents=external).corpus
    assert corpus is not None
    assert corpus.source is None
    assert corpus.source_dropped == "source.json describes other documents"
    sidecar = tmp_path / "external.jsonl.source.json"
    sidecar.write_bytes((directory / "corpus/source.json").read_bytes())
    with pytest.raises(SeedingFailedError, match="payload digest differs"):
        read_process_seed(directory, corpus_documents=external)


@pytest.mark.mongo_integration
@pytest.mark.parametrize("mismatch", ["repository", "commit", "corpus", "preparer"])
def test_unmatched_or_stale_evidence_cannot_supply_a_connection_baseline(
    client: TestClient,
    tmp_path: Path,
    mismatch: str,
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project = api.create_project("Fictional source seed").id
    source_id, commit = _source_fixture(client, project, user.id, tmp_path)
    directory = _seed(tmp_path, commit, all_records=True)
    path = directory / "corpus/source.json"
    evidence = json.loads(path.read_bytes())
    if mismatch == "commit":
        evidence["commit"] = "f" * 40
    elif mismatch == "repository":
        evidence["repository"] = "https://example.invalid/other.git"
    elif mismatch == "preparer":
        evidence["verification"][0]["status"] = "unverified"
    path.write_bytes(readable_json_bytes(evidence))
    loaded = seed_processes(
        api, read_process_seed(directory), project_name="Fictional source seed", user=user
    )
    assert loaded.corpus is not None
    if mismatch == "corpus":
        api.import_json_lines(
            loaded.corpus.corpus_id, b'{"key":"extra","text":"Changed corpus."}\n'
        )
    connection = api.json(
        "POST",
        f"/sources/{source_id}/connections",
        json_body={
            "corpus_id": loaded.corpus.corpus_id,
            "policy": "on_demand",
            "workflow": "01a15e50-0000-7000-8000-000000000009@" + "a" * 40,
        },
    )
    assert isinstance(connection, dict)
    assert connection["imported"] is None
    assert connection["state"] == "update_available"


@pytest.mark.mongo_integration
def test_source_finalization_checks_batches_under_the_same_document_limit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Spec: robust seeds: the final provenance record cannot undo bounded uploading."""
    monkeypatch.setattr(corpus_loading, "CORPUS_IMPORT_CHUNK_DOCUMENTS", 2)
    with running_application(
        tmp_path, maximum_documents_per_import=2, local_mirrors=True
    ) as client:
        api = DmwApiClient(TestClientTransport(client))
        user = api.log_in(CURATOR_EMAIL, PASSWORD)
        project = api.create_project("Fictional source seed").id
        _source, commit = _source_fixture(client, project, user.id, tmp_path)
        directory = _seed(tmp_path, commit, all_records=True)
        payload = b"".join(
            readable_json_bytes({"key": str(i), "text": "Fictional entry."}).replace(b"\n", b"")
            + b"\n"
            for i in range(3)
        )
        (directory / "corpus/documents.jsonl").write_bytes(payload)
        path = directory / "corpus/source.json"
        evidence = json.loads(path.read_bytes())
        evidence["payload_sha256"] = sha256_digest(payload)
        path.write_bytes(readable_json_bytes(evidence))
        loaded = seed_processes(
            api, read_process_seed(directory), project_name="Fictional source seed", user=user
        )
        assert loaded.corpus is not None
        assert loaded.corpus.source_provenance is not None


RECORDED_COMMIT = "a" * 40
"""The source commit the project's corpus records from its first load."""
OTHER_COMMIT = "b" * 40
"""Another commit of the same source: a load from it would rewrite the documents' texts."""


@pytest.mark.mongo_integration
def test_a_load_from_another_source_commit_than_the_corpus_records_is_refused_unchanged(
    client: TestClient, tmp_path: Path
) -> None:
    """Spec (F158 part 2b, the orchestrator, 3 Nov): a load reads the source commit the
    project's corpus records before it imports, and refuses documents converted from another
    commit, naming both, so a reload never moves a permanent corpus to other texts unasked."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    first = seed_processes(
        api,
        read_process_seed(_seed(tmp_path / "recorded", RECORDED_COMMIT, all_records=False)),
        project_name="Fictional source seed",
        user=user,
    )
    assert first.corpus is not None
    other = read_process_seed(_seed(tmp_path / "other", OTHER_COMMIT, all_records=False))

    with pytest.raises(SeedingFailedError) as refused:
        seed_processes(api, other, project_name="Fictional source seed", user=user)

    assert RECORDED_COMMIT in refused.value.message
    assert OTHER_COMMIT in refused.value.message
    [corpus] = api.corpora(first.project_id)
    assert corpus.latest_version == first.corpus.corpus_version


@pytest.mark.mongo_integration
def test_a_load_moves_the_corpus_to_another_source_commit_only_when_asked(
    client: TestClient, tmp_path: Path
) -> None:
    """Spec (F158 part 2b): with `move_corpus_source`, the same load imports the documents and
    the corpus records the new commit; a reload from the commit it records needs no flag."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    seed_processes(
        api,
        read_process_seed(_seed(tmp_path / "recorded", RECORDED_COMMIT, all_records=False)),
        project_name="Fictional source seed",
        user=user,
    )
    other = read_process_seed(_seed(tmp_path / "other", OTHER_COMMIT, all_records=False))

    moved = seed_processes(
        api, other, project_name="Fictional source seed", user=user, move_corpus_source=True
    )
    again = seed_processes(api, other, project_name="Fictional source seed", user=user)

    assert moved.corpus is not None
    assert moved.corpus.source_provenance is not None
    assert OTHER_COMMIT in moved.corpus.source_provenance
    assert again.corpus is not None
    assert again.corpus.corpus_version == moved.corpus.corpus_version


@pytest.mark.mongo_integration
def test_a_move_that_changes_texts_waits_for_a_curators_merge_and_loads_only_the_corpus(
    client: TestClient, tmp_path: Path
) -> None:
    """Spec (Q-30, Q-115 (b); #201): a move that would change documents' texts proposes them
    as one corpus change set and stops, naming what it changes and its impact report, with
    the corpus unchanged; after a curator merges it, the same load records the new source
    and writes no items."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    first = seed_processes(
        api,
        read_process_seed(_seed(tmp_path / "recorded", RECORDED_COMMIT, all_records=False)),
        project_name="Fictional source seed",
        user=user,
    )
    assert first.corpus is not None
    other = read_process_seed(
        _seed(tmp_path / "other", OTHER_COMMIT, all_records=False, text="Fabelbach, corrected.")
    )

    with pytest.raises(SeedingFailedError) as waiting:
        seed_processes(
            api, other, project_name="Fictional source seed", user=user, move_corpus_source=True
        )

    with pytest.raises(SeedingFailedError) as still_waiting:
        seed_processes(
            api, other, project_name="Fictional source seed", user=user, move_corpus_source=True
        )

    assert "1 modified" in waiting.value.message
    assert "0 unchanged, 0 moved, 0 changed, 0 removed" in waiting.value.message
    assert still_waiting.value.message == waiting.value.message  # the same change set, once
    [corpus] = api.corpora(first.project_id)
    assert corpus.latest_version == first.corpus.corpus_version
    [proposed] = [
        word.rstrip(".")
        for word in waiting.value.message.split()
        if word.count("-") == 4 and len(word) > 30
    ]
    read = api.json("GET", f"/content/corpus-change-sets/{proposed}", query={"limit": "1"})
    assert isinstance(read, dict)
    api.json(
        "POST",
        f"/content/corpus-change-sets/{proposed}/merge",
        json_body={"reviewed_head": read["head"], "reason": "Fictional corrected source."},
    )

    moved = seed_processes(
        api, other, project_name="Fictional source seed", user=user, move_corpus_source=True
    )

    assert moved.layers == ()
    assert moved.corpus is not None
    assert moved.corpus.source_provenance is not None
    assert OTHER_COMMIT in moved.corpus.source_provenance


@pytest.mark.mongo_integration
def test_a_reload_from_the_recorded_source_applies_the_seeds_segmentation(
    client: TestClient, tmp_path: Path
) -> None:
    """Spec (D-7; Sol round 1, P1, 26 Nov): settings a seed adds to its corpus's segmentation,
    such as `segment_labels` (Johannes, 26 Nov 13:40), reach a corpus already loaded by a reload
    from the source commit it records: the load applies the seed's segmentation in a
    version-checked import, so the provenance it then records matches the corpus."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    first = seed_processes(
        api,
        read_process_seed(_seed(tmp_path / "before", RECORDED_COMMIT, all_records=False)),
        project_name="Fictional source seed",
        user=user,
    )
    base = json.loads((SEED_DIRECTORY / "corpus/segmentation.json").read_bytes())
    label = {"language": "de", "text": "Eintrag"}
    named = {**base, "segment_labels": {base["document_segment_type"]: [label]}}
    written = readable_json_bytes(named)
    seed = _seed(tmp_path / "after", RECORDED_COMMIT, all_records=False, segmentation=written)

    again = seed_processes(
        api, read_process_seed(seed), project_name="Fictional source seed", user=user
    )

    assert again.corpus is not None
    assert again.corpus.source_provenance is not None
    assert RECORDED_COMMIT in again.corpus.source_provenance
    corpora = api.json("GET", f"/projects/{first.project_id}/corpora")
    assert isinstance(corpora, list)
    [corpus] = corpora
    assert isinstance(corpus, dict)
    segmentation = corpus["segmentation"]
    assert isinstance(segmentation, dict)
    assert segmentation["segment_labels"] == named["segment_labels"]
