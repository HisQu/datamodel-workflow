"""`builtin:select_ontology_slice@1` in a Thread: the server runs it on the subject's text at
the bound model version and records the slice as the step's output (content D-19), and its
terms as cards, which the Data model view browses as the slice (F95)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import OntologyModuleContent
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.turn_entries import StepOutputPayload, ToolValueOutput
from tests.threads.process_support import Proposal, tool_step, use, workflow
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

EX: Final = "http://example.invalid/slice-step#"
MODEL: Final = f"""@prefix ex: <{EX}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:Person a owl:Class ; rdfs:label "person"@en .
ex:Cleric a owl:Class ; rdfs:subClassOf ex:Person ; rdfs:label "cleric"@en .
ex:Benefice a owl:Class ; rdfs:label "benefice"@en .
ex:Diocese a owl:Class ; rdfs:label "diocese"@en .
ex:holdsBenefice a owl:ObjectProperty ; rdfs:label "holds benefice"@en ;
    rdfs:domain ex:Person ; rdfs:range ex:Benefice .
ex:Lantern a owl:Class ; rdfs:label "lantern"@en .
"""


async def test_the_slice_step_selects_the_terms_the_entry_names(processes_world: World) -> None:
    world = processes_world
    proposal = Proposal(world)
    await proposal.add(OntologyModuleContent(kind="ontology_module", name="Slice", turtle=MODEL))
    step = await proposal.add(
        tool_step(
            "builtin:select_ontology_slice@1",
            name="Select the ontology slice",
            inputs={
                "text": {
                    "source": "selector",
                    "selector": {
                        "kind": "subject_text",
                        "version": 1,
                        "scope": "document",
                        "render": "plain",
                    },
                }
            },
        )
    )
    pipeline = await proposal.add(workflow([use("slice", step)]))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Select a slice",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="slice",
    )

    async def both_outputs() -> dict[str, object] | None:
        entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
        outputs: dict[str, object] = {
            e.payload.part: e.payload.output.value
            for e in entries
            if isinstance(e.payload, StepOutputPayload)
            and isinstance(e.payload.output, ToolValueOutput)
        }
        return outputs if {"slice", "terms"} <= outputs.keys() else None

    outputs = await wait_until(both_outputs, "the slice and its terms")
    text, cards = outputs.get("slice"), outputs.get("terms")

    # The fictional entry names a cleric, a diocese and a benefice; not a lantern.
    assert isinstance(text, str)
    assert "## Anchors" in text
    for term in ("ex:Cleric", "ex:Diocese", "ex:Benefice", "ex:Person", "ex:holdsBenefice"):
        assert term in text, term
    assert "ex:Lantern" not in text
    # The same terms as cards, by IRI.
    assert isinstance(cards, list)
    iris = {card["iri"] for card in cards if isinstance(card, dict)}
    assert {f"{EX}Cleric", f"{EX}Diocese", f"{EX}Benefice", f"{EX}holdsBenefice"} <= iris
    assert f"{EX}Lantern" not in iris
