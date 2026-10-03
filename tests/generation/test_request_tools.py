"""Pure request tools never expand a prepared run's authority or source set."""

from __future__ import annotations
import json
from dataclasses import replace
import pytest
from datamodel_workflow.generation.request_tools import (
    ToolContextError,
    ToolInputError,
    execute_request_tool,
    tool_definitions,
)
from datamodel_workflow.knowledge.examples import AcceptedExampleGroup
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)

from tests.support.knowledge import EX, request_tool_context


def test_stage_allowlist_and_stable_bounded_term_results() -> None:
    prepared = request_tool_context()
    assert [definition.name for definition in tool_definitions(("term_details",))] == [
        "term_details"
    ]
    details = execute_request_tool("term_details", {"iri": str(EX.Petition)}, prepared)
    assert details["label"] == "Petition"
    assert details["relations"][0]["target_iri"] == str(EX.Document)
    assert details == execute_request_tool(
        "term_details", {"iri": str(EX.Petition)}, prepared
    )
    assert execute_request_tool(
        "term_search", {"query": "petition", "limit": 1}, prepared
    )["terms"][0]["iri"] == str(EX.Petition)
    assert execute_request_tool("term_neighbors", {"iri": str(EX.Petition)}, prepared)[
        "neighbors"
    ]
    contracts = execute_request_tool(
        "term_contracts", {"iri": str(EX.Petition)}, prepared
    )
    assert contracts["cqs"][0]["reviewed"] is False
    assert contracts["shapes"][0]["text"] == "Petition has a petitioner"
    frozen_state = (prepared.sources, prepared.snapshot_sha256, prepared.enabled_tools)
    with pytest.raises(ToolInputError) as failure:
        execute_request_tool(
            "term_search",
            {"query": "petition"},
            replace(prepared, enabled_tools=("term_details",)),
        )
    assert type(failure.value) is ToolInputError
    assert (
        prepared.sources,
        prepared.snapshot_sha256,
        prepared.enabled_tools,
    ) == frozen_state


def test_only_prepared_sources_and_accepted_examples_are_visible() -> None:
    prepared = request_tool_context()
    found = execute_request_tool("source_reference", {"reference": "@1/14"}, prepared)
    assert found["document"]["document_id"] == "10100014"
    assert found["text"]["text"] == prepared.sources[0].text
    assert (
        execute_request_tool("similar_examples", {}, prepared)["examples"][0][
            "accepted_output"
        ]["text"]
        == '{"type": "Petition"}'
    )
    for reference in ("@1/15", "10100015", "../secrets"):
        frozen_state = (
            prepared.sources,
            prepared.snapshot_sha256,
            prepared.example_groups,
        )
        with pytest.raises(ToolInputError) as failure:
            execute_request_tool("source_reference", {"reference": reference}, prepared)
        assert type(failure.value) is ToolInputError
        assert (
            prepared.sources,
            prepared.snapshot_sha256,
            prepared.example_groups,
        ) == frozen_state


def test_similar_examples_requires_explicit_result_type_when_two_groups_are_frozen() -> (
    None
):
    prepared = request_tool_context()
    annotation = prepared.example_groups[0]
    model = AcceptedExampleGroup(
        result_type="model",
        examples=(
            annotation.examples[0].__class__(
                document=annotation.examples[0].document,
                source_text=annotation.examples[0].source_text,
                accepted_output={"explanation": "Plan", "tbox": "TBox", "abox": "ABox"},
                snapshot_sha256=annotation.examples[0].snapshot_sha256,
                score=annotation.examples[0].score,
            ),
        ),
        selection_reason="selected",
    )
    both = replace(prepared, example_groups=(annotation, model))
    frozen_state = (both.sources, both.example_groups, both.enabled_tools)
    with pytest.raises(ToolInputError) as failure:
        execute_request_tool("similar_examples", {}, both)
    assert type(failure.value) is ToolInputError
    assert (both.sources, both.example_groups, both.enabled_tools) == frozen_state
    reply = execute_request_tool("similar_examples", {"result_type": "model"}, both)
    assert reply["result_type"] == "model"
    assert "Plan" in reply["examples"][0]["accepted_output"]["text"]
    frozen_state = (prepared.sources, prepared.example_groups, prepared.enabled_tools)
    with pytest.raises(ToolInputError) as failure:
        execute_request_tool("similar_examples", {"result_type": "model"}, prepared)
    assert type(failure.value) is ToolInputError
    assert (
        prepared.sources,
        prepared.example_groups,
        prepared.enabled_tools,
    ) == frozen_state
    definition = tool_definitions(("similar_examples",))[0]
    assert definition.parameters["properties"]["result_type"]["enum"] == [
        "annotations",
        "model",
        "cqs",
    ]
    frozen_state = (prepared.sources, prepared.snapshot_sha256, prepared.project_id)
    with pytest.raises(ToolContextError) as failure:
        replace(prepared, snapshot_sha256="b" * 64)
    assert type(failure.value) is ToolContextError
    assert (
        prepared.sources,
        prepared.snapshot_sha256,
        prepared.project_id,
    ) == frozen_state
    frozen_state = (prepared.sources, prepared.snapshot_sha256, prepared.project_id)
    with pytest.raises(ToolContextError) as failure:
        foreign = prepared.sources[0].model_copy(
            update={
                "document": prepared.sources[0].document.model_copy(
                    update={"project_id": "other"}
                ),
            }
        )
        replace(prepared, sources=(foreign,))
    assert type(failure.value) is ToolContextError
    assert (
        prepared.sources,
        prepared.snapshot_sha256,
        prepared.project_id,
    ) == frozen_state


