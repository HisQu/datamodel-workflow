"""Selected fictional entries retain their identities in prompts and anchors."""

from __future__ import annotations

import asyncio
from functools import partial
from typing import TYPE_CHECKING

import pytest
from pydantic import TypeAdapter, ValidationError

from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.process import Selector, SelectorKind, StepContent, SubjectTextSelector
from dmw.content.public.project import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads import ThreadBindings
from dmw.threads.domain.turn_entries import OutputKind, TurnRequestedPayload
from dmw.threads.persistence.storage import ThreadsStorage
from dmw.threads.preparation.earlier_results import EarlierResults
from dmw.threads.preparation.selector_reads import SelectorReader
from dmw.threads.preparation.selector_values import SelectorValueReader
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from dmw.threads.services.mcp_calls.submissions import ActiveTurn
from dmw.threads.services.output_checks.annotations import AnnotationDraft
from dmw.threads.services.run_visibility import RunVisibility
from dmw.threads.services.turns.turn_access import TurnAccess
from tests.api.draft_support import parsed_draft
from tests.content.fictional_corpora import REGISTER_RECORDS
from tests.support import at
from tests.threads.fictional_threads import (
    ANNOTATION_PROMPT,
    LABELS,
    NO_SCREENING,
    annotation_step,
    one_step_workflow,
)
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _bindings(world: World) -> ThreadBindings:
    corpus = CollectionVersionRef.parse(world.bindings.corpus_version or "")
    imported = await world.content.corpora.import_documents(
        corpus_id=corpus.collection_id,
        request=CorpusImportRequest(
            records=REGISTER_RECORDS, mode=ImportMode.UPSERT, segmentation=None
        ),
        expected_version=corpus.commit,
        actor=world.host,
    )
    listing = await world.content.corpora.list_documents(imported.version, offset=0, limit=10)
    first, second = listing.documents[:2]
    return ThreadBindings.model_validate(
        {
            **world.bindings.model_dump(),
            "corpus_version": str(imported.version),
            "subject": str(first.reference),
            "selection": [str(first.reference), f"{second.reference}#head"],
        }
    )


async def test_catalogue_text_eligibility_matches_selector_rendering(world: World) -> None:
    """Spec: S2 ties each catalogue version to render's tool-input refusal."""
    version = CollectionVersionRef.parse(world.bindings.content_version)
    items = await world.content.project_content.list_items(version, offset=0, limit=10)
    labels = next(item.reference for item in items.items if item.kind is ProjectItemKind.LABEL_LIST)
    parameters: dict[SelectorKind, dict[str, JsonValue]] = {
        SelectorKind.SUBJECT_TEXT: {"scope": "document", "render": "plain"},
        SelectorKind.LABEL_LIST: {
            "label_list": {"version": str(labels)},
            "include_guidelines": False,
            "include_examples": "none",
        },
        SelectorKind.ONTOLOGY_TERMS: {
            "term_kinds": ["class"],
            "modules": [],
            "filter": "all",
            "render": "term_cards",
        },
        SelectorKind.COMPETENCY_QUESTIONS: {"tags": [], "include_sparql": False},
        SelectorKind.ITEM: {"item": {"version": str(labels)}},
        SelectorKind.FEW_SHOT_EXAMPLES: {
            "examples": {"source": "tags", "tags": ["fictional"]},
            "maximum_examples": 1,
            "include_notes": False,
        },
        SelectorKind.SOURCE_SCOPE: {"scope": {"corpus": "bound"}},
        SelectorKind.DERIVED_RECORDS: {
            "record_kind": "corpus-vectors/1",
            "documents_of": "candidates",
        },
    }
    storage = ThreadsStorage(world.connection, NO_SCREENING)
    access = TurnAccess(world.project_readers, storage, world.threads.results)
    reader = SelectorReader(
        world.content, EarlierResults(storage, access, RunVisibility(storage, None))
    )
    render = partial(reader.render, project_id=world.project_id, reader=world.host)
    subject = await reader.subject(world.bindings)
    for entry in ThreadsStepCatalogue().listing().selector_versions:
        selector = TypeAdapter(Selector).validate_python(
            {
                "kind": entry.kind.value,
                "version": entry.version,
                **parameters.get(entry.kind, {}),
            }
        )
        if entry.renders_text:
            await render(selector, world.bindings, subject)
        else:
            with pytest.raises(
                DmwError, match=f"Selector '{entry.kind}' is a tool input"
            ) as refused:
                await render(selector, world.bindings, subject)
            assert refused.value.code is ErrorCode.DEFINITION_INVALID


