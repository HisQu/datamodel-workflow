"""MVP 2's "Extract disclosures" runs end to end and states instance data. Johannes's D27 (26 Oct
2026, accepted): "Extract knowledge also doesnt make sense to be annotation"; spec row E2 of
v1-workflow-as-processes.md, W-13 and K-9. On the invented Fabelwerk chapter "Forschung und
Entwicklung", over the real API and MongoDB with the fake connector: the candidates tool step
hands its passages on; the extraction agent states the chapter's disclosures with the released
data model's terms through `submit_instance_data` alone, each statement with the passage that
says it; a participant reviews the statements and a curator accepts them. Fictional company,
people and figures only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from tests.api.library_extraction import connected_connector, finish_tool
from tests.api.routes.data.test_instance_data_routes import _problems, _statement
from tests.api.routes.threads.test_threads_routes import _rpc, _tool
from tests.api.threads_setup import _ok, accept_turn
from tests.e2e.acceptance_demo import (
    Demo,
    answer,
    attach,
    call,
    completed,
    finish_agent,
    input_text,
    last_result,
    requested,
    start_run,
)
from tests.e2e.test_seeded_workflows import _answer_without_change
from tests.seed.annual_reports_files import INTANGIBLES, SEED_DIRECTORY, fixture_document
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport
from tests.support import at, each
from tests.threads.tool_run_support import input_value

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

EXTRACT_DISCLOSURES: Final = "01a15428-d283-7ae9-bd4e-b3d64cd245b5"
CHAPTER: Final = "fabelwerk-2025-de/1.4"
"""Fabelwerk's management report on research and development, 2025."""
PREFIXES: Final = (
    f"@prefix ia: <{INTANGIBLES}> .\n@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
)
STATED: Final = (
    ("paragraph.1", "Fabelwerk", "entity:fabelwerk a ia:ReportingEntity ."),
    (
        "paragraph.2",
        "Im Geschäftsjahr 2025",
        "entity:report a ia:AnnualReport ; ia:reportingEntity entity:fabelwerk ;"
        " ia:fiscalYear 2025 .",
    ),
    (
        "paragraph.3",
        "aktivierten Entwicklungskosten",
        "entity:development a ia:CapitalisedDevelopmentCosts ; ia:heldBy entity:fabelwerk .",
    ),
    (
        "paragraph.3",
        "Die Zugänge zu den aktivierten Entwicklungskosten betrugen 640 Mio. €",
        "entity:additions a ia:QuantitativeDisclosure ; ia:about entity:development ;"
        ' ia:measure ia:Additions ; ia:amount 640.0 ; ia:unit "EUR" ; ia:scale 6 ;'
        " ia:forFiscalYear 2025 ; ia:inReport entity:report ; ia:inPart ia:ManagementReport .",
    ),
)
"""What the fake extraction agent states about the chapter with the released data model's
terms: each statement's segment, the quote that says it, and its Turtle. The figure is a flow,
so it carries its fiscal year (the data model's scope note on `ia:forFiscalYear`)."""


