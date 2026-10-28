"""Fictional project content in release 2's terms of the DMW process ontology, as a project
on the earlier basis held it: the upgrade's input (V21). Tests are fixtures, so the old names
may appear here."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.public.project import read_item_file
from dmw.kernel.json_forms import readable_json_bytes

if TYPE_CHECKING:
    from pydantic import JsonValue

STEP_ID: Final = "019a1111-0000-7000-8000-000000000001"
WORKFLOW_ID: Final = "019a1111-0000-7000-8000-000000000002"
SHAPES_ID: Final = "019a1111-0000-7000-8000-000000000003"
QUESTION_ID: Final = "019a1111-0000-7000-8000-000000000004"
HELD_SHAPES_ID: Final = "019a1111-0000-7000-8000-000000000005"

PROCESS: Final = "https://w3id.org/hisqu/dmw/process#"

STEP_FILE: Final[dict[str, JsonValue]] = {
    "description": "A participant names the port they mean.",
    "format": "dmw-step/2",
    "inputs": {},
    "instructions": "Name the dmwp:Port you mean and the dmwp:Step it belongs to.",
    "item_id": STEP_ID,
    "kind": "human",
    "name": "Name the port",
    "response": {"kind": "text"},
}

RELEASE_2_SHAPES: Final = f"""@prefix dmwp: <{PROCESS}> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix ex: <https://example.invalid/shapes#> .

ex:EachStepUseRunsOneDefinition a sh:NodeShape ;
    sh:targetClass dmwp:StepUse ;
    sh:property [ sh:path dmwp:runs ; sh:maxCount 1 ] .
"""

INPUT_VARIABLES_OF_DEFINITIONS: Final = f"""@prefix dmwp: <{PROCESS}> .
@prefix p-plan: <http://purl.org/net/p-plan#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix ex: <https://example.invalid/shapes#> .

ex:StepsDeclareTheirInputs a sh:NodeShape ;
    sh:targetClass dmwp:Step ;
    sh:property [ sh:path p-plan:hasInputVar ; sh:minCount 0 ] .
"""

WORKFLOW_STEPS_ONLY: Final = """@prefix p-plan: <http://purl.org/net/p-plan#> .
@prefix dmwp: <https://w3id.org/hisqu/dmw/process#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix ex: <https://example.invalid/shapes#> .

ex:StepsDeclareTheirInputs a sh:NodeShape ;
    sh:targetClass dmwp:WorkflowStep ;
    sh:property [ sh:path p-plan:hasInputVar ; sh:minCount 0 ] .
"""
"""The curators' repair of `INPUT_VARIABLES_OF_DEFINITIONS`: 1.0.0's terms only."""

QUESTION_FILE: Final[dict[str, JsonValue]] = {
    "example_answer": "Every step definition with its curator.",
    "expected_result": None,
    "format": "dmw-competency-question/1",
    "graph": "process",
    "inference": "none",
    "item_id": QUESTION_ID,
    "question": "Which steps have a curator?",
    "sparql": (
        f"PREFIX dmwp: <{PROCESS}>\n"
        "SELECT ?step ?curator WHERE {\n  ?step a dmwp:Step ; dmwp:curatedBy ?curator .\n}\n"
    ),
    "tags": ["process"],
}


def workflow_file(step_pin: str) -> dict[str, JsonValue]:
    return {
        "derived_from": None,
        "description": "Name a port.",
        "exports": {},
        "format": "dmw-workflow/2",
        "item_id": WORKFLOW_ID,
        "name": "Name a port",
        "steps": [
            {
                "input_bindings": {},
                "key": "name",
                "role": "main",
                "start": "on_request",
                "step": step_pin,
            }
        ],
        "structure": {"kind": "sequence"},
    }


def shapes(name: str, turtle: str) -> dict[str, JsonValue]:
    return {
        "kind": "shapes",
        "name": name,
        "turtle": turtle,
        "inference": "owl_2_rl",
        "graph": "process",
    }


def file_bytes(file: dict[str, JsonValue]) -> bytes:
    """An item file as JSON."""
    return readable_json_bytes(file)


def content_of(file: dict[str, JsonValue]) -> JsonValue:
    """An item file's content, as an edit sends it."""
    content: JsonValue = read_item_file(file_bytes(file)).content.model_dump(
        mode="json", by_alias=True
    )
    return content