async def test_selection_validates_renders_both_entries_and_survives_a_fork(world: World) -> None:
    bindings = await _bindings(world)
    for selection in (
        (bindings.subject, bindings.subject),
        (bindings.subject, f"{bindings.subject}#head"),
        tuple(reversed(bindings.selection)),
    ):
        with pytest.raises(ValidationError):
            ThreadBindings.model_validate({**bindings.model_dump(), "selection": selection})
    assert "selection" not in world.bindings.model_dump()
    await world.threads.starts.check_bindings(world.project_id, bindings, reader=world.host)
    selector = SubjectTextSelector.model_validate(
        {
            "kind": "subject_text",
            "version": 1,
            "scope": "selection",
            "render": "plain",
        }
    )
    reader = SelectorReader(world.content)
    render = partial(reader.render, project_id=world.project_id, reader=world.host)
    subject = await reader.subject(bindings)
    rendered = await render(selector, bindings, subject)
    # Spec: run-view-polish, fault 7: the heading names the entry; its document's reference, as an
    # anchor names it, stands on its own line, never glued into the heading as one long token.
    first, second = (entry.document_reference for entry in await reader.selection(bindings))
    assert f"## Entry 1 \u00b7 1/1\nDocument: {first}\n" in rendered.levels[0]
    assert f"## Entry 2 \u00b7 1/2\nDocument: {second}\n" in rendered.levels[0]
    assert "[head] Imma Erfunden" in rendered.levels[0]
    assert "[subentry.2] 2. Asks for a dispensation" in rendered.levels[0]
    assert "Asks for protection" not in rendered.levels[0]
    assert rendered.references_read == bindings.selection
    units = await SelectorValueReader(world.content).render(
        selector, bindings, subject, project_id=world.project_id
    )
    assert isinstance(units.value, list)
    assert len(units.value) == 2
    bound = await reader.subject(world.bindings)
    fallback = await render(selector, world.bindings, bound)
    assert fallback.levels[0].count("## Entry") == 1
    proposal = Proposal(world)
    prompt = await proposal.add(ANNOTATION_PROMPT)
    labels = await proposal.add(LABELS)
    original = annotation_step(prompt, str(VersionRef.parse(labels).item_id), required=False)
    step = StepContent.model_validate_json(
        original.model_dump_json().replace('"scope":"document"', '"scope":"selection"')
    )
    pipeline = await proposal.add(one_step_workflow(await proposal.add(step), start="automatic"))
    version = await proposal.merge()
    bindings = bindings.model_copy(update={"content_version": str(version)})
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Selected entries",
        workflow=VersionRef.parse(pipeline),
        bindings=bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="selected",
    )
    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        prepared = await world.threads.runner.load(loaded.thread.thread_id)
        request = next(
            entry.payload
            for entry in prepared.path
            if isinstance(entry.payload, TurnRequestedPayload)
        )
        prompt_text = next(block.text for block in request.input if block.purpose == "step_prompt")
        assert "## Entry 1" in prompt_text
        assert "## Entry 2" in prompt_text
        assert request.expected_output.document == bindings.selection[0]
    fork = await world.threads.starts.fork(
        loaded.thread.thread_id,
        project_id=world.project_id,
        at_entry=1,
        title="Selected fork",
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=world.host,
        client_key="selected-fork",
    )
    assert fork.view.bindings.selection == bindings.selection
    missing = bindings.model_copy(
        update={"selection": (bindings.selection[0], f"{world.document}#missing")}
    )
    with pytest.raises(DmwError):
        await world.threads.starts.check_bindings(world.project_id, missing, reader=world.host)