def test_extract_disclosures_records_the_reviewed_instance_data_as_knowledge_data(
    api_world: ApiWorld, tmp_path: Path
) -> None:
    demo = _seed_reports(api_world, tmp_path)
    workflow = demo.reference(EXTRACT_DISCLOSURES)
    with connected_connector(api_world) as connector:
        thread = start_run(demo, workflow, "Extract Fabelwerk's research chapter")
        found = attach(demo, thread, connector)
        assert at(found, "step_key") == "candidates.find"
        paragraphs = input_value(found, "paragraphs")
        assert isinstance(paragraphs, list)
        kept = [unit for unit in paragraphs if "Entwicklung" in str(at(unit, "text"))]
        finish_tool(connector, found, {"candidates": kept})
        tools = _extract(demo, connector, demo.next_start(connector))
        extracted = last_result(demo, thread)
        review = answer(demo, thread, "review_extraction", result=extracted, comment="Exact.")
        answer(demo, thread, "accept", choice="accept")
        _answer_without_change(demo, connector, thread)
        done = completed(demo, thread)

    asked = input_text(requested(demo, thread, "turn_requested", "extract"))
    assert "Die Zugänge zu den aktivierten Entwicklungskosten" in asked, "the candidates"
    assert "QuantitativeDisclosure" in asked, "the data model's terms as cards"
    assert "submit_instance_data" in tools
    assert not tools & {"submit_annotations", "propose_change_set"}, "it states, never edits"
    assert (at(extracted, "output_kind"), at(extracted, "model")) == (
        "instance_data",
        demo.latest(),
    )
    recorded = demo.get(f"/knowledge-data/extractions/{thread}/{review}")
    assert (at(recorded, "state"), at(recorded, "facts", "generation", "kind")) == (
        "accepted",
        "human_review",
    )
    assert at(recorded, "review") == {"thread_id": thread, "step_key": "accept"}
    statements = each(recorded, "instance_statements")
    evidence = [
        (at(span, "segment"), at(span, "quote"))
        for statement in statements
        for span in each(statement, "evidence")
    ]
    assert evidence == [(f"{demo.entry}#{path}", quote) for path, quote, _ in STATED]
    figure = [str(triple) for triple in each(statements, 3, "triples")]
    assert any(
        "/entities/additions> " in triple and f"<{INTANGIBLES}QuantitativeDisclosure>" in triple
        for triple in figure
    )
    assert any(f"<{INTANGIBLES}amount>" in triple and '"640.0"' in triple for triple in figure)
    assert at(done, "workflow") == workflow


def _seed_reports(world: ApiWorld, folder: Path) -> Demo:
    """`dmw-seed-processes --with-prepared` in a new project whose corpus holds the chapter, as
    "Ingest a report" would import it: its text, metadata and pre-split segments."""
    chapter = fixture_document(CHAPTER)
    record = {
        "key": chapter.key,
        "text": chapter.text,
        "metadata": chapter.metadata,
        "segments": chapter.segments,
    }
    documents = folder / "documents.jsonl"
    documents.write_text(compact_json_text(record) + "\n", encoding="utf-8")
    api = DmwApiClient(TestClientTransport(world.client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    seed = read_process_seed(SEED_DIRECTORY, with_prepared=True, corpus_documents=documents)
    report = seed_processes(api, seed, project_name="Fictional annual reports", user=user)
    assert report.corpus is not None
    corpus = report.corpus
    commit = corpus.corpus_version.split("@")[1]
    listing = _ok(
        world.client.get(
            f"/api/corpora/{corpus.corpus_id}/versions/{commit}/documents", headers=world.headers
        )
    )
    (entry,) = (
        str(at(document, "reference"))
        for document in each(listing, "documents")
        if at(document, "key") == CHAPTER
    )
    return Demo(world, api, report.project_id, corpus.corpus_version, entry)


def _extract(demo: Demo, connector: WebSocketTestSession, start: dict[str, JsonValue]) -> set[str]:
    """The extraction agent tries to declare a term of its own, which is refused, then states
    the chapter's disclosures (`STATED`) and finishes; the tools its turn was offered."""
    assert at(start, "step_key") == "extract"
    accept_turn(connector, start)
    listed = _rpc(demo.world, demo.token(start), "tools/list")
    tools = {str(at(tool, "name")) for tool in each(listed, "result", "tools")}
    new_term: list[JsonValue] = [
        _statement("ia:EmissionRights a owl:Class .", "paragraph.3", "Entwicklungskosten")
    ]
    refused = _tool(
        demo.world,
        demo.token(start),
        "submit_instance_data",
        {"prefixes": PREFIXES, "statements": new_term},
    )
    assert "never data model terms" in _problems(refused)
    statements: list[JsonValue] = [
        _statement(turtle, path, quote) for path, quote, turtle in STATED
    ]
    call(demo, start, "submit_instance_data", {"prefixes": PREFIXES, "statements": statements})
    finish_agent(connector, start, "Stated the company, its report, one asset and one figure.")
    return tools
