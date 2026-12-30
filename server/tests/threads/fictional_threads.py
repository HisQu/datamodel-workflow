"""Fictional definitions and connector messages for module C's tests: an annotation prompt,
label list, isolated step and one-step Workflow, a fake agent's capability report, and turn
results. Every name and text is made up."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.public.process import (
    LabelListContent,
    PromptContent,
    StepContent,
    TypeRef,
    ValueKind,
    WorkflowContent,
    WorkflowInputDeclaration,
)
from dmw.threads.screening import SecretScreening

if TYPE_CHECKING:
    from pydantic import JsonValue

AGENT_ID: Final = "fake"
PROFILE: Final = "dmw_tools_only"
NO_SCREENING: Final = SecretScreening(())
"""Screening with no secret patterns, for tests that read or write the log directly."""

ANNOTATION_PROMPT: Final = PromptContent(
    kind="prompt",
    name="Annotate the fictional entry",
    text="Labels:\n{labels}\n\nThe entry:\n{document}\n",
)
LABELS: Final = LabelListContent.model_validate(
    {
        "kind": "label_list",
        "name": "Fictional register labels",
        "description": "People and places of the invented register.",
        "labels": [
            {
                "key": "person",
                "name": "Person",
                "description": "An invented person.",
                "guidelines": "Mark names only.",
                "examples": ["Ortwin Fabelmann"],
                "ontology_terms": [],
            },
            {
                "key": "place",
                "name": "Place",
                "description": "An invented place.",
                "guidelines": "",
                "examples": ["Sonstwo"],
                "ontology_terms": [],
            },
        ],
    }
)


def capability_report() -> dict[str, JsonValue]:
    return {
        "connector_version": "0.0.1-fictional",
        "platform": {"os": "linux", "arch": "x64"},
        "agents": [
            {
                "agent_id": AGENT_ID,
                "status": "ready",
                "problem": None,
                "agent_info": {"name": "fake-agent", "title": "Fake agent", "version": "0.0.1"},
                "adapter": None,
                "acp_protocol_version": 1,
                "prompt_capabilities": {"image": False, "audio": False, "embedded_context": True},
                "mcp_transports": {"http": True, "sse": False, "stdio": True},
                "models": [{"model_id": "fake-model-a", "display_name": "Fake model A"}],
                "models_observed_at": None,
                "profile_kind": "dedicated",
            }
        ],
        "api_routes": [],
        "permission_profiles": [
            {
                "name": PROFILE,
                "has_workspace": False,
                "read": "deny",
                "write": "deny",
                "execute": "deny",
                "fetch": "deny",
                "skill_servers": [],
            }
        ],
        "skill_servers": [],
        "maximum_concurrent_turns": 1,
        "facts": [
            *(
                _agent_fact(key, value, "reported", f"acp initialize: {key}")
                for key, value in (
                    ("text", True),
                    ("tools", True),
                    ("image_input", False),
                    ("embedded_context", True),
                    ("mcp_http", True),
                    ("session_load", False),
                )
            ),
            # The host knows the fictional model's context; ACP does not report it.
            _agent_fact("context_tokens", 200_000, "override_host", "connector.toml: fictional"),
        ],
    }


def _agent_fact(key: str, value: bool | int, source: str, evidence: str) -> JsonValue:  # noqa: FBT001
    return {
        "subject": {"route_kind": "agent", "route_id": AGENT_ID, "model_id": None},
        "key": key,
        "value": value,
        "source": source,
        "observed_at": "2026-10-19T11:00:00.000Z",
        "evidence": evidence,
    }


def finished_payload(
    turn_id: str,
    *,
    outcome: str = "completed",
    answer: str = "Done with the fictional entry.",
    provider_contact: str = "confirmed",
) -> dict[str, JsonValue]:
    problem: JsonValue = None
    if outcome == "failed":
        problem = {
            "type": "urn:dmw:error:turn_interrupted",
            "title": "Turn interrupted",
            "status": 503,
            "detail": "The connector restarted.",
            "instance": f"urn:dmw:connector-message:{turn_id}",
            "code": "turn_interrupted",
            "request_id": turn_id,
            "details": {},
        }
    return {
        "turn_id": turn_id,
        "attempt": 1,
        "outcome": outcome,
        "stop_reason": "end_turn" if outcome == "completed" else None,
        "agent_messages": [answer] if outcome == "completed" else [],
        "local_tool_calls": [],
        "usage": {
            "records": [],
            "total": {
                "input_tokens": 120,
                "output_tokens": 30,
                "cached_input_tokens": None,
                "reasoning_tokens": None,
                "cost": None,
            },
        },
        "agent": {"name": "fake-agent", "version": "0.0.1", "model_id": "fake-model-a"},
        "session_use": "fresh",
        "agent_compacted_context": False,
        "provider_contact": provider_contact,
        "problem": problem,
        "started_at": "2026-10-19T12:00:00.000Z",
        "finished_at": "2026-10-19T12:00:01.000Z",
    }


def annotation_step(
    prompt: str,
    label_list_item: str,
    *,
    required: bool,
    destination: str = "knowledge_data",
) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "agent",
                "name": "Annotate the entry",
                "description": "Mark people and places of one invented entry.",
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
                    "dmw": ["read_source_text", "submit_annotations"],
                    "item_tools": [],
                    "skill_servers": [],
                },
                "output": {
                    "kind": "annotations",
                    "label_list_placeholder": "labels",
                    "required": required,
                    "destination": destination,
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
            },
        }
    )


def instance_data_step(prompt: str, label_list_item: str) -> StepContent:
    """The extraction step: one invented entry, an ABox against the project's model (K-9)."""
    step = annotation_step(prompt, label_list_item, required=False).model_dump(mode="json")
    definition = step["definition"]
    definition["tools"]["dmw"] = ["read_source_text", "submit_instance_data"]
    definition["output"] = {"kind": "instance_data", "required": False}
    definition["name"] = "Extract instance data from the entry"
    return StepContent.model_validate(step)


