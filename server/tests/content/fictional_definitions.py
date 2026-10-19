"""The W-8 definitions with fictional text: an annotation step, a review step, a proposal
step and the Workflow that wires them (workflows.md W-8). Pinned references are filled in
by the tests once the items they name exist."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content import (
    Label,
    LabelListContent,
    PromptContent,
    StepContent,
    WorkflowContent,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

ANNOTATION_PROMPT: Final = PromptContent(
    kind="prompt",
    name="Annotate entities",
    text=(
        "You annotate one document of a fictional corpus.\n\nLabels you may use:\n{labels}\n\n"
        'The document, one segment per line:\n{document}\n\nAnswer like {"label": "person"}; '
        "write {{labels}} literally.\n"
    ),
)
PROPOSAL_PROMPT: Final = PromptContent(
    kind="prompt",
    name="Propose classes",
    text="Annotations:\n{annotations}\n\nFeedback:\n{feedback}\n\nModel:\n{ontology}\n\n"
    "Questions:\n{questions}\n",
)
LABELS: Final = LabelListContent(
    kind="label_list",
    name="Fictional entities",
    description="Persons and places of the fictional register.",
    labels=(
        Label(
            key="person",
            name="Person",
            description="A named fictional person.",
            guidelines="Mark names, not titles.",
            examples=("Gerold Erdacht",),
            ontology_terms=("http://example.invalid/fictional#Person",),
        ),
        Label(
            key="place",
            name="Place",
            description="A named fictional place.",
            guidelines="",
            examples=("Sonstwo",),
            ontology_terms=(),
        ),
    ),
)


def annotation_step(prompt: str, label_list_item: str) -> StepContent:
    definition: JsonValue = {
        "kind": "agent",
        "name": "Annotate entities",
        "description": "Mark the entities of one document with labels from the label list.",
        "prompt": prompt,
        "placeholders": {
            "document": {
                "source": "selector",
                "selector": {
                    "kind": "subject_text",
                    "version": 1,
                    "scope": "document",
                    "render": "numbered_segments",
                },
            },
            "labels": {
                "source": "selector",
                "selector": {
                    "kind": "label_list",
                    "version": 1,
                    "label_list": {"item": label_list_item},
                    "include_guidelines": True,
                    "include_examples": "matching_subject",
                },
            },
        },
        "inputs": {},
        "skills": [],
        "tools": {
            "dmw": ["read_source_text", "search_ontology_terms", "submit_annotations"],
            "item_tools": [],
            "skill_servers": [],
        },
        "output": {
            "kind": "annotations",
            "label_list_placeholder": "labels",
            "required": True,
            "destination": "knowledge_data",
        },
        "session": {"mode": "isolated"},
        "context_compaction": {
            "method": "fit_to_budget",
            "version": 1,
            "parameters": {"maximum_input_tokens": 24000, "reduce_in_order": ["labels"]},
        },
        "requirements": [
            {"capability": "text", "equals": True},
            {"capability": "tools", "equals": True},
            {"capability": "context_tokens", "at_least": 32000},
        ],
        "limits": None,
    }
    return StepContent.model_validate({"kind": "step", "definition": definition})


def proposal_step(prompt: str) -> StepContent:
    definition: JsonValue = {
        "kind": "agent",
        "name": "Propose classes",
        "description": "Propose ontology changes that cover the reviewed annotations.",
        "prompt": prompt,
        "placeholders": {
            "annotations": {"source": "input", "input": "annotations"},
            "feedback": {"source": "input", "input": "feedback"},
            "ontology": {
                "source": "selector",
                "selector": {
                    "kind": "ontology_terms",
                    "version": 1,
                    "term_kinds": ["class", "object_property", "datatype_property"],
                    "modules": [],
                    "filter": "all",
                    "render": "term_cards",
                },
            },
            "questions": {
                "source": "selector",
                "selector": {
                    "kind": "competency_questions",
                    "version": 1,
                    "tags": [],
                    "include_sparql": False,
                },
            },
        },
        "inputs": {
            "annotations": {"accepts": ["annotations"], "required": True},
            "feedback": {"accepts": ["text"], "required": False},
        },
        "skills": [],
        "tools": {
            "dmw": [
                "search_ontology_terms",
                "read_ontology_slice",
                "read_competency_questions",
                "propose_change_set",
                "run_checks",
            ],
            "item_tools": [],
            "skill_servers": [],
        },
        "output": {
            "kind": "change_set",
            "allowed_item_kinds": [
                "ontology_module",
                "shapes",
                "competency_question",
                "label_list",
            ],
            "required": True,
        },
        "session": {"mode": "thread"},
        "context_compaction": {
            "method": "fit_to_budget",
            "version": 1,
            "parameters": {
                "maximum_input_tokens": 60000,
                "reduce_in_order": ["questions", "ontology"],
            },
        },
        "requirements": [
            {"capability": "text", "equals": True},
            {"capability": "tools", "equals": True},
            {"capability": "reasoning", "equals": True},
            {"capability": "context_tokens", "at_least": 128000},
        ],
        "limits": None,
    }
    return StepContent.model_validate({"kind": "step", "definition": definition})


REVIEW_STEP: Final = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": "Review annotations",
            "description": "A participant checks the annotations.",
            "instructions": "Check the annotations. Correct or confirm them, and add a comment.",
            "inputs": {"annotations": {"accepts": ["annotations"], "required": True}},
            "response": {"kind": "review_output", "input": "annotations", "comment": "optional"},
        },
    }
)


def workflow(annotate: str, review: str, propose: str) -> WorkflowContent:
    return WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Annotate and model",
            "description": "Annotate a document, review it, then propose model changes.",
            "structure": {"kind": "sequence"},
            "exports": {},
            "steps": [
                {
                    "key": "annotate",
                    "step": annotate,
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {},
                },
                {
                    "key": "review",
                    "step": review,
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {"annotations": {"from_step": "annotate", "part": "result"}},
                },
                {
                    "key": "propose",
                    "step": propose,
                    "role": "main",
                    "start": "on_request",
                    "input_bindings": {
                        "annotations": {"from_step": "review", "part": "result"},
                        "feedback": {"from_step": "review", "part": "comment"},
                    },
                },
            ],
            "derived_from": None,
        }
    )
