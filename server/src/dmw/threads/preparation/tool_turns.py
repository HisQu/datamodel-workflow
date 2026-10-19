"""Preparing a tool turn's frozen input (processes.md P-5, P-6).

For a tool step: open the pinned step and its tool, refuse a tool version that was never
merged into `main` (`tool_not_reviewed`) and a corpus import in a Thread bound to no
corpus, render each selector input as a value, bind each
slot input to the latest output of its step on the path (or the entry a participant
picked), fill the parameters with their declared defaults, take the lower of the tool's
and the step's limits, and record every input's digest, the run digest and every version
used. Inputs travel inline, so their total must fit `maximum_inline_input_bytes`.

Anything that keeps the turn from being requested raises a `DmwError`; the runner records
it as a `problem` entry and the step stays due (NFR-5).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content import (
    BuiltinToolRef,
    CorpusProposalTarget,
    InputSource,
    ModelUse,
    ProjectItemKind,
    ProposeOutput,
    SelectorSource,
    ToolStepDefinition,
    ValueKind,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.connector_hub.protocol.jcs import jcs_text
from dmw.threads.connector_hub.protocol.tool_turns import (
    ToolModelUse,
    ToolRunLimits,
    ToolRuntimeKind,
    ToolRuntimeRoute,
    ToolValue,
    tool_run_digest,
    tool_value_digest,
)
from dmw.threads.domain.tool_turn_entries import (
    BuiltinToolRoute,
    ToolInputUse,
    ToolRunPlan,
    ToolTurnRequestedPayload,
    ToolVersionsUsed,
)
from dmw.threads.domain.turn_entries import StepOutputPayload, ToolValueOutput
from dmw.threads.preparation.catalogue import BUILTIN_TOOLS
from dmw.threads.preparation.turn_inputs import missing_input

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content import ContentModule, ToolInterface, ToolStepLimits
    from dmw.kernel.refs import VersionRef
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView, WorkflowOutline
    from dmw.threads.domain.turn_entries import StructuredOutput
    from dmw.threads.preparation.selector_reads import SelectorReader
    from dmw.threads.preparation.selector_values import SelectorValueReader
    from dmw.threads.preparation.turn_builder import TurnPlan


@dataclass(frozen=True, slots=True)
class ToolPreparationPolicy:
    maximum_inline_input_bytes: int
    default_tool_timeout_seconds: int
    server_version: str


@dataclass(frozen=True, slots=True)
class _Input:
    value: ToolValue
    use: ToolInputUse


@final
class ToolTurnBuilder:
    __slots__ = ("_content", "_policy", "_selectors", "_values")

    def __init__(
        self,
        content: ContentModule,
        selectors: SelectorReader,
        values: SelectorValueReader,
        policy: ToolPreparationPolicy,
    ) -> None:
        self._content = content
        self._selectors = selectors
        self._values = values
        self._policy = policy

    async def build(  # noqa: PLR0913 - the path, then keyword-only parts of one turn
        self,
        view: PathView,
        *,
        outline: WorkflowOutline | None,
        path: Sequence[ThreadEntry],
        plan: TurnPlan,
        step_reference: VersionRef,
        step: ToolStepDefinition,
    ) -> ToolTurnRequestedPayload:
        if plan.step_key is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A tool step runs under a step key.",
                details={"field": "step_key"},
            )
        interface, tool_text, tool_name, route = await self._tool(step)
        if (
            isinstance(step.propose, ProposeOutput)
            and isinstance(step.propose.target, CorpusProposalTarget)
            and view.bindings.corpus_version is None
        ):
            raise DmwError(
                ErrorCode.DEFINITION_INVALID,
                "This step imports documents into the Thread's corpus, but the Thread is bound "
                "to no corpus. Start it on a corpus.",
                details={"step_key": plan.step_key},
            )
        if interface.model_use is not ModelUse.NONE:
            raise DmwError(
                ErrorCode.TOOL_RUNTIME_UNAVAILABLE,
                "Tools that call a model run once the connector's embedding endpoint exists.",
                details={"tool": tool_text, "model_use": interface.model_use.value},
            )
        inputs = await self._inputs(
            view, outline=outline, path=path, plan=plan, step=step, interface=interface
        )
        self._check_inline_size(inputs)
        parameters: dict[str, JsonValue] = {
            name: step.parameters.get(name, declared.default)
            for name, declared in sorted(interface.parameters.items())
        }
        input_values = {name: entry.value for name, entry in inputs.items()}
        runtime = route.runtime if isinstance(route, ToolRuntimeRoute) else "built_in"
        return ToolTurnRequestedPayload(
            kind="tool_turn_requested",
            turn_id=plan.turn_id,
            step_key=plan.step_key,
            step=str(step_reference),
            based_on_entry=view.last_number,
            route=route,
            permission_profile=(
                view.settings.permission_profile if isinstance(route, ToolRuntimeRoute) else None
            ),
            run=ToolRunPlan(
                tool=tool_text,
                tool_name=tool_name,
                model_use=ToolModelUse(interface.model_use.value),
                parameters=parameters,
                inputs=input_values,
                outputs=dict(interface.outputs),
                limits=self._limits(interface, step.limits),
                run_digest=tool_run_digest(
                    tool_text,
                    runtime,
                    parameters,
                    {name: value.digest for name, value in input_values.items()},
                ),
            ),
            versions_used=ToolVersionsUsed(
                workflow=view.workflow,
                step=str(step_reference),
                tool=tool_text,
                content_version=view.bindings.content_version,
                corpus_version=view.bindings.corpus_version,
                subject=view.bindings.subject,
                inputs=tuple(entry.use for entry in inputs.values()),
                server_version=self._policy.server_version,
            ),
            proposes=step.propose.output if step.propose is not None else None,
            requested_by=plan.requested_by,
        )

    async def _tool(
        self, step: ToolStepDefinition
    ) -> tuple[ToolInterface, str, str, ToolRuntimeRoute | BuiltinToolRoute]:
        """The tool's interface, reference text, name and route."""
        reference = step.tool_reference
        if isinstance(reference, BuiltinToolRef):
            interface = BUILTIN_TOOLS.get(reference)
            if interface is None:
                raise DmwError(
                    ErrorCode.TOOL_RUNTIME_UNAVAILABLE,
                    "This server has no such built-in tool.",
                    details={"tool": str(reference)},
                )
            return interface, str(reference), reference.name, BuiltinToolRoute(kind="built_in")
        process_items = self._content.process_items
        if not await process_items.is_reviewed(reference, ProjectItemKind.TOOL):
            raise DmwError(
                ErrorCode.TOOL_NOT_REVIEWED,
                "This tool version was never merged into the project's main content, so it "
                "does not run. Merge its change set first.",
                details={"tool": str(reference)},
            )
        tool = await process_items.open_tool(reference)
        route = ToolRuntimeRoute(kind="tool_runtime", runtime=ToolRuntimeKind(tool.runtime.value))
        return tool.interface(), str(reference), tool.name, route

    async def _inputs(  # noqa: PLR0913 - the path, then the step and its tool
        self,
        view: PathView,
        *,
        outline: WorkflowOutline | None,
        path: Sequence[ThreadEntry],
        plan: TurnPlan,
        step: ToolStepDefinition,
        interface: ToolInterface,
    ) -> dict[str, _Input]:
        subject = await self._selectors.subject(view.bindings)
        inputs: dict[str, _Input] = {}
        for name, source in sorted(step.inputs.items()):
            declared = interface.inputs.get(name)
            if declared is None:
                continue  # a definition check refuses this; nothing to send
            if isinstance(source, SelectorSource):
                rendered = await self._values.render(source.selector, view.bindings, subject)
                inputs[name] = _Input(
                    value=_tool_value(rendered.kind, rendered.value),
                    use=ToolInputUse(
                        input=name,
                        source="selector",
                        selector_kind=source.selector.kind,
                        selector_version=source.selector.version,
                        references_read=rendered.references_read,
                        input_entry=None,
                    ),
                )
            elif isinstance(source, InputSource):
                bound = _slot_value(view, outline, path, plan, source.input)
                if bound is None:
                    if step.input_slots[source.input].required or declared.required:
                        raise missing_input(
                            source.input, "A required input of the step has no output yet."
                        )
                    continue
                kind, value, entry = bound
                if kind not in declared.accepts:
                    raise DmwError(
                        ErrorCode.DEFINITION_INVALID,
                        f"Input '{name}' got a '{kind}' value, which the tool does not accept.",
                        details={"input": name, "value_kind": kind.value},
                    )
                inputs[name] = _Input(
                    value=_tool_value(kind, value),
                    use=ToolInputUse(
                        input=name,
                        source="input",
                        selector_kind=None,
                        selector_version=None,
                        references_read=(),
                        input_entry=entry,
                    ),
                )
        return inputs

    def _limits(
        self, interface: ToolInterface, overrides: ToolStepLimits | None
    ) -> ToolRunLimits | None:
        own = interface.limits
        if own is None:
            return None

        def lower(value: int, override: int | None) -> int:
            return value if override is None else min(value, override)

        return ToolRunLimits(
            timeout_seconds=lower(
                own.timeout_seconds, overrides.timeout_seconds if overrides else None
            ),
            memory_megabytes=lower(
                own.memory_megabytes, overrides.memory_megabytes if overrides else None
            ),
            output_megabytes=lower(
                own.output_megabytes, overrides.output_megabytes if overrides else None
            ),
        )

    def _check_inline_size(self, inputs: Mapping[str, _Input]) -> None:
        size = sum(len(jcs_text(entry.value.value).encode()) for entry in inputs.values())
        if size > self._policy.maximum_inline_input_bytes:
            raise DmwError(
                ErrorCode.CONTEXT_LIMIT_EXCEEDED,
                "The tool's inputs are larger than the server sends inline.",
                details={
                    "input_bytes": size,
                    "setting": "threads.tools.maximum_inline_input_bytes",
                },
            )


