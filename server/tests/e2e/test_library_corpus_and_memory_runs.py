"""The library's corpus and memory Workflows run end to end in a project that pins the library
(`library_project.py`; Johannes, 2 Nov 2026: "Ok but only if the processes that are up now
already proofed to work"): ingesting uploaded text documents and importing an uploaded document
records file, each merged in its Run as the curator's answer asks; embedding the corpus once;
keeping a memory, reviewing one an agent proposed, and the memory cleanup. Each test starts
the Workflow as the web app or the server does, runs every step with the fake connector over
the real API, answers as the person where a step asks one, and checks each step's output
against its definition. Fictional data only."""

from __future__ import annotations

import base64
import hashlib
import io
import tarfile
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.json_forms import compact_json_text, jcs_text
from tests.api.library_extraction import finish_tool, upload_output
from tests.api.routes.threads.test_threads_routes import _started_turn, _tool
from tests.api.threads_setup import accept_turn
from tests.e2e.acceptance_demo import (
    answer,
    attach,
    completed,
    finish_agent,
    payload_of,
    person_request,
    step_outputs,
)
from tests.e2e.library_project import (
    current_connector,
    declared_outputs,
    pinned_project,
    recorded_kinds,
)
from tests.support import at, each, workflow_of
from tests.threads.tool_run_support import input_value

if TYPE_CHECKING:
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld
    from tests.e2e.acceptance_demo import Demo
    from tests.e2e.library_project import PinnedProject

pytestmark = pytest.mark.mongo_integration

INGEST: Final = "01a17af9-081d-72ed-bd7f-bcf87be71537"
RECORDS: Final = "01a158ba-bbf0-767c-a4e1-ec33b3e319bf"
KEEP: Final = "01a17d13-e68d-74dd-9105-661253d469cb"
REVIEW: Final = "01a17d13-e68d-74dd-9105-661365e150cf"
CLEANUP: Final = "01a15e24-f3b2-7638-abb1-6ef55805c9a1"
EMBED: Final = "01a19dc1-de58-7f4d-80bb-8812f9567b86"
VECTORS: Final = "corpus-vectors/1"
ENCODER: Final[dict[str, JsonValue]] = {"encoder": "fictional", "dimension": 2}
"""What the fake encoder says made its records: their identity."""
LETTER: Final = "Ortwin Fabelmann, cleric, asks again.\n1. For a benefice in Nirgendwo."
PASSAGE: Final = "Dates before 1582 follow the Julian calendar in this fictional register."
QUOTE: Final = "follow the Julian calendar"