async def test_both_submission_tools_anchor_in_either_document_and_report_outside_indices(
    world: World,
) -> None:
    bindings = await _bindings(world)
    first = bindings.selection[0]
    second = bindings.selection[1].split("#")[0]
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Selected evidence",
        workflow=world.workflow,
        bindings=bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="anchors",
    )
    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        turn_id = str(at(start, "turn_id"))
        socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
        await asyncio.sleep(0.2)
        active = await world.threads.tool_support.active_turn(
            loaded.thread.thread_id,
            AgentSessionKey.parse(str(at(start, "agent_session", "key"))),
        )
        assert active.request.versions_used.selection == bindings.selection
        drafts = [
            AnnotationDraft("head", "Ortwin Fabelmann", 1, "person", ""),
            AnnotationDraft("head", "Imma Erfunden", 1, "person", "", second),
        ]
        single = await world.threads.tool_support.submit_annotations(
            active, drafts[:1], document=None
        )
        assert single.output.documents == ()
        assert "documents" not in single.output.model_dump()
        # A later submission in the same turn adds to its output; a span it holds isn't doubled.
        output = (
            await world.threads.tool_support.submit_annotations(active, drafts, document=None)
        ).output
        assert output.document == first
        assert output.documents == tuple(sorted((first, second)))
        assert len(output.annotations) == 2
        assert output.annotations[1].segment == f"{second}#head"
        # A draft outside the selection is refused by its index; the others are recorded (TB3-03).
        outside = AnnotationDraft("subentry.1", "protection", 1, "person", "", second)
        repaired = await world.threads.tool_support.submit_annotations(
            active, [*drafts, outside], document=None
        )
        assert [at(item, "index") for item in repaired.refused] == [2]
        assert (repaired.added, repaired.output.annotations) == (2, output.annotations)
        with pytest.raises(DmwError) as refused:
            await world.threads.tool_support.submit_annotations(active, [outside], document=None)
        assert refused.value.code is ErrorCode.OUTPUT_INVALID
        assert at(dict(refused.value.details), "problems", 0, "index") == 0
        # Two submissions at once both reach the turn's output; an empty one keeps it (Sol S2, S5).
        shorter = [
            AnnotationDraft("head", "Ortwin", 1, "person", ""),
            AnnotationDraft("head", "Imma", 1, "person", "", second),
        ]
        submit = world.threads.tool_support.submit_annotations
        await asyncio.gather(*(submit(active, [draft], document=None) for draft in shorter))
        kept = await submit(active, [], document=None)
        assert (kept.added, kept.refused, len(kept.output.annotations)) == (0, (), 4)
        instance = ActiveTurn(
            active.turn,
            active.request.model_copy(
                update={
                    "expected_output": active.request.expected_output.model_copy(
                        update={"kind": OutputKind.INSTANCE_DATA}
                    ),
                }
            ),
        )
        turtle = 'entity:person <http://www.w3.org/2000/01/rdf-schema#label> "Fictional person" .'
        statements = parsed_draft(
            [
                {
                    "turtle": turtle,
                    "evidence": [
                        {"segment_path": "head", "quote": "Ortwin Fabelmann"},
                        {"segment_path": "head", "quote": "Imma Erfunden", "document": second},
                    ],
                }
            ]
        )
        result, _ = await world.threads.tool_support.instance_data.submit(
            instance, statements, document=None
        )
        assert result.document == first
        assert result.documents == output.documents
        bad = parsed_draft(
            [
                {
                    "turtle": turtle,
                    "evidence": [
                        {"segment_path": "subentry.1", "quote": "protection", "document": second}
                    ],
                }
            ]
        )
        with pytest.raises(DmwError) as refused:
            await world.threads.tool_support.instance_data.submit(instance, bad, document=None)
        assert at(dict(refused.value.details), "problems", 0, "line") == 1
