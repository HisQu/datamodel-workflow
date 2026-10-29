"""M3-9-C4: omit incompatible examples before replay, and finish compatible imports."""

from __future__ import annotations

from copy import deepcopy
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import PromptContent
from dmw.seeding import DmwApiClient, SeedReport, read_process_seed, seed_processes
from dmw.seeding.command import _report_text
from dmw.seeding.document_versions import documents_of, load_documents
from dmw.seeding.saved_run_seeding import seed_saved_runs
from dmw.seeding.saved_runs import export_saved_run, recorded_change_set
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient


@pytest.mark.mongo_integration
@pytest.mark.parametrize("incompatibility", ["text", "missing"])
def test_incompatible_runs_are_reported_without_replay_and_later_runs_import(
    client: TestClient, incompatibility: str
) -> None:
    """Spec: M3-9-C4 permits explicit omissions; a text mismatch or missing document
    must not replay the example's changes or prevent subsequent compatible imports."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    seeded = seed_processes(
        api, read_process_seed(SEED_DIRECTORY), project_name="Fictional compatibility", user=user
    )
    assert seeded.corpus is not None
    corpus = seeded.corpus
    corpus_id, commit = corpus.corpus_version.split("@")
    page = api.json("GET", f"/corpora/{corpus_id}/versions/{commit}/documents")
    assert isinstance(page, dict)
    assert isinstance(page["documents"], list)
    first = page["documents"][0]
    assert isinstance(first, dict)
    started = api.json(
        "POST",
        f"/projects/{seeded.project_id}/threads",
        json_body={
            "title": "Read a fictional entry",
            "workflow": None,
            "bindings": {
                "content_version": api.project_content(seeded.project_id).latest_version,
                "corpus_version": corpus.corpus_version,
                "subject": first["reference"],
            },
            "settings": None,
            "client_request_id": "compatibility-example",
        },
    )
    assert isinstance(started, dict)
    compatible = export_saved_run(api, str(started["thread_id"]))
    thread = deepcopy(compatible.thread)
    documents = thread["documents"]
    assert isinstance(documents, list)
    assert isinstance(documents[0], dict)
    key = str(documents[0]["key"])
    if incompatibility == "text":
        documents[0]["text_sha256"] = "sha256:" + "0" * 64
    else:
        documents[0]["key"] = key = "absent-fictional-key"
    thread["title"] = "An incompatible example"
    proposed = api.propose_change_set(
        seeded.project_id,
        "Changes from an incompatible example",
        [
            {
                "operation": "create",
                "content": PromptContent(
                    kind="prompt", name="Historical prompt", text="A fictional prompt."
                ).model_dump(mode="json"),
            }
        ],
    )
    change_set = recorded_change_set(api, proposed.change_set.change_set_id)
    incompatible = compatible.model_copy(update={"thread": thread, "change_sets": (change_set,)})

    runs = (incompatible, compatible)
    recorded = [document for run in runs for document in documents_of(run.thread)]
    loaded = load_documents(api, corpus.corpus_version, recorded)
    reports = seed_saved_runs(api, seeded.project_id, runs, loaded=loaded)

    omitted, imported = reports
    assert omitted.thread_id is None
    assert omitted.change_sets_replayed == 0
    assert omitted.omitted_reason is not None
    assert key in omitted.omitted_reason
    assert ("text differs" if incompatibility == "text" else "missing") in omitted.omitted_reason
    assert imported.thread_id is not None
    assert imported.omitted_reason is None
    assert not any(
        entry.title == change_set.replay_title
        for entry in api.change_sets(seeded.project_id, state="open")
    )
    shown = _report_text(
        "Fictional compatibility",
        SeedReport(
            project_id=seeded.project_id,
            project_created=False,
            curated_kinds_added=(),
            corpus=corpus,
            layers=(),
            saved_runs=reports,
        ),
    )
    assert f"OMITTED: {omitted.omitted_reason}" in shown
    assert f"Thread {imported.thread_id}" in shown
