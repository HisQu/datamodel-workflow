"""The library's "Improve the segmentation" runs end to end in a project that pins the library
(the orchestrator, 14 Dec, on Johannes's "Segmentation should be done with the agent or
offered in guidance tho otherwise how is it ever going to be done proper?"): an upload of a
fictional order in § articles is one flat document by the project's rules; the person
switches the Run to "Improve the segmentation", a scripted agent proposes rules that cut the
articles, the documents are converted again with them, and the person's "merge" stores the
rules as the next version of the project's rules item and merges the import they cut, in the
same Run. The fake connector plays the converter with what it makes of the fixture
(server/tests/e2e/fixtures/segmentation-improvement.json, which tools/text-corpus's
test_segmentation_fixture.py keeps equal to the converter's output). Fictional data only."""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.json_forms import compact_json_text, readable_json_text
from tests.api.library_extraction import finish_tool, upload_output
from tests.api.threads_setup import accept_turn
from tests.e2e.acceptance_demo import (
    answer,
    as_object,
    completed,
    finish_agent,
    input_text,
    person_request,
    requested,
    run_step,
    step_outputs,
)
from tests.e2e.library_project import current_connector, pinned_project
from tests.support import at, each, through_entry
from tests.threads.tool_run_support import input_value

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

INGEST: Final = "01a17af9-081d-72ed-bd7f-bcf87be71537"
IMPROVE: Final = "01a275e4-8708-71c3-b1e1-e0a038681a91"
FIXTURE: Final[dict[str, JsonValue]] = json.loads(
    (Path(__file__).parent / "fixtures/segmentation-improvement.json").read_text(encoding="utf-8")
)
FILE: Final = str(FIXTURE["file"])
TEXT: Final = str(FIXTURE["text"])
RULES: Final = FIXTURE["proposed_rules"]
POOR: Final = (
    "## Conversion of the upload\n\n1 of 1 files made 1 documents.\n\n"
    "The segments look poor: the rules found little of the text's structure.\n\n"
    f"### Text sample (the opening of {FILE})\n\n```text\n{TEXT}\n```\n"
)
EMPTY_SEGMENTATION: Final[dict[str, JsonValue]] = {
    "document_segment_type": "document",
    "format": "dmw-segmentation/1",
    "rules": {},
}
REPLY: Final = (
    "Each article opens with a line that starts with § and its number, so articles are now a "
    "level above the paragraphs, and the title before the first article is a preamble.\n\n"
    f"```json\n{readable_json_text(RULES)}\n```"
)


def test_improve_the_segmentation_merges_the_proposed_rules_and_the_import_they_cut(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    # A corpus of its own: a segmented import must leave the demo corpus's stored documents,
    # segmented another way, as they are, which the server refuses.
    created = demo.post(
        f"/projects/{demo.project_id}/corpora",
        {"name": "Fictional guild orders", "segmentation": EMPTY_SEGMENTATION},
    )
    corpus = str(at(created, "corpus_id"))
    rules_before = project.own("segmentation_rules")
    with current_connector(library_world) as connector:
        uploaded = library_world.client.post(
            f"/api/corpora/{corpus}/source-imports",
            params={"workflow": project.library_reference(INGEST)},
            headers={**library_world.headers, "content-type": "application/x-tar"},
            content=_tar({FILE: TEXT.encode()}),
        )
        assert uploaded.status_code == 200, uploaded.text
        convert = demo.next_start(connector)
        thread = str(at(convert, "thread_id"))
        flat = _import(library_world, convert, list(each(FIXTURE, "flat")))
        finish_tool(connector, convert, {"corpus": flat, "findings": POOR})
        person_request(demo, thread, "check_findings")
        last = through_entry(demo.get(f"/threads/{thread}"))
        improve = project.library_reference(IMPROVE)
        demo.post(
            f"/threads/{thread}/workflow-actions",
            {"event": "started", "workflow": improve, "expected_last_entry_number": last},
        )
        run_step(demo, thread, "propose_rules")
        propose = demo.next_start(connector)
        assert at(propose, "step_key") == "propose_rules"
        accept_turn(connector, propose)
        finish_agent(connector, propose, REPLY)
        stage = demo.next_start(connector)
        assert at(stage, "step_key") == "stage_rules"
        current = as_object(input_value(stage, "rules"))
        staged: JsonValue = {
            **current,
            "content": {**as_object(current["content"]), "content": RULES},
        }
        finish_tool(connector, stage, {"rules": staged})
        again = demo.next_start(connector)
        assert at(again, "step_key") == "convert_documents"
        assert at(input_value(again, "rules"), "content", "content") == RULES
        improved = _import(library_world, again, list(each(FIXTURE, "improved")))
        finish_tool(connector, again, {"corpus": improved, "findings": "1 of 1 files made 1."})
        person_request(demo, thread, "check_findings")
        answer(demo, thread, "check_findings", choice="merge", comment="The articles are right.")
        done = completed(demo, thread)

    assert at(done, "workflow") == improve
    sent = input_text(requested(demo, thread, "turn_requested", "propose_rules"))
    assert "§ 1 Name" in sent, "the agent reads the text sample the findings carried over"
    rules = step_outputs(demo, thread, "stage_rules")["result"]
    assert (
        at(demo.get(f"/content/change-sets/{at(rules, 'change_set_id')}"), "change_set", "state")
        == "merged"
    )
    assert project.own("segmentation_rules") != rules_before, "the rules item's next version"
    assert at(step_outputs(demo, thread, "merge")["merged"], "value") == "merged"
    proposal = step_outputs(demo, thread, "convert_documents")["result"]
    view = demo.get(f"/content/corpus-change-sets/{at(proposal, 'change_set_id')}")
    assert at(view, "change_set", "state") == "merged"
    latest = str(at(demo.get(f"/corpora/{corpus}"), "latest_version")).split("@")[1]
    listed = demo.get(f"/corpora/{corpus}/versions/{latest}/documents")
    assert FILE in {str(at(document, "key")) for document in each(listed, "documents")}
    workflow = at(demo.get(f"/threads/{thread}"), "facts", "projection", "workflow")
    assert at(workflow, "outcome", "state") == "satisfied", workflow


def _import(world: ApiWorld, start: dict[str, JsonValue], records: list[object]) -> JsonValue:
    """The converter's documents, with their segment trees, as its `corpus` output."""
    lines = "".join(compact_json_text(record) + "\n" for record in records)
    uploaded = upload_output(world, start, "corpus", lines.encode())
    segmentation: JsonValue = {**EMPTY_SEGMENTATION, "source": "input"}
    return {"documents": uploaded, "document_count": len(records), "segmentation": segmentation}


def _tar(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for name, content in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
    return buffer.getvalue()


RUNS: Final = {
    IMPROVE: test_improve_the_segmentation_merges_the_proposed_rules_and_the_import_they_cut,
}
"""Each library Workflow the tests here run, with the test that runs it."""