def _tool_value(kind: ValueKind, value: JsonValue) -> ToolValue:
    return ToolValue(kind=kind, value=value, digest=tool_value_digest(value))


def _slot_value(
    view: PathView,
    outline: WorkflowOutline | None,
    path: Sequence[ThreadEntry],
    plan: TurnPlan,
    slot: str,
) -> tuple[ValueKind, JsonValue, int] | None:
    """The value bound to a slot: a picked entry's output or the bound part's latest."""
    if slot in plan.input_entries:
        number = plan.input_entries[slot]
        entry = next((item for item in path if item.number == number), None)
        if entry is None or not isinstance(entry.payload, StepOutputPayload):
            raise missing_input(slot, "The chosen input entry holds no step output.")
        kind, value = structured_value(entry.payload.output)
        return kind, value, number
    outline_step = (
        outline.step(plan.step_key) if outline is not None and plan.step_key is not None else None
    )
    binding = outline_step.input_bindings.get(slot) if outline_step is not None else None
    output = view.outputs.get(binding) if binding is not None else None
    if output is None:
        return None
    if output.structured is not None:
        kind, value = structured_value(output.structured)
        return kind, value, output.entry
    return output.kind, output.text or "", output.entry


def structured_value(output: StructuredOutput) -> tuple[ValueKind, JsonValue]:
    """A structured step output as a tool value of its kind."""
    if isinstance(output, ToolValueOutput):
        return output.value_kind, output.value
    dumped: JsonValue = output.model_dump(mode="json", exclude={"output_kind"})
    return ValueKind(output.output_kind), dumped
