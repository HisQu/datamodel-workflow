"""Spec: T-1c/P-21: German choices, tools and input labels use the existing display path."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
from pydantic import ValidationError

from dmw.api.routes.content.project_content.process_listing_bodies import (
    StepListingBody,
    WorkflowListingEntryBody,
)
from dmw.api.routes.content.project_content.project_bodies import ItemVersionBody
from dmw.content.process.declarations.model import WorkflowInputDeclaration
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.declarations.workflow_declarations import WorkflowDeclarations
from dmw.content.process.definition_files import parse_definition, serialise_definition
from dmw.content.process.steps import StepContent
from dmw.content.process.tools import ToolContent, parse_tool, serialise_tool
from dmw.content.process.translations import Translation
from dmw.content.services.process.process_listing import (
    StepListing,
    StepListingEntry,
    WorkflowListingEntry,
)
from tests.content.process.graph.process_shape_cases import HEAD, graph_of, new_version
from tests.content.process.test_process_item_formats import TOOL_FILE
from tests.content.process.test_vocabulary_types import LIMITS

ITEMS = Path(__file__).parents[3] / "seed/library/items"


@pytest.mark.parametrize(("language", "expected"), [("de-AT", {"done": "Fertig"}), ("fr", None)])
def test_choice_display_preserves_source_keys_and_labels(
    language: str, expected: dict[str, str] | None
) -> None:
    # Spec: T-1c item 1: Done is German in German UI; unavailable languages fall back.
    stored = parse_definition((ITEMS / "steps/keep-or-retire-stale-memories.json").read_bytes())
    canonical = serialise_definition(stored.item_id, stored.content, LIMITS)
    body = ItemVersionBody.of(new_version(stored.content), language)
    assert body.choice_labels == expected
    assert body.definition == stored.content
    assert json.loads(canonical)["response"]["options"] == [{"key": "done", "label": "Done"}]


def test_tool_translation_round_trips_in_header_and_reaches_item_and_graph() -> None:
    # Spec: T-1c item 3: approval and details read the exact tool item's translated description.
    original = (ITEMS / "tools/expand-abbreviations.mjs").read_bytes()
    stored = parse_tool(original)
    assert serialise_tool(stored.item_id, stored.content) == original
    body = ItemVersionBody.of(new_version(stored.content), "de-AT")
    expected = (
        "Schreibt bekannte Abkürzungen aus und erhält die Zuordnung "
        "zu den ursprünglichen Textstellen."
    )
    assert body.description == expected
    assert body.definition == stored.content
    assert stored.content.code in original.decode()
    graph = graph_of([new_version(stored.content)]).decode()
    assert f'"{expected}"@de' in graph


@pytest.mark.parametrize("field", ["input_labels", "choice_labels"])
def test_tool_headers_round_trip_the_maps_the_translation_schema_accepts(field: str) -> None:
    # Spec: T1C-R1-01: a valid P-21 translation map can be saved as a canonical tool header.
    stored = parse_tool((ITEMS / "tools/expand-abbreviations.mjs").read_bytes())
    content = ToolContent.model_validate(
        {
            **stored.content.model_dump(),
            "translations": {
                "de": {
                    "name": "expand_abbreviations",
                    "description": "",
                    field: {"units": "Texteinheiten"},
                }
            },
        }
    )
    assert parse_tool(serialise_tool(stored.item_id, content)).content == content


def _fictional_tool(translation: dict[str, object]) -> ToolContent:
    stored = parse_tool(TOOL_FILE.encode())
    fields = stored.content.model_dump()
    fields["inputs"]["units"] |= {"label": "Text units", "description": "The passages to expand."}
    return ToolContent.model_validate(fields | {"translations": {"de": translation}})


def test_a_tool_reads_its_inputs_settings_and_outputs_in_the_persons_language() -> None:
    # Spec: package B (orchestrator, 19 Nov): a tool's parts carry optional labels and
    # translations in a step's shape; a part without them shows its own words.
    tool = _fictional_tool(
        {
            "name": "expand_abbreviations",
            "description": "Schreibt Abkürzungen aus.",
            "input_labels": {"units": "Texteinheiten"},
            "input_descriptions": {"units": "Die Textstellen, die ausgeschrieben werden."},
            "setting_labels": {"case_sensitive": "Groß- und Kleinschreibung beachten"},
            "output_descriptions": {"expanded": "Die ausgeschriebenen Textstellen."},
        }
    )
    item_id = parse_tool(TOOL_FILE.encode()).item_id
    assert parse_tool(serialise_tool(item_id, tool)).content == tool, "the header keeps them"

    def texts(language: str) -> dict[str, object]:
        body = ItemVersionBody.of(new_version(tool), language).tool_texts
        assert body is not None
        return body.model_dump()

    assert texts("de-AT") == {
        "inputs": {
            "units": {
                "label": "Texteinheiten",
                "description": "Die Textstellen, die ausgeschrieben werden.",
            }
        },
        "settings": {
            "case_sensitive": {"label": "Groß- und Kleinschreibung beachten", "description": None}
        },
        "outputs": {
            "expanded": {"label": None, "description": "Die ausgeschriebenen Textstellen."}
        },
    }
    assert texts("fr")["inputs"] == {
        "units": {"label": "Text units", "description": "The passages to expand."}
    }


def test_a_tool_translation_names_only_parts_the_tool_declares() -> None:
    with pytest.raises(ValidationError, match="no output named nowhere"):
        _fictional_tool(
            {
                "name": "expand_abbreviations",
                "description": "",
                "output_labels": {"nowhere": "Nirgends"},
            }
        )


@pytest.mark.parametrize("derived", [True, False])
def test_step_and_workflow_search_include_the_displayed_input_labels(*, derived: bool) -> None:
    # Spec: approved T-1c extension, as the product lead changed it on 31 Oct: a translation's
    # input label shows in its language for every input, derived or authored; the authored
    # label stays the source text; search_text includes translated input labels from the same map.
    step = ITEMS / "steps/rank-the-terms-by-lexical-similarity.json"
    content = parse_definition(step.read_bytes()).content
    assert isinstance(content, StepContent)
    definition = content.definition
    declarations = step_declarations(definition, None)
    declarations = replace(declarations, inputs_derived=derived)
    version = new_version(content)
    entry = StepListingEntry(
        version.reference, definition.name, definition.description, definition, declarations, None
    )
    body = StepListingBody.of(StepListing(HEAD, (entry,)), "de-AT").steps[0]
    expected = "Dokument oder Auswahl"
    assert body.inputs[0].label == expected
    assert "Dokument oder Auswahl" in body.search_text
    translation = Translation(
        name="Fiktiver Workflow", description="", input_labels={"subject": "Dokument oder Auswahl"}
    )
    workflow = WorkflowListingEntry(
        reference=version.reference,
        name="Fictional Workflow",
        description="",
        step_count=1,
        declarations=WorkflowDeclarations(
            inputs=(
                WorkflowInputDeclaration(
                    **declarations.inputs[0].model_dump(), destination="lexical.subject"
                ),
            ),
            outputs=(),
            inputs_derived=derived,
            resolved=True,
        ),
        step_declarations={},
        flat=None,
        workflow_defaults={},
        kind_class="https://w3id.org/hisqu/dmw/process#Workflow",
        translations={"de": translation},
    )
    shown = WorkflowListingEntryBody.of(workflow, None, "de-AT")
    assert shown.inputs[0].label == expected
    assert "Dokument oder Auswahl" in shown.search_text
    english = WorkflowListingEntryBody.of(workflow, None, "en")
    assert english.inputs[0].label == "Subject"
