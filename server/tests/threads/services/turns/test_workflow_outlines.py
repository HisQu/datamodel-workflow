"""A Workflow's outline marks the human steps that ask for a file in the host's workspace,
so the web app can offer a permission profile that opens it to tools (Q-81), and those that
accept knowledge data, which a batch never defers (ADR-0046, D3)."""

from __future__ import annotations

from types import MappingProxyType

from dmw.content.public.process import (
    DecideResultsResponse,
    FlatStep,
    HumanStepDefinition,
    InputSlot,
    StepStart,
    TextResponse,
    ValueKind,
    WorkflowRole,
    WorkspaceFileResponse,
)
from dmw.kernel.refs import VersionRef
from dmw.threads.services.turns.outlines import _outline_step


def _human_step(
    key: str,
    response: TextResponse | WorkspaceFileResponse | DecideResultsResponse,
    bindings: dict[str, tuple[str, str]] | None = None,
) -> FlatStep:
    return FlatStep(
        key=key,
        step=VersionRef.parse(
            "01a154bc-e770-74a2-a55e-aa1ec0b99050@dd819ce587a258e4f4e65bdf59ce796a60664303"
        ),
        definition=HumanStepDefinition(
            kind="human",
            name="Choose the fictional report",
            description="A participant names a fictional PDF.",
            instructions="Name the PDF of Fabelwerk AG.",
            inputs=(
                {"annotations": InputSlot(accepts=(ValueKind.ANNOTATIONS,), required=True)}
                if isinstance(response, DecideResultsResponse)
                else {}
            ),
            response=response,
        ),
        role=WorkflowRole.MAIN,
        start=StepStart.AUTOMATIC,
        input_bindings=MappingProxyType(bindings or {}),
        enclosing=(),
    )


def test_a_human_step_asking_for_a_workspace_file_is_marked() -> None:
    choose = _outline_step(
        _human_step(
            "choose_report", WorkspaceFileResponse(kind="workspace_file", suffixes=(".pdf",))
        )
    )
    describe = _outline_step(_human_step("describe", TextResponse(kind="text")))

    assert choose.asks_for_workspace_file
    assert not describe.asks_for_workspace_file


def test_a_human_step_accepting_knowledge_data_is_marked() -> None:
    accept = _outline_step(
        _human_step("accept", DecideResultsResponse(kind="decide_results", input="annotations"))
    )
    describe = _outline_step(_human_step("describe", TextResponse(kind="text")))

    assert accept.decides_results
    assert not describe.decides_results


def test_an_acceptance_step_names_the_output_it_decides_not_its_other_inputs() -> None:
    """ADR-0046 D3, Sol r2 S1: the output an acceptance step decides is the one its
    response names (`decided_result`), whatever else it reads; a review of that output is
    taken up there."""
    accept = _outline_step(
        _human_step(
            "accept",
            DecideResultsResponse(kind="decide_results", input="annotations"),
            {"annotations": ("extract", "result"), "context": ("other", "result")},
        )
    )

    assert accept.decides == ("extract", "result")
