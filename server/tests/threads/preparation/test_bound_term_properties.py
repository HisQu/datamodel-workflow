"""Term properties bound as data (processes.md, As built: Bindings): one tool step whose
`ontology_terms@3` selector names no IRIs of its own gives term cards with the annotation
properties of the `dmw-term-properties/1` artifact the project binds. Replacing that
artifact changes the cards of the next Thread; the step and Workflow versions stay the
same. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.tools import parse_tool
from dmw.content.public.process import TERM_PROPERTIES_SCHEMA, ArtifactContent
from dmw.content.public.project import OntologyModuleContent
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.protocol.tool_turns import ToolRunRequest
from tests.content.process.test_process_item_formats import TOOL_FILE
from tests.support import at
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, tool_step, use, workflow

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.public.project import ItemContent
    from dmw.kernel.refs import CollectionVersionRef
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

EX: Final = "http://example.invalid/bindings#"
CUE: Final = f"{EX}cue"
"""The trigger property of one fictional corpus."""
HINT: Final = f"{EX}hint"
"""The trigger property of another."""
MODEL: Final = f"""@prefix ex: <{EX}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:cue a owl:AnnotationProperty .
ex:hint a owl:AnnotationProperty .
ex:Lantern a owl:Class ; rdfs:label "Lantern"@en ; ex:cue "lant." ; ex:hint "lamp" .
"""


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def _cards_tool() -> ItemContent:
    text = TOOL_FILE.replace('name = "expand_abbreviations"', 'name = "read_cards"')
    text = text.replace(
        '// [inputs.units]\n// accepts = ["text_units"]',
        '// [inputs.terms]\n// accepts = ["term_cards"]',
    )
    return parse_tool(text.encode()).content


def _term_properties(trigger: str) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Term properties",
            "media_type": "application/json",
            "schema": TERM_PROPERTIES_SCHEMA,
            "derived_from": [],
            "content": {"roles": {"trigger": [trigger]}},
        }
    )


def _terms_input(properties_item: str) -> JsonValue:
    return {
        "terms": {
            "source": "selector",
            "selector": {
                "kind": "ontology_terms",
                "version": 3,
                "term_kinds": ["class"],
                "modules": [],
                "filter": "all",
                "render": "term_cards",
                "annotation_properties_from": {"item": properties_item},
            },
        }
    }


async def _cards_of_a_new_thread(
    world: World,
    socket: FakeConnectorSocket,
    pipeline: str,
    version: CollectionVersionRef,
    key: str,
) -> tuple[list[JsonValue], tuple[str, ...]]:
    """The term cards the next tool turn gets, and the references its input read."""
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Read the cards",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key=key,
    )
    seen = len(socket.of_type("turn.start"))
    await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
    await socket.wait_for("turn.start", count=seen + 1)
    start = at(socket.of_type("turn.start")[seen], "payload")
    cards = ToolRunRequest.model_validate(at(start, "tool")).inputs["terms"].value
    assert isinstance(cards, list)
    entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=50)
    requested = next(e.payload for e in entries if isinstance(e.payload, ToolTurnRequestedPayload))
    return cards, requested.versions_used.inputs[0].references_read


def _annotations_of(cards: list[JsonValue]) -> object:
    (lantern,) = (card for card in cards if at(card, "iri") == f"{EX}Lantern")
    return at(lantern, "annotations")


async def test_the_bound_artifact_decides_the_card_properties_and_the_step_stays_the_same(
    world: World,
) -> None:
    proposal = Proposal(world)
    await proposal.add(
        OntologyModuleContent(kind="ontology_module", name="Fictional lanterns", turtle=MODEL)
    )
    properties = VersionRef.parse(await proposal.add(_term_properties(CUE)))
    tool = await proposal.add(_cards_tool())
    step = await proposal.add(tool_step(tool, inputs=_terms_input(str(properties.item_id))))
    pipeline = await proposal.add(workflow([use("cards", step)]))
    first_version = await proposal.merge()

    async with connected(world, features=[TOOL_RUNS]) as socket:
        cards, read = await _cards_of_a_new_thread(world, socket, pipeline, first_version, "one")
        assert _annotations_of(cards) == {CUE: [{"text": "lant.", "language": None}]}
        assert str(properties) in read

        rebinding = Proposal(world)
        await rebinding.replace(properties.item_id, _term_properties(HINT))
        second_version = await rebinding.merge()
        cards, read = await _cards_of_a_new_thread(world, socket, pipeline, second_version, "two")
        assert _annotations_of(cards) == {HINT: [{"text": "lamp", "language": None}]}
        assert str(properties) not in read, "the new artifact version is read, not the old"
        assert any(reference.startswith(str(properties.item_id)) for reference in read)