def test_similar_examples_projects_the_selected_frozen_cq_group() -> None:
    context = request_tool_context()
    collection = {
        "questions": [
            {
                "id": "q1",
                "question": "Who submitted this petition?",
                "rationale": "The record identifies its petitioner.",
            }
        ],
        "unresolved": [],
    }
    example = replace(context.example_groups[0].examples[0], accepted_output=collection)
    group = AcceptedExampleGroup(
        result_type="cqs", examples=(example,), selection_reason="selected"
    )
    prepared = replace(context, example_groups=(*context.example_groups, group))
    reply = execute_request_tool("similar_examples", {"result_type": "cqs"}, prepared)
    assert reply["result_type"] == "cqs"
    assert json.loads(reply["examples"][0]["accepted_output"]["text"]) == collection
    assert prepared.example_groups[-1] == group


def test_invalid_arguments_and_truncation_are_explicit() -> None:
    prepared = request_tool_context()
    for arguments in (
        {"query": "Petition", "project_id": "other"},
        {"query": "Petition", "limit": True},
        {"query": "Petition", "limit": 11},
    ):
        with pytest.raises(ToolInputError):
            execute_request_tool("term_search", arguments, prepared)
    with pytest.raises(ToolInputError):
        execute_request_tool("term_details", {"iri": str(EX.Unknown)}, prepared)
    with pytest.raises(ToolContextError):
        tool_definitions(("not_installed",))
    long_text = "A" * 7000
    revised = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="10100014",
        revision="v2",
        text=long_text,
    )
    large = SourceDocument(
        source_id="s1",
        document=revised,
        text=long_text,
        segments=(
            segment_reference(
                document=revised,
                segment_id="body",
                text=long_text,
                start=0,
                end=len(long_text),
            ),
        ),
    )
    result = execute_request_tool(
        "source_reference",
        {"reference": "s1"},
        replace(prepared, sources=(large,)),
    )
    assert result["text"] == {
        "text": "A" * 6000,
        "truncated": True,
        "total_characters": 7000,
    }


def test_frozen_axiom_and_guideline_tools_preserve_identity_and_offsets():
    from tests.support.knowledge import lookup_context, frozen_guidelines
    from datamodel_workflow.annotation.guidelines import GuidelinesContext

    context = lookup_context()
    axioms = execute_request_tool("term_axioms", {"iri": str(EX.Petition)}, context)
    assert "Reviewed axiom" in axioms["content"]
    assert axioms["snapshot_sha256"] == context.snapshot_sha256
    guidelines = execute_request_tool(
        "guideline_lookup", {"query": "petition", "limit": 1}, context
    )
    assert guidelines["revision_sha256"] == context.guidelines.revision_sha256
    for section in guidelines["sections"]:
        assert (
            section["text"]
            == context.guidelines.text[section["start"] : section["end"]]
        )
    assert guidelines["sources"][0]["path"] == "guidelines.md"
    current = frozen_guidelines("Changed current guidelines")
    assert current.revision_sha256 != context.guidelines.revision_sha256
    assert (
        execute_request_tool(
            "guideline_lookup", {"query": "petition", "limit": 1}, context
        )
        == guidelines
    )
    assert execute_request_tool(
        "guideline_lookup",
        {"query": "petition"},
        replace(context, guidelines=GuidelinesContext(text="Unversioned")),
    ) == {"available": False, "reason": "guideline_revision_unavailable"}
    assert (
        GuidelinesContext(text="", sources=context.guidelines.sources).revision_sha256
        is None
    )
    with pytest.raises(ToolInputError):
        execute_request_tool(
            "guideline_lookup", {"query": "petition", "revision": "current"}, context
        )
    with pytest.raises(ToolInputError):
        execute_request_tool("term_axioms", {"iri": str(EX.Unknown)}, context)
    with pytest.raises(ToolInputError):
        execute_request_tool(
            "guideline_lookup",
            {"query": "petition"},
            replace(context, enabled_tools=("term_axioms",)),
        )
