"""LRG-4: RDF tool failures retain a safe diagnostic in the durable Thread log; arguments
that fail the input schema are recorded by their fields' paths (NFR-5)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from pydantic import ValidationError

from dmw.api.mcp.tools.change_set_proposals import ProposeInput
from dmw.content.public.process import PromptContent
from dmw.kernel.config import load_settings
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.threads.screening import SecretScreening
from dmw.threads.services.tool_turns.tool_problems import tool_problem_summary
from tests.api.routes.threads.test_threads_routes import (
    _problem_code,
    _rpc,
    _started_turn,
    _tool,
    api_world,
)
from tests.api.threads_setup import _new, accept_turn, connected_connector
from tests.support import at, each, facts_of
from tests.threads.fictional_threads import one_step_workflow
from tests.threads.services.mcp_calls.test_change_set_mcp_tools import _modelling_step

if TYPE_CHECKING:
    from tests.api.threads_setup import ApiWorld

__all__ = ["api_world"]


def _modelling_thread(world: ApiWorld) -> None:
    proposal = world.client.post(
        f"/api/projects/{world.project_id}/content/change-sets",
        headers=world.headers,
        json={
            "title": "Model",
            "edits": [
                {
                    "operation": "create",
                    "content": PromptContent(
                        kind="prompt", name="Model", text="Model the fictional places."
                    ).model_dump(mode="json"),
                },
            ],
        },
    )
    assert proposal.status_code == 201, proposal.text
    view = proposal.json()
    change_set_id = view["change_set"]["change_set_id"]
    collection = world.client.get(
        f"/api/projects/{world.project_id}/content", headers=world.headers
    ).json()["collection_id"]
    step = _modelling_step(_new(view, "prompt"))
    response = world.client.post(
        f"/api/content/change-sets/{change_set_id}/commits",
        headers=world.headers,
        json={
            "expected_head": view["head"],
            "edits": [{"operation": "create", "content": step.model_dump(mode="json")}],
        },
    )
    assert response.status_code == 200, response.text
    view = response.json()
    response = world.client.post(
        f"/api/content/change-sets/{change_set_id}/commits",
        headers=world.headers,
        json={
            "expected_head": view["head"],
            "edits": [
                {
                    "operation": "create",
                    "content": one_step_workflow(_new(view, "step"), start="automatic").model_dump(
                        mode="json"
                    ),
                },
            ],
        },
    )
    assert response.status_code == 200, response.text
    view = response.json()
    started = world.client.post(
        f"/api/projects/{world.project_id}/threads",
        headers=world.headers,
        json={
            "title": "Fictional modelling",
            "workflow": _new(view, "workflow"),
            "bindings": {
                "content_version": f"{collection}@{view['head']}",
                "corpus_version": None,
                "subject": None,
            },
            "settings": facts_of(world.thread_body)["settings"],
            "client_request_id": "model",
        },
    )
    assert started.status_code == 201, started.text
    world.thread_body = started.json()


@pytest.mark.mongo_integration
def test_rdf_parser_diagnostic_is_in_the_durable_tool_call(api_world: ApiWorld) -> None:
    world = api_world
    _modelling_thread(world)
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        mcp = start["mcp"]
        assert isinstance(mcp, dict)
        accept_turn(connector, start)
        result = _tool(
            world,
            str(mcp["token"]),
            "propose_change_set",
            {
                "title": "Malformed fictional model",
                "edits": [
                    {
                        "operation": "create",
                        "content": {
                            "kind": "ontology_module",
                            "name": "Broken",
                            "turtle": "@prefix ex: <https://example.invalid/> .\nex:Person a .",
                        },
                    }
                ],
            },
        )
        assert _problem_code(result) == "rdf_syntax_invalid"
    entries = world.client.get(
        f"/api/threads/{world.thread_id}/entries", headers=world.headers
    ).json()["entries"]
    (call,) = [entry["payload"] for entry in entries if entry["payload"]["kind"] == "tool_call"]
    problem = call["result_summary"]["problem"]
    assert call["outcome"] == problem["code"] == "rdf_syntax_invalid"
    assert "line 2 column" in problem["detail"]
    assert "not a valid RDF object" in problem["detail"]
    assert call["arguments"] == {}


@pytest.mark.parametrize(
    "sensitive",
    [
        "sk-" + "fictional" * 5,
        "C:\\fictional\\private\\model.ttl",
        "/home/fictional/private/model.ttl",
        "file:///home/fictional/private/model.ttl",
        "\\\\fictional-server\\private\\model.ttl",
        "'arbitrary source content'",
    ],
)
def test_parser_summary_omits_secrets_source_tokens_and_paths(sensitive: str) -> None:
    error = DmwError(
        ErrorCode.RDF_SYNTAX_INVALID,
        f"Parser error at line 2 column 8: {sensitive} is not a valid RDF object",
        details={"private": sensitive},
    )
    summary = tool_problem_summary(
        error, SecretScreening(load_settings(local_configuration_file=None).threads.secret_patterns)
    )
    assert sensitive not in str(summary)
    assert "line 2 column 8" in str(summary)
    assert "not a valid RDF object" in str(summary)


def test_unexpected_exception_details_are_not_recorded() -> None:
    error = DmwError(ErrorCode.INTERNAL_ERROR, "private exception detail")
    assert tool_problem_summary(error, SecretScreening(())) == {
        "problem": {"code": "internal_error", "detail": ErrorCode.INTERNAL_ERROR.title},
    }


@pytest.mark.mongo_integration
def test_the_session_sees_its_kinds_and_a_rejected_call_is_recorded_by_field(
    api_world: ApiWorld,
) -> None:
    world = api_world
    _modelling_thread(world)
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        token = str(at(start, "mcp", "token"))
        accept_turn(connector, start)
        listed = _rpc(world, token, "tools/list")
        (propose,) = [
            tool
            for tool in each(listed, "result", "tools")
            if at(tool, "name") == "propose_change_set"
        ]
        content = each(propose, "inputSchema", "$defs", "ItemContent", "anyOf")
        assert [at(branch, "properties", "kind", "const") for branch in content] == [
            "ontology_module"
        ]
        result = _tool(
            world,
            token,
            "propose_change_set",
            {
                "title": "Remove a fictional module",
                "edits": [
                    {
                        "operation": "remove",
                        "kind": "ontology_module",
                        "item_id": str(ItemId.generate()),
                        "based_on": f"{ItemId.generate()}@{'a' * 40}",
                    }
                ],
            },
        )
        assert _problem_code(result) == "request_validation_failed"
    entries = world.client.get(
        f"/api/threads/{world.thread_id}/entries", headers=world.headers
    ).json()["entries"]
    (call,) = [entry["payload"] for entry in entries if entry["payload"]["kind"] == "tool_call"]
    assert call["tool"] == "propose_change_set"
    assert call["outcome"] == "request_validation_failed"
    assert call["arguments"] == {}
    assert call["result_summary"]["problem"]["fields"] == ["edits.0.remove.based_on"]


def test_a_rejected_call_keeps_the_paths_of_the_wrong_fields_only() -> None:
    error = DmwError(
        ErrorCode.REQUEST_VALIDATION_FAILED,
        "The arguments do not match the input schema of propose_change_set (...).",
        details={
            "problems": [
                {"location": "edits.0.replace.based_on", "problem": "A private fictional value"}
            ]
        },
    )
    assert tool_problem_summary(error, SecretScreening(())) == {
        "problem": {
            "code": "request_validation_failed",
            "detail": ErrorCode.REQUEST_VALIDATION_FAILED.title,
            "fields": ["edits.0.replace.based_on"],
        },
    }


def test_based_on_takes_the_blob_alone_and_a_reference_fails_at_that_field() -> None:
    item = str(ItemId.generate())
    with pytest.raises(ValidationError) as raised:
        ProposeInput.model_validate(
            {
                "title": "Replace a fictional prompt",
                "edits": [
                    {
                        "operation": "replace",
                        "item_id": item,
                        "content": PromptContent(
                            kind="prompt", name="Model", text="Model the fictional places."
                        ).model_dump(mode="json"),
                        "based_on": f"{item}@{'a' * 40}",
                    }
                ],
            }
        )
    locations = [".".join(str(part) for part in error["loc"]) for error in raised.value.errors()]
    assert locations == ["edits.0.replace.based_on"]
