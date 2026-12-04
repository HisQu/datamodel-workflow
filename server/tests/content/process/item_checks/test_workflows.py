"""Workflow binding, flattening and depth checks (processes.md P-13)."""

from __future__ import annotations

import copy

import pytest

from dmw.content.process.definition_rules import definition_problems
from dmw.content.process.flattening import flatten_workflow
from dmw.content.process.workflows import WorkflowContent, WorkflowRole
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from tests.content.process.item_checks import support


def test_a_workflow_binds_a_sub_workflow_export_like_a_part() -> None:
    repository = support.Repository()
    _prepare, main = support.pipeline(repository)
    workflow = repository.read(main)
    assert isinstance(workflow, WorkflowContent)

    assert support.paths(workflow, repository) == set()
    broken = copy.deepcopy(workflow.model_dump(mode="json"))
    broken["steps"][1]["input_bindings"]["units"]["part"] = "nothing"
    assert "content.steps.1.input_bindings.units.part" in support.paths(
        WorkflowContent.model_validate(broken), repository
    )
    assert "content.exports.missing.part" in support.paths(
        support.workflow(
            [
                {
                    "key": "x",
                    "step": str(support.reference(20)),
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {},
                }
            ],
            {"missing": {"from_step": "x", "part": "nothing"}},
        ),
        repository,
    )


def test_flattening_prefixes_inner_keys_resolves_exports_and_inherits_input_roles() -> None:
    repository = support.Repository()
    _prepare, main = support.pipeline(repository)

    flat = flatten_workflow(main, repository.read, maximum_depth=3)

    assert [step.key for step in flat.steps] == ["prepare.expand", "again"]
    assert flat.steps[0].role is WorkflowRole.INPUT
    assert flat.steps[0].enclosing == ("prepare",)
    assert flat.steps[1].input_bindings == {"units": ("prepare.expand", "expanded")}
    assert flat.sub_workflows == {"prepare": support.reference(21)}
    assert flatten_workflow(main, repository.read, maximum_depth=3) == flat


def test_flattening_refuses_a_tree_deeper_than_the_limit() -> None:
    repository = support.Repository()
    _prepare, main = support.pipeline(repository)

    with pytest.raises(DmwError) as refused:
        flatten_workflow(main, repository.read, maximum_depth=0)

    assert refused.value.code is ErrorCode.DEFINITION_INVALID
    assert "content.steps.0.workflow" in {
        problem.path
        for problem in definition_problems(
            repository.read(main),  # type: ignore[arg-type]
            "content",
            repository.context(depth=0),
        )
    }
