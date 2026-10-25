"""An input bound to `@fork_point` (workflows.md W-11): a fork binds the result its parent
entry holds, whichever step made it, so a correction reviews the result it was forked at.
Pure; fictional IDs."""

from __future__ import annotations

from typing import Final

import pytest
from pydantic import ValidationError

from dmw.content.public.process import FORK_POINT_STEP, OutputPartName, WorkflowContent
from dmw.threads.domain.entries import CorrectionBase, HumanInputPayload, ThreadEntry
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.turn_entries import InstanceDataSet, InstanceEvidence, InstanceStatement
from tests.threads.log_builder import OUTLINE, WORKFLOW, LogBuilder

STEP: Final = "0192f0c1-0000-7000-8000-000000000009@" + "c" * 40
DOCUMENT: Final = "0192f0c1-0000-7000-8000-000000000001@" + "a" * 40


def _instance_data(name: str) -> InstanceDataSet:
    return InstanceDataSet(
        output_kind="instance_data",
        document=DOCUMENT,
        model="0192f0c1-0000-7000-8000-000000000002@" + "b" * 40,
        statements=(
            InstanceStatement(
                triples=(f'<urn:dmw:entity:ada> <http://x/name> "{name}" .',),
                evidence=(
                    InstanceEvidence(segment=f"{DOCUMENT}#head", start=0, end=3, quote="Ada"),
                ),
                note="",
            ),
        ),
    )


def _reviewed(log: LogBuilder, name: str) -> int:
    request = log.human_step(OUTLINE.steps[1].key)
    return log._add(  # noqa: SLF001 - the builder's own way to append any payload
        HumanInputPayload(
            kind="human_input",
            answers_entry=request,
            comment=None,
            choice=None,
            result=_instance_data(name),
        )
    )


def test_a_fork_binds_the_result_at_its_parent_entry_not_the_latest_of_the_step() -> None:
    log = LogBuilder().started(workflow=False)
    first = _reviewed(log, "Ada")
    _reviewed(log, "Adelheid")
    fork = LogBuilder(first=log.first + len(log.entries))
    fork.forked(f"{log.thread_id}#{first}")
    # Old fork records omit the additive correction base and keep the same bytes.
    stored = fork.entries[0].model_dump(mode="json")
    assert "correction_base" not in stored["payload"]
    fork.entries[0] = ThreadEntry.model_validate(stored)
    assert fork.entries[0].model_dump(mode="json") == stored

    view = fold_path([*log.entries[:first], *fork.entries], None, first_own_number=fork.first)

    bound = view.outputs[(FORK_POINT_STEP, OutputPartName.RESULT)]
    assert bound.entry == first
    assert isinstance(bound.structured, InstanceDataSet)
    assert '"Ada"' in bound.structured.statements[0].triples[0]


def test_a_correction_fork_binds_the_frozen_revision_output() -> None:
    """Spec: demo-correction decision freezes the published revision as review input."""
    log = LogBuilder().started(workflow=False)
    first = _reviewed(log, "Ada")
    fork = LogBuilder(first=first + 1).forked(f"{log.thread_id}#{first}")
    version_b = DOCUMENT.split("@")[0] + "@" + "b" * 40
    output = _instance_data("Adelheid")
    evidence = (
        output.statements[0]
        .evidence[0]
        .model_copy(update={"segment": f"{version_b}#head", "start": 4, "end": 7})
    )
    output = output.model_copy(
        update={
            "document": version_b,
            "statements": (output.statements[0].model_copy(update={"evidence": (evidence,)}),),
        }
    )
    stored = fork.entries[0].model_dump(mode="json")
    stored["payload"]["correction_base"] = CorrectionBase(
        result_ref=f"{log.thread_id}#{first}/r2", output=output
    ).model_dump(mode="json")
    fork.entries[0] = ThreadEntry.model_validate(stored)

    view = fold_path([*log.entries, *fork.entries], None, first_own_number=fork.first)

    bound = view.outputs[(FORK_POINT_STEP, OutputPartName.RESULT)]
    assert bound.entry == fork.first
    assert isinstance(bound.structured, InstanceDataSet)
    assert bound.structured.document == version_b
    assert bound.structured.statements[0].evidence == (evidence,)
    assert '"Adelheid"' in bound.structured.statements[0].triples[0]


def test_a_fork_at_an_entry_without_a_result_binds_nothing() -> None:
    log = LogBuilder().started(workflow=True)
    message = log.message("No result here.")
    fork = LogBuilder(first=log.first + len(log.entries))
    fork.forked(f"{log.thread_id}#{message}")

    view = fold_path([*log.entries, *fork.entries], OUTLINE, first_own_number=fork.first)

    assert (FORK_POINT_STEP, OutputPartName.RESULT) not in view.outputs


def _workflow(from_step: str) -> dict[str, object]:
    return {
        "kind": "workflow",
        "name": "Correct knowledge data",
        "description": "Review a correction of a published result.",
        "structure": {"kind": "sequence"},
        "exports": {},
        "derived_from": None,
        "steps": [
            {
                "key": "correct",
                "step": STEP,
                "role": "main",
                "start": "automatic",
                "input_bindings": {"instance_data": {"from_step": from_step, "part": "result"}},
            }
        ],
    }


def test_a_workflow_may_bind_the_fork_point_but_no_unknown_step() -> None:
    WorkflowContent.model_validate(_workflow(FORK_POINT_STEP))
    with pytest.raises(ValidationError, match="not an earlier step"):
        WorkflowContent.model_validate(_workflow("nowhere"))
    assert str(WORKFLOW)
