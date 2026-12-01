"""A start of the shipped Modelling mode is ready only with the entry it works on (F101): the
start preparation names the Thread's subject as the missing context and the binding that
fills it (F99), and with an entry bound nothing else holds the start back. Fictional data
only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.seeding import DmwApiClient
from tests.api.library_extraction import bind_library
from tests.api.routes.data.test_instance_data_routes import _ok
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

MODELLING_MODE: Final = "01a15806-d722-75c5-a78e-28ba8305c95a"
ANNOTATION_MODE: Final = "01a19cb5-642f-75be-9be3-20a90ebb1882"
ANNOTATE_THE_ENTRY: Final = "01a1a0df-4f92-7311-89c3-39c8e93fc9df"
"""The part both Annotation mode and Modelling mode nest (the sweep, 3 Nov)."""
PREPARE_THE_ENTRY: Final = "01a15806-d722-75c5-a78e-28bfc594d292"
SELECT_SIMILAR_EXAMPLES: Final = "01a159eb-e1b1-76d3-b59a-d054324eba18"
MATCH_EQUIVALENT_TERMS: Final = "01a15be9-5843-739a-a993-1f42b251e033"


def test_modelling_mode_waits_for_the_entry_and_is_ready_with_one(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    world = library_world
    library = seeded_library.library_project_id
    bindings = bind_library(world, library)
    api = DmwApiClient(TestClientTransport(world.client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    workflow = api.item_reference(library, MODELLING_MODE)
    assert bindings["subject"] is not None

    def prepared(bound: dict[str, JsonValue]) -> dict[str, JsonValue]:
        return _ok(
            world.client.post(
                f"/api/projects/{world.project_id}/threads/start-preparation",
                headers=world.headers,
                json={"workflow": workflow, "bindings": bound, "input_values": {}},
            )
        )

    # This world binds the extraction's roles, not the label list or the term properties
    # Modelling mode's later steps read: the start names them too (threads.md T-3a).
    unbound = {
        ("unbound_role", "annotation.annotate.labels"),
        ("unbound_role", "propose.term_properties"),
    }
    without = prepared({**bindings, "subject": None, "selection": []})
    assert without["ready"] is False
    assert set(_reasons(without)) == {("missing_context", "subject"), *unbound}
    inputs = without["inputs"]
    assert isinstance(inputs, list)
    bound = {item["name"]: item["binding"] for item in inputs if isinstance(item, dict)}
    assert bound["subject"] == "subject"
    with_entry = prepared(bindings)
    assert set(_reasons(with_entry)) == unbound
    # Started from that entry, the chooser offers Modelling mode before any pick (F123).
    offered = _ok(
        world.client.post(
            f"/api/projects/{world.project_id}/threads/start-workflows",
            headers=world.headers,
            json={"bindings": bindings},
        )
    )
    offered_workflows = offered["workflows"]
    assert isinstance(offered_workflows, list)
    assert workflow in offered_workflows
    annotation = api.item_reference(library, ANNOTATION_MODE)
    assert annotation in offered_workflows, "its first part reads the entry too"
    # These embed examples or terms first and read the entry only in a later step (Sol F123 S1).
    for later in (SELECT_SIMILAR_EXAMPLES, MATCH_EQUIVALENT_TERMS):
        assert api.item_reference(library, later) not in offered_workflows
    # The listing counts the steps the plan shows (TR-A2-09).
    listing = _ok(
        world.client.get(
            f"/api/projects/{world.project_id}/content/workflows", headers=world.headers
        )
    )
    listed = listing["workflows"]
    assert isinstance(listed, list)
    (modelling,) = [
        item for item in listed if isinstance(item, dict) and item["reference"] == workflow
    ]
    steps = with_entry["steps"]
    assert isinstance(steps, list)
    assert modelling["step_count"] == len(steps)
    # The listing says what it is for, by which Workflow lists group it (P-20, F123).
    assert modelling["theme"] == "https://w3id.org/hisqu/dmw/process#OntologyWork"
    assert modelling["name"] == "Modelling mode: annotate and model"
    _assert_named_in_german(
        world,
        library,
        api.item_reference(library, PREPARE_THE_ENTRY),
        api.item_reference(library, ANNOTATE_THE_ENTRY),
        workflow,
    )


def _assert_named_in_german(
    world: ApiWorld,
    library: str,
    prepare: str | None,
    part: str | None,
    workflow: str | None,
) -> None:
    # Asked in German (Accept-Language), it names Modelling mode in German, and so its parts
    # name it; a German search finds a German name; its own read names it in German too (P-21).
    # A part names the Workflows that run it: Annotation mode's part is the first part of both
    # Annotation mode and Modelling mode (P-13, F97; the sweep, 3 Nov).
    in_german = {**world.headers, "Accept-Language": "de-DE,de;q=0.9,en;q=0.5"}

    def german_listing(query: str | None = None) -> list[JsonValue]:
        params = {} if query is None else {"query": query}
        rows = _ok(
            world.client.get(
                f"/api/projects/{world.project_id}/content/workflows",
                headers=in_german,
                params=params,
            )
        )["workflows"]
        assert isinstance(rows, list)
        return rows

    by_reference = {item["reference"]: item for item in german_listing() if isinstance(item, dict)}
    assert by_reference[workflow]["name"] == "Modellierungsmodus: annotieren und modellieren"
    parents = by_reference[part]["part_of"]
    assert isinstance(parents, list)
    assert {parent["name"] for parent in parents if isinstance(parent, dict)} >= {
        "Annotationsmodus: den Eintrag annotieren",
        "Modellierungsmodus: annotieren und modellieren",
    }
    found = [item["reference"] for item in german_listing("vorbereiten") if isinstance(item, dict)]
    assert prepare in found
    # Its own words find it too, in a German list (Sol S3).
    found = [
        item["reference"] for item in german_listing("prepare entry") if isinstance(item, dict)
    ]
    assert prepare in found
    # The library's item listing names it in German too (Sol S-detail, one name everywhere).
    items = _ok(
        world.client.get(
            f"/api/projects/{library}/content/items",
            headers=in_german,
            params={"limit": 500},
        )
    )["items"]
    assert isinstance(items, list)
    assert "Den Eintrag vorbereiten" in [
        item["name"] for item in items if isinstance(item, dict) and item["reference"] == prepare
    ]
    read = _ok(world.client.get(f"/api/content/items/{workflow}", headers=in_german))
    assert read["name"] == "Modellierungsmodus: annotieren und modellieren"
    definition = read["definition"]
    assert isinstance(definition, dict)
    assert definition["name"] == "Modelling mode: annotate and model"


def _reasons(prepared: dict[str, JsonValue]) -> list[tuple[JsonValue, JsonValue]]:
    reasons = prepared["disabled_reasons"]
    assert isinstance(reasons, list)
    return [(reason["code"], reason["input"]) for reason in reasons if isinstance(reason, dict)]