NOTE_PROMPT: Final = PromptContent(kind="prompt", name="Comment", text="Comment on this: {note}")


def note_step(prompt: str) -> StepContent:
    """An agent step that reads one typed text, `note`."""
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "agent",
                "name": "Comment on a note",
                "description": "Comments on a note a participant gives.",
                "prompt": prompt,
                "placeholders": {"note": {"source": "input", "input": "note"}},
                "inputs": {"note": {"accepts": ["text"], "required": False}},
                "skills": [],
                "tools": {"dmw": [], "item_tools": [], "skill_servers": []},
                "output": {"kind": "text"},
                "session": {"mode": "isolated"},
                "context_compaction": {"method": "none", "version": 1, "parameters": {}},
                "requirements": [{"capability": "text", "equals": True}],
                "limits": None,
            },
        }
    )


def text_workflow(step: str, slot: str) -> WorkflowContent:
    """One step run on request, `step`, whose text input `slot` a start is given by name."""
    declared = WorkflowInputDeclaration(
        name=slot,
        accepts=(TypeRef.of_stored(ValueKind.TEXT),),
        required=False,
        label=slot.capitalize(),
        description="",
        destination=f"annotate.{slot}",
    )
    return one_step_workflow(step, start="on_request").model_copy(
        update={"name": f"Give a {slot}", "declared_inputs": (declared,)}
    )


def one_step_workflow(step: str, *, start: str) -> WorkflowContent:
    return WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Annotate one entry",
            "description": "One annotation step.",
            "structure": {"kind": "sequence"},
            "exports": {},
            "steps": [
                {
                    "key": "annotate",
                    "step": step,
                    "role": "main",
                    "start": start,
                    "input_bindings": {},
                }
            ],
            "derived_from": None,
        }
    )