def test_ingest_text_documents_merges_the_uploaded_documents_on_the_curators_answer(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """A curator uploads a folder as the corpus's upload source, naming the library's Workflow;
    the server starts it on the new commit, as on the live server, and it goes live on the
    host's connector. Her answer "merge" merges the import in the same Run: the corpus's
    latest version holds the letter and the Run's goal is met (Johannes, 14 Dec: "it did not
    lead to ready to use documents and segmentation in the process schema run")."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    corpus = demo.corpus_version.split("@")[0]
    findings = "1 file became 1 document; segments: head 1, subentry 1."
    with current_connector(library_world) as connector:
        uploaded = library_world.client.post(
            f"/api/corpora/{corpus}/source-imports",
            params={"workflow": project.library_reference(INGEST)},
            headers={**library_world.headers, "content-type": "application/x-tar"},
            content=_tar({"letters/ortwin-2.txt": LETTER.encode()}),
        )
        assert uploaded.status_code == 200, uploaded.text
        convert = demo.next_start(connector)
        assert at(convert, "step_key") == "convert_documents"
        thread = str(at(convert, "thread_id"))
        sent = input_value(convert, "rules")
        assert at(sent, "ref") == project.own("segmentation_rules"), "the bound rules"
        imported = _corpus_import(library_world, convert, [("letters/ortwin-2.txt", LETTER)])
        finish_tool(connector, convert, {"corpus": imported, "findings": findings})
        asked = person_request(demo, thread, "check_findings")
        answer(demo, thread, "check_findings", choice="merge", comment="One letter, as uploaded.")
        done = completed(demo, thread)

    commit = str(uploaded.json()["commit"])
    bindings = at(demo.get(f"/threads/{thread}"), "facts", "bindings")
    assert str(at(bindings, "source_version")).endswith(f"@{commit}"), "the uploaded commit"
    outputs = step_outputs(demo, thread, "convert_documents")
    assert recorded_kinds(outputs) == declared_outputs(INGEST, "convert_documents") | {
        "result": "change_set"
    }
    proposal = outputs["result"]
    assert at(proposal, "collection") == "corpus", "an import into the Thread's corpus"
    view = demo.get(f"/content/corpus-change-sets/{at(proposal, 'change_set_id')}")
    assert _changes(view) == {("added", "letters/ortwin-2.txt", len(LETTER))}, "the letter"
    assert (at(view, "counts", "removed"), at(view, "counts", "unchanged")) == (0, 1), (
        "an upsert keeps the corpus's entry"
    )
    shown = [at(given, "value") for given in each(asked, "inputs")]
    assert outputs["findings"] in shown, "the person checks the findings"
    assert at(outputs["findings"], "value") == findings
    assert proposal in shown, "and the proposed import"
    assert at(done, "workflow") == project.library_reference(INGEST)
    _merged_in_the_run(demo, thread, proposal, corpus, {"letters/ortwin-2.txt"})


def test_uploaded_document_records_run_as_their_import_and_the_answer_names_the_run(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """A curator uploads one document records file, naming the library's records Workflow: the
    upload's answer names the Run it started (M2-2), whose built-in step proposes the records
    as they are, an upsert into the corpus, with no connector online; her answer "merge"
    merges it in the same Run, again on the server. A later
    upload of documents into that corpus is refused, naming both kinds (D1 (a): one import
    Workflow per corpus)."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    corpus = demo.corpus_version.split("@")[0]
    # Neither is the corpus's entry 1/1, which an upsert keeps.
    records = [("2/1", "Ortwin Fabelmann, cleric."), ("2/2", "Hiltrud Erdacht, nun.")]
    lines = "".join(
        compact_json_text({"key": key, "text": text, "metadata": {}}) + "\n"
        for key, text in records
    )
    upload = f"/api/corpora/{corpus}/source-imports"
    headers = {**library_world.headers, "content-type": "application/x-tar"}
    # No connector is online: the server runs the built-in step (processes.md P-3).
    uploaded = library_world.client.post(
        upload,
        params={"workflow": project.library_reference(RECORDS)},
        headers=headers,
        content=_tar({"records/register.jsonl": lines.encode()}),
    )
    assert uploaded.status_code == 200, uploaded.text
    thread = str(uploaded.json()["thread_id"])
    answer(demo, thread, "check_import", choice="merge", comment="Two entries, as uploaded.")
    done = completed(demo, thread)

    assert uploaded.json()["run_failure"] is None
    outputs = step_outputs(demo, thread, "import_records")
    assert recorded_kinds(outputs) == declared_outputs(RECORDS, "import_records") | {
        "result": "change_set"
    }
    assert at(outputs["result"], "collection") == "corpus"
    view = demo.get(f"/content/corpus-change-sets/{at(outputs['result'], 'change_set_id')}")
    title = f"Import document records ({len(records)} documents)"
    assert at(view, "change_set", "title") == title, "the step's proposal, with its count"
    assert _changes(view) == {("added", key, len(text)) for key, text in records}
    assert at(view, "counts", "unchanged") == 1, "an upsert keeps the corpus's entry"
    assert at(done, "workflow") == project.library_reference(RECORDS)
    _merged_in_the_run(demo, thread, outputs["result"], corpus, {key for key, _ in records})

    documents = library_world.client.post(
        upload, headers=headers, content=_tar({"letters/ortwin-2.txt": LETTER.encode()})
    )
    assert documents.status_code == 409, documents.text
    assert at(documents.json(), "code") == "import_kind_mismatch"
    assert at(documents.json(), "details") == {
        "upload_kind": "documents",
        "workflow_kind": "document_records",
    }


def test_keep_a_memory_keeps_the_persons_passages_at_once(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    entry = _passage(library_world)
    passages = compact_json_text([{"entry": entry, "quote": QUOTE}])
    thread = project.start(
        KEEP, "Keep the calendar", passages=passages, origin=demo.world.thread_id
    )
    asked = person_request(demo, thread, "keep")
    assert passages in [at(given, "value", "value") for given in each(asked, "inputs")]
    memory: JsonValue = {
        "title": "Julian dates",
        "note": "Convert only on export.",
        "sources": [{"entry": entry, "quote": QUOTE}],
    }
    kept = answer(demo, thread, "keep", memory=memory)
    done = completed(demo, thread)

    result = payload_of(demo, thread, kept)["result"]
    assert at(result, "value_kind") == "memory", "the keep step gives the memory it kept"
    memory_id = str(at(result, "value"))
    (listed,) = (item for item in _memories(demo) if at(item, "memory_id") == memory_id)
    assert (at(listed, "title"), at(listed, "state")) == ("Julian dates", "active")
    assert at(listed, "sources", 0, "text") == QUOTE
    assert at(done, "workflow") == project.library_reference(KEEP)


def test_review_memories_confirms_the_memory_an_agent_proposed(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """The person's policy asks to confirm what their agent saves; the agent saves one in its
    turn, and the server starts the project's "Review memories" for it."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    demo.world.client.patch(
        "/api/accounts/users/me/preferences",
        headers=demo.world.headers,
        json={"personal_memory_policy": "confirm"},
    ).raise_for_status()
    with current_connector(library_world) as connector:
        start = _started_turn(library_world, connector)
        accept_turn(connector, start)
        entry = _passage(library_world)
        saved = _tool(
            library_world,
            str(at(start, "mcp", "token")),
            "save_memory",
            {
                "title": "Julian dates",
                "reason": "Use the right calendar in later turns.",
                "sources": [{"entry": entry, "quote": QUOTE}],
            },
        )
        assert at(saved, "structuredContent", "state") == "proposed", saved
        finish_agent(connector, start, "Saved a memory for you to confirm.")
    memory_id = str(at(saved, "structuredContent", "memory_id"))
    thread = _run_of(project, REVIEW)
    asked = person_request(demo, thread, "review")
    shown = [at(given, "value") for given in each(asked, "inputs")]
    assert [(at(value, "value_kind"), at(value, "value")) for value in shown] == [
        ("memory", memory_id)
    ], "the proposed memory"
    decision = answer(demo, thread, "review", choice="confirm", comment="Right.")
    done = completed(demo, thread)

    (listed,) = (item for item in _memories(demo) if at(item, "memory_id") == memory_id)
    assert at(listed, "state") == "active", "confirmed, so the agents read it"
    assert payload_of(demo, thread, decision)["choice"] == "confirm", "its decision"
    assert at(done, "workflow") == project.library_reference(REVIEW)


def test_clean_up_memories_runs_the_four_cleanup_tools_and_asks_the_owners(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    thread = project.start(CLEANUP, "Clean up memories")
    flagged = step_outputs(demo, thread, "flag")
    asked = person_request(demo, thread, "ask")
    assert [at(given, "value") for given in each(asked, "inputs")] == [flagged["report"]], (
        "the owners see what was flagged"
    )
    answer(demo, thread, "ask", choice="done")
    done = completed(demo, thread)

    for step_key in ("flag", "retire", "expire", "purge"):
        outputs = step_outputs(demo, thread, step_key)
        assert recorded_kinds(outputs) == declared_outputs(CLEANUP, step_key), step_key
    assert at(done, "workflow") == project.library_reference(CLEANUP)


def test_embed_the_corpus_encodes_each_entry_once_and_publishes_the_vectors(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """The corpus's one entry has no vectors: a Run gives the expand step that entry's document
    (`corpus_documents@1`, F162; the tool reads its head and subentry from it), the encoder
    makes the entry's record, and the vectors are published complete. A second Run on the same
    corpus version finds every entry encoded and gives nothing to expand (Johannes, 2 Nov 2026:
    "done already and in bulk and marked as completed")."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        first, expanded = _embed(project, connector, "Embed the corpus", [demo.entry])
        second, expanded_again = _embed(project, connector, "Embed the corpus again", [])

    assert (expanded, expanded_again) == (1, 0), "the entry's one document, then none"
    for step_key in ("expand", "index", "publish"):
        outputs = step_outputs(demo, first, step_key)
        assert recorded_kinds(outputs) == declared_outputs(EMBED, step_key), step_key
    for thread in (first, second):
        publication = at(step_outputs(demo, thread, "publish")["publication"], "value")
        assert str(publication).startswith("Complete: all 1 documents"), publication


def _embed(
    project: PinnedProject, connector: WebSocketTestSession, title: str, encoded: list[str]
) -> tuple[str, int]:
    """A Run of "Embed the corpus" in which the fake encoder makes one record for each document
    of `encoded`; the Run and how many documents its expand step was given."""
    demo = project.demo
    thread = project.start(EMBED, title)
    expand = attach(demo, thread, connector)
    assert at(expand, "step_key") == "expand"
    scope = input_value(expand, "units")
    assert at(scope, "scope") == {
        "kind": "corpus_documents",
        "segments": ["head", "subentry"],
        "without_records": VECTORS,
    }, "the library step asks for the documents without vectors, as heads and subentries"
    units = at(scope, "unit_count")
    assert isinstance(units, int)
    manifest: dict[str, JsonValue] = {"format": "expanded-units/1", "unit_count": units}
    expanded: dict[str, JsonValue] = {
        "kind": "expanded-units/1",
        "digest": _digest(manifest),
        "manifest": manifest,
    }
    finish_tool(connector, expand, {"expanded": [], "expanded_file": expanded})
    encode = demo.next_start(connector)
    assert at(encode, "step_key") == "index"
    assert input_value(encode, "expanded") == expanded, "the expanded units"
    header = {"format": "dmw-derived-records/1", "kind": VECTORS, "identity": ENCODER}
    lines = [header] + [
        {"document": document, "data": base64.b64encode(f"vector of {document}".encode()).decode()}
        for document in encoded
    ]
    content = "".join(compact_json_text(line) + "\n" for line in lines).encode()
    vectors: JsonValue = {
        "kind": VECTORS,
        "identity": ENCODER,
        "records": upload_output(demo.world, encode, "vectors", content),
        "record_count": len(encoded),
    }
    finish_tool(connector, encode, {"vectors": vectors})
    done = completed(demo, thread)
    assert at(done, "workflow") == project.library_reference(EMBED)
    return thread, units


def _digest(manifest: JsonValue) -> str:
    """Derived data's identity: the digest of its manifest's canonical JSON."""
    return "sha256:" + hashlib.sha256(jcs_text(manifest).encode()).hexdigest()


def _corpus_import(
    world: ApiWorld, start: dict[str, JsonValue], documents: list[tuple[str, str]]
) -> JsonValue:
    """The documents a tool made, uploaded as its `corpus` output's JSON Lines file."""
    lines = "".join(
        compact_json_text({"key": key, "text": text, "metadata": {}}) + "\n"
        for key, text in documents
    )
    uploaded = upload_output(world, start, "corpus", lines.encode())
    return {"documents": uploaded, "document_count": len(documents), "segmentation": None}


def _merged_in_the_run(
    demo: Demo, thread: str, proposal: JsonValue, corpus: str, keys: set[str]
) -> None:
    """The Run's merge step merged its import `proposal`: the change set is merged, the
    corpus's latest version lists the documents, and the Run's goal (`change_set_merged`) is
    met."""
    assert at(step_outputs(demo, thread, "merge")["merged"], "value") == "merged"
    view = demo.get(f"/content/corpus-change-sets/{at(proposal, 'change_set_id')}")
    assert at(view, "change_set", "state") == "merged"
    latest = str(at(demo.get(f"/corpora/{corpus}"), "latest_version")).split("@")[1]
    listed = demo.get(f"/corpora/{corpus}/versions/{latest}/documents")
    assert keys <= {str(at(document, "key")) for document in each(listed, "documents")}
    workflow = at(demo.get(f"/threads/{thread}"), "facts", "projection", "workflow")
    assert at(workflow, "outcome", "state") == "satisfied", workflow


def _changes(view: dict[str, JsonValue]) -> set[tuple[str, str, int]]:
    """A corpus change set's document changes: change, key and characters."""
    return {
        (
            str(at(document, "change")),
            str(at(document, "key")),
            int(str(at(document, "characters"))),
        )
        for document in each(view, "documents")
    }


def _tar(files: dict[str, bytes]) -> bytes:
    """A folder of local files as the upload takes it."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for name, content in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
    return buffer.getvalue()


def _passage(world: ApiWorld) -> str:
    """A message in the world's Thread that holds the passage; its entry."""
    posted = world.client.post(
        f"/api/threads/{world.thread_id}/messages",
        json={"text": PASSAGE, "client_message_id": "julian-dates"},
        headers=world.headers,
    )
    assert posted.status_code == 201, posted.text
    return f"{world.thread_id}#{posted.json()['number']}"


def _memories(demo: Demo) -> list[JsonValue]:
    listed = demo.world.client.get(
        f"/api/projects/{demo.project_id}/memories", headers=demo.world.headers
    )
    assert listed.status_code == 200, listed.text
    body: list[JsonValue] = listed.json()
    return body


def _run_of(project: PinnedProject, workflow_item: str) -> str:
    """The project's one Run of the library Workflow."""
    demo = project.demo
    listed = demo.world.client.get(
        f"/api/projects/{demo.project_id}/threads", headers=demo.world.headers
    )
    assert listed.status_code == 200, listed.text
    reference = project.library_reference(workflow_item)
    (thread,) = (
        str(at(line, "thread_id"))
        for line in listed.json()
        if workflow_of(demo.get(f"/threads/{at(line, 'thread_id')}")) == reference
    )
    return thread


RUNS: Final = {
    INGEST: test_ingest_text_documents_merges_the_uploaded_documents_on_the_curators_answer,
    RECORDS: test_uploaded_document_records_run_as_their_import_and_the_answer_names_the_run,
    KEEP: test_keep_a_memory_keeps_the_persons_passages_at_once,
    REVIEW: test_review_memories_confirms_the_memory_an_agent_proposed,
    CLEANUP: test_clean_up_memories_runs_the_four_cleanup_tools_and_asks_the_owners,
    EMBED: test_embed_the_corpus_encodes_each_entry_once_and_publishes_the_vectors,
}
"""Each library Workflow the tests here run, with the test that runs it."""
